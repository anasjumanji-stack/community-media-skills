"""Original synthetic delayed-following ribbon, not cloth simulation."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector

SCENE_NAME="Ribbon_Follow_Study"


def validate(frames,segments,lag,travel,amplitude,width):
    for value,lo,hi,label in ((frames,24,120,"frames"),(segments,6,24,"segments"),(lag,1,4,"lag")):
        if type(value) is not int or not lo<=value<=hi:raise ValueError(f"{label} must be an integer in [{lo},{hi}]")
    for value,lo,hi,label in ((travel,1,4,"travel"),(amplitude,.12,.65,"amplitude"),(width,.08,.28,"width")):
        if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
            raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def path(t,frames,travel,amplitude):
    u=t/(frames-1)
    return Vector((travel*u,amplitude*math.sin(2*math.pi*u),.48+.13*math.cos(2*math.pi*u)))


def ribbon_points(index,frames,segments,lag,travel,amplitude,width):
    verts=[]
    for j in range(segments+1):
        t=index-j*lag;u=t/(frames-1)
        center=path(t,frames,travel,amplitude)
        # A horizontal width vector perpendicular to the XY path tangent.
        tangent=Vector((travel,2*math.pi*amplitude*math.cos(2*math.pi*u),0))
        side=Vector((-tangent.y,tangent.x,0)).normalized()*width/2
        verts.extend([center-side,center+side])
    return verts


def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=.48;return m


def obj(scene,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=loc;return o


def build(*,frames,segments,lag,travel,amplitude,width,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,segments,lag,travel,amplitude,width)
    points=[ribbon_points(f,frames,segments,lag,travel,amplitude,width) for f in range(frames)]
    scene=bpy.data.scenes.new(SCENE_NAME);scene.world=None;scene.frame_start=1;scene.frame_end=frames
    scene.render.fps=24;scene.render.engine='CYCLES';scene.cycles.device='CPU'
    scene.cycles.samples=8;scene.cycles.use_denoising=False;scene.cycles.seed=0
    scene.render.threads_mode='FIXED';scene.render.threads=2
    scene.render.resolution_x=scene.render.resolution_y=96;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    faces=[(2*j,2*j+1,2*j+3,2*j+2) for j in range(segments)]
    me=bpy.data.meshes.new("Original shared-edge ribbon mesh");me.from_pydata(points[0],[],faces);me.update()
    me.materials.append(mat("Original teal ribbon",(.045,.39,.32)));me.materials.append(mat("Original ochre ribbon accent",(.52,.24,.055)))
    for p in me.polygons:p.material_index=int(p.index%3==0)
    ribbon=obj(scene,"Continuous deforming ribbon",me)
    ribbon.shape_key_add(name="Ribbon history frame 1")
    # Each keyed geometry is an actual mesh with shared vertices; one-hot shape
    # weights reproduce every integer frame, linear between adjacent frames.
    for f in range(1,frames):
        key=ribbon.shape_key_add(name=f"Ribbon history frame {f+1}")
        for i,v in enumerate(points[f]):key.data[i].co=v
        key.value=0;key.keyframe_insert(data_path="value",frame=f)
        key.value=1;key.keyframe_insert(data_path="value",frame=f+1)
        if f+2<=frames:key.value=0;key.keyframe_insert(data_path="value",frame=f+2)
    for fc in me.shape_keys.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'
    # Visible small geometric driver (original, unbranded).
    dm=bpy.data.meshes.new("Driver sphere mesh");bm=bmesh.new()
    bmesh.ops.create_uvsphere(bm,u_segments=20,v_segments=12,radius=max(.05,width*.38))
    bm.to_mesh(dm);bm.free();dm.materials.append(mat("Original dark red driver",(.45,.045,.035)))
    for p in dm.polygons:p.use_smooth=True
    driver=obj(scene,"Moving ribbon driver",dm)
    for f in range(frames):
        driver.location=path(f,frames,travel,amplitude)
        driver.keyframe_insert(data_path="location",frame=f+1)
    for fc in driver.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'
    # A fixed neutral floor under the free-running ribbon, only as a visual reference.
    xmin=path(-segments*lag,frames,travel,amplitude).x
    xm=(xmin+travel)/2;half=(travel-xmin)/2+1
    fm=bpy.data.meshes.new("Original neutral floor")
    fm.from_pydata([(xm-half,-2,0),(xm+half,-2,0),(xm+half,2,0),(xm-half,2,0)],[],[(0,1,2,3)])
    fm.materials.append(mat("Synthetic gray floor",(.17,.18,.19)));floor=obj(scene,"Ground reference",fm)
    scene.frame_set(1)
    return scene,driver,ribbon,floor


def demo(scene,frames,segments,lag,travel,amplitude):
    if scene.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=scene
    xmin=path(-segments*lag,frames,travel,amplitude).x
    center=Vector(((xmin+travel)/2,0,.30))
    for name,off,power,size in (("key",(-3,-3,5),550,3),("fill",(4,-2,3),180,3),("rim",(1,3,4),290,2)):
        d=bpy.data.lights.new("Demo "+name,'AREA');d.energy=power;d.size=size
        o=obj(scene,"Demo "+name,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed ribbon camera");d.type='ORTHO';d.ortho_scale=travel-xmin+1
    cam=obj(scene,"Fixed ribbon camera",d,center+Vector((.4,-4,5)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.camera=cam


def render_demo(scene,directory):
    if scene.name!=SCENE_NAME or scene.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=scene
    for label,f in (("start",1),("midpoint",(1+scene.frame_end)//2),("end",scene.frame_end)):
        scene.frame_set(f);scene.render.filepath=str(directory/f"{label}.png")
        bpy.ops.render.render(write_still=True,scene=scene.name)
    scene.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--segments",required=True,type=int)
    p.add_argument("--lag",required=True,type=int);p.add_argument("--travel",required=True,type=float)
    p.add_argument("--amplitude",required=True,type=float);p.add_argument("--width",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true")
    p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    scene,driver,ribbon,floor=build(frames=a.frames,segments=a.segments,lag=a.lag,travel=a.travel,
        amplitude=a.amplitude,width=a.width,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(scene,a.frames,a.segments,a.lag,a.travel,a.amplitude);render_demo(scene,out)
        if a.save_blend:
            bpy.context.window.scene=scene;scene.frame_set(1)
            bpy.ops.wm.save_as_mainfile(filepath=str(out/"ribbon_follow.blend"))
    print(json.dumps({"scene":scene.name,"frames":a.frames,"segments":a.segments,"lag_frames":a.lag,
                      "scope":"Synthetic prescribed follow study, not cloth simulation."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Ribbon error: {exc}",file=sys.stderr);sys.exit(2)

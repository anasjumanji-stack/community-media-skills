"""Build an original prescribed settling stack in a fresh synthetic scene."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector

SCENE_NAME="Object_Stack_Settle_Study"


def validate(count,height,lift,frames_per_box,rebound_fraction):
    if type(count) is not int or not 2<=count<=8:raise ValueError("count must be integer in [2,8]")
    if type(frames_per_box) is not int or not 8<=frames_per_box<=40:
        raise ValueError("frames-per-box must be integer in [8,40]")
    for value,lo,hi,label in ((height,.14,.60,"box-height"),(lift,.08,.70,"lift"),
                              (rebound_fraction,.05,.25,"rebound-fraction")):
        if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
            raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def smooth(u):
    u=max(0,min(1,u));return u*u*(3-2*u)


def centers(index,count,height,lift,frames_per_box,rebound_fraction):
    if type(index) is not int or not 0<=index<=count*frames_per_box:
        raise ValueError("frame offset outside study")
    results=[]
    for j in range(count):
        u=(index-j*frames_per_box)/frames_per_box
        if u<=0:offset=lift
        elif u>=1:offset=0
        elif u<=.60:offset=lift*(1-smooth(u/.60))
        else:offset=lift*rebound_fraction*math.sin(math.pi*(u-.60)/.40)**2
        results.append((j+.5)*height+offset)
    return results


def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    shader=m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=(*color,1)
    shader.inputs["Roughness"].default_value=.64
    return m


def obj(scene,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=loc;return o


def box(scene,name,halfsize,material,loc,bevel=True):
    me=bpy.data.meshes.new(name);bm=bmesh.new();bmesh.ops.create_cube(bm,size=2)
    for v in bm.verts:
        for i in range(3):v.co[i]*=halfsize[i]
    bm.to_mesh(me);bm.free();me.materials.append(material)
    o=obj(scene,name,me,loc)
    if bevel:
        mod=o.modifiers.new("Small softened box edges",'BEVEL')
        mod.width=min(.025,halfsize[2]*.18);mod.segments=3
        o.modifiers.new("Weighted face normals",'WEIGHTED_NORMAL')
    return o


def build(*,count,box_height,lift,frames_per_box,rebound_fraction,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(count,box_height,lift,frames_per_box,rebound_fraction)
    # Validate prescribed spacing before creating any scene.
    rows=[centers(f,count,box_height,lift,frames_per_box,rebound_fraction)
          for f in range(count*frames_per_box+1)]
    for positions in rows:
        if positions[0]-box_height/2 < -1e-9 or any(b-a<box_height-1e-9 for a,b in zip(positions,positions[1:])):
            raise ValueError("prescribed stack spacing invalid")
    scene=bpy.data.scenes.new(SCENE_NAME);scene.world=None
    scene.frame_start=1;scene.frame_end=len(rows);scene.render.fps=24
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=8
    scene.cycles.use_denoising=False;scene.cycles.seed=0
    scene.render.threads_mode='FIXED';scene.render.threads=2
    scene.render.resolution_x=scene.render.resolution_y=96;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    floor=box(scene,"Synthetic floor z=0",(2,2,.05),mat("Original floor",(.16,.18,.18)),(0,0,-.05),False)
    colors=((.09,.34,.31),(.53,.25,.08),(.19,.27,.48),(.46,.31,.12))
    boxes=[]
    for j in range(count):
        o=box(scene,f"Original stack box {j+1}",(.35,.35,box_height/2),
              mat(f"Original clay tone {j+1}",colors[j%len(colors)]),(0,0,rows[0][j]))
        boxes.append(o)
    for frame,positions in enumerate(rows,1):
        for o,z in zip(boxes,positions):
            o.location=(0,0,z);o.keyframe_insert(data_path="location",frame=frame)
    for o in boxes:
        for fc in o.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='LINEAR'
    scene.frame_set(1)
    return scene,boxes,floor


def demo(scene,count,height,lift):
    if scene.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=scene
    center=Vector((0,0,(count*height+lift)*.5))
    for name,offset,power,size in (("key",(-3,-3,4),550,3),("fill",(3,-1,2),160,3),("rim",(1,3,4),300,2)):
        d=bpy.data.lights.new("Demo "+name,'AREA');d.energy=power;d.size=size
        o=obj(scene,"Demo "+name,d,center+Vector(offset));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed stack camera");d.type='ORTHO';d.ortho_scale=max(2.5,count*height+lift+1.1)
    cam=obj(scene,"Fixed stack camera",d,center+Vector((2,-5,2)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.camera=cam


def render_demo(scene,directory):
    if scene.name!=SCENE_NAME or scene.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=scene
    for label,f in (("raised",1),("partial",(1+scene.frame_end)//2),("settled",scene.frame_end)):
        scene.frame_set(f);scene.render.filepath=str(directory/f"{label}.png")
        bpy.ops.render.render(write_still=True,scene=scene.name)
    scene.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--count",required=True,type=int);p.add_argument("--box-height",required=True,type=float)
    p.add_argument("--lift",required=True,type=float);p.add_argument("--frames-per-box",required=True,type=int)
    p.add_argument("--rebound-fraction",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true")
    p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    scene,boxes,floor=build(count=a.count,box_height=a.box_height,lift=a.lift,
                          frames_per_box=a.frames_per_box,rebound_fraction=a.rebound_fraction,
                          authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(scene,a.count,a.box_height,a.lift);render_demo(scene,out)
        if a.save_blend:
            bpy.context.window.scene=scene;scene.frame_set(1)
            bpy.ops.wm.save_as_mainfile(filepath=str(out/"stack_settle.blend"))
    print(json.dumps({"scene":scene.name,"boxes":a.count,"frames":[1,scene.frame_end],
                      "scope":"Prescribed synthetic settling, not a physics solver."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (ValueError,OSError) as exc:print(f"Stack error: {exc}",file=sys.stderr);sys.exit(2)

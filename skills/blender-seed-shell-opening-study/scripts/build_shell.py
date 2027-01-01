"""Original paired solid shell hinge opening, no biological claims."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
SCENE_NAME="Seed_Shell_Opening_Study"
RINGS=18
ARC=24


def validate(frames,height,width_ratio,depth_ratio,angle):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    for x,lo,hi,l in ((height,.50,1.10,"height"),(width_ratio,.15,.24,"width-ratio"),(depth_ratio,.10,.20,"depth-ratio"),(angle,15,45,"angle")):
        if type(x) not in (int,float) or not lo<=x<=hi or not math.isfinite(x):raise ValueError(f"{l} must be finite in [{lo},{hi}]")


def shell_geometry(side,height,width_ratio,depth_ratio):
    verts=[(0,0,0)];faces=[]
    for i in range(1,RINGS):
        t=i/RINGS;factor=math.sin(math.pi*t)
        for j in range(ARC+1):
            a=-math.pi/2+math.pi*j/ARC
            x=side*height*width_ratio*factor*math.cos(a)
            y=height*depth_ratio*factor*math.sin(a)
            verts.append((x,y,t*height))
    verts.append((0,0,height));tip=len(verts)-1;stride=ARC+1
    # Closed half ellipse surface with an explicit planar seam face on each ring.
    for j in range(ARC):faces.append((0,1+j,2+j))
    faces.append((0,1+ARC,1))
    for i in range(RINGS-2):
        a=1+i*stride;b=a+stride
        for j in range(ARC):faces.append((a+j,b+j,b+j+1,a+j+1))
        faces.append((a+ARC,b+ARC,b,a))
    a=1+(RINGS-2)*stride
    for j in range(ARC):faces.append((a+j,tip,a+j+1))
    faces.append((a+ARC,tip,a))
    if side<0:faces=[tuple(reversed(f)) for f in faces]
    return verts,faces,tip


def theta(frame,frames,angle):
    u=(frame-1)/(frames-1);return math.radians(angle)*u*u*(3-2*u)


def mat(name,c,rough=.65):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*c,1);p.inputs["Roughness"].default_value=rough
    return m


def obj(s,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;return o


def build(*,frames,height,width_ratio,depth_ratio,angle,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,height,width_ratio,depth_ratio,angle)
    geo={side:shell_geometry(side,height,width_ratio,depth_ratio) for side in (-1,1)}
    for f in range(1,frames+1):
        a=theta(f,frames,angle)
        for side,(vv,ff,tip) in geo.items():
            if min(-math.sin(side*a)*x+math.cos(side*a)*z for x,y,z in vv)<-1e-8:
                raise ValueError("shell path would cross prescribed floor")
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    husk=mat("Original golden clay husk",(.49,.24,.065),.58);seam=mat("Original warm interior face",(.23,.095,.025),.72)
    shells={}
    for side,(vv,ff,tip) in geo.items():
        me=bpy.data.meshes.new("Closed synthetic half-shell");me.from_pydata(vv,[],ff);me.update()
        me.materials.append(husk);me.materials.append(seam)
        # The original closed seam faces have x=0 on all vertices; darker inside.
        for face in me.polygons:
            if all(abs(me.vertices[i].co.x)<1e-6 for i in face.vertices):face.material_index=1
            else:face.use_smooth=True
        o=obj(s,"Left solid seed husk" if side<0 else "Right solid seed husk",me)
        o.rotation_mode='XYZ';shells[side]=o
        for f in range(1,frames+1):
            o.rotation_euler=(0,side*theta(f,frames,angle),0);o.keyframe_insert(data_path="rotation_euler",frame=f)
        for fc in o.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='LINEAR'
    coremesh=bpy.data.meshes.new("Original small interior geometric seed")
    bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=20,v_segments=12,radius=1)
    for v in bm.verts:
        v.co.x*=height*width_ratio*.28;v.co.y*=height*depth_ratio*.29;v.co.z*=height*.14
    bm.to_mesh(coremesh);bm.free();coremesh.materials.append(mat("Pale interior reveal",(.71,.51,.20),.63))
    for p in coremesh.polygons:p.use_smooth=True
    core=obj(s,"Fixed small geometric interior core",coremesh,(0,0,height*.39))
    fm=bpy.data.meshes.new("Neutral seed contact reference")
    fm.from_pydata([(-2,-2,0),(2,-2,0),(2,2,0),(-2,2,0)],[],[(0,1,2,3)]);fm.materials.append(mat("Synthetic dark neutral ground",(.14,.12,.10)))
    floor=obj(s,"Base contact z=0",fm);s.frame_set(1)
    return s,shells,core,floor,geo


def demo(s,height):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((0,0,height*.42))
    for n,off,power,size in (("key",(-3,-3,4),540,2.5),("fill",(3,-1,2),140,3),("rim",(1,3,3),280,2)):
        d=bpy.data.lights.new("Demo "+n,'AREA');d.energy=power;d.size=size
        o=obj(s,"Demo "+n,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed seed opening camera");d.type='ORTHO';d.ortho_scale=max(1.4,height*2.0)
    cam=obj(s,"Fixed seed opening camera",d,center+Vector((.6,-4,1.8)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("closed",1),("opening",(1+s.frame_end)//2),("revealed",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--height",required=True,type=float)
    p.add_argument("--width-ratio",required=True,type=float);p.add_argument("--depth-ratio",required=True,type=float)
    p.add_argument("--angle",required=True,type=float);p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,shells,core,floor,geo=build(frames=a.frames,height=a.height,width_ratio=a.width_ratio,depth_ratio=a.depth_ratio,angle=a.angle,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.height);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"seed_shell.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"scope":"Synthetic shell hinge geometry, not biological mechanism."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Shell error: {exc}",file=sys.stderr);sys.exit(2)

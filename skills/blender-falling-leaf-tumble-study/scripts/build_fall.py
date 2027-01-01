"""Original rigid falling leaf tumble; not an aerodynamic simulation."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector,Euler
SCENE_NAME="Falling_Leaf_Tumble_Study"
SECTIONS=16


def validate(frames,start_clearance,leaf_length,drift,turns):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    if type(turns) is not int or not 1<=turns<=2:raise ValueError("turns must be integer in [1,2]")
    for x,lo,hi,label in ((start_clearance,.6,2.2,"start-clearance"),(leaf_length,.20,.55,"leaf-length"),(drift,.20,.85,"drift")):
        if type(x) not in (int,float) or not lo<=x<=hi or not math.isfinite(x):raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def shape(length):
    # Single connected leaf mesh, tapering organic outline and a raised center ridge.
    vv=[(-length/2,0,0)];faces=[]
    for i in range(1,SECTIONS):
        t=i/SECTIONS;x=length*(t-.5);half=.27*length*math.sin(math.pi*t)**.85
        for side in (-1,0,1):
            z=.05*length*math.sin(math.pi*t)+(0 if side else .045*length*math.sin(math.pi*t))
            vv.append((x,side*half,z))
    vv.append((length/2,0,.01*length));tip=len(vv)-1
    faces.extend([(0,2,1),(0,3,2)])
    for i in range(SECTIONS-2):
        a=1+3*i;b=a+3;faces.extend([(a,a+1,b+1,b),(a+1,a+2,b+2,b+1)])
    last=1+3*(SECTIONS-2);faces.extend([(last,last+1,tip),(last+1,last+2,tip)])
    return vv,faces


def pose(u,clearance,drift,turns,verts):
    t=u*u*(3-2*u);roll=math.tau*turns*t
    pitch=.55*math.sin(math.tau*u)*math.sin(math.pi*u)
    yaw=.65*math.sin(math.tau*u)*math.sin(math.pi*u)+.4*u
    angles=(roll,pitch,yaw);matrix=Euler(angles,'XYZ').to_matrix()
    lowest=min((matrix @ Vector(v)).z for v in verts)
    gap=clearance*(1-t)
    x=drift*t+.075*math.sin(math.tau*u)*math.sin(math.pi*u)
    y=.13*math.sin(math.tau*u)*math.sin(math.pi*u)
    return (x,y,gap-lowest),angles,gap


def mat(name,rgb,rough=.65):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*rgb,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*rgb,1)
    p.inputs["Roughness"].default_value=rough;return m


def obj(s,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;return o


def build(*,frames,start_clearance,leaf_length,drift,turns,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,start_clearance,leaf_length,drift,turns)
    vv,faces=shape(leaf_length)
    rows=[pose(i/(frames-1),start_clearance,drift,turns,vv) for i in range(frames)]
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    me=bpy.data.meshes.new("Original rigid curved leaf mesh");me.from_pydata(vv,[],faces);me.update()
    me.materials.append(mat("Warm original sage leaf",(.34,.40,.055),.55))
    me.materials.append(mat("Original ochre-green leaf half",(.52,.40,.065),.55))
    for p in me.polygons:p.material_index=p.index%2;p.use_smooth=True
    leaf=obj(s,"Rigid tumbling original leaf",me);leaf.rotation_mode='XYZ'
    fm=bpy.data.meshes.new("Flat ground reference")
    fm.from_pydata([(-2,-2,0),(2,-2,0),(2,2,0),(-2,2,0)],[],[(0,1,2,3)])
    fm.materials.append(mat("Synthetic muted soil",(.17,.10,.055)));floor=obj(s,"Ground z=0",fm)
    for f,(loc,angles,gap) in enumerate(rows,1):
        leaf.location=loc;leaf.rotation_euler=angles
        leaf.keyframe_insert(data_path="location",frame=f);leaf.keyframe_insert(data_path="rotation_euler",frame=f)
    for fc in leaf.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    s.frame_set(1);return s,leaf,floor,rows


def demo(s,start_clearance,drift):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((drift/2,0,start_clearance*.47))
    for n,off,power,size in (("key",(-3,-3,4),550,3),("fill",(3,-1,3),160,3),("rim",(1,3,4),280,2)):
        d=bpy.data.lights.new("Demo "+n,'AREA');d.energy=power;d.size=size
        o=obj(s,"Demo "+n,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed fall camera");d.type='ORTHO';d.ortho_scale=max(1.5,start_clearance+.65,drift+.8)
    cam=obj(s,"Fixed fall camera",d,center+Vector((1,-4.5,1.8)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("airborne",1),("tumbling",round(1+(s.frame_end-1)*.33)),("grounded",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--start-clearance",required=True,type=float)
    p.add_argument("--leaf-length",required=True,type=float);p.add_argument("--drift",required=True,type=float)
    p.add_argument("--turns",required=True,type=int);p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,leaf,floor,rows=build(frames=a.frames,start_clearance=a.start_clearance,leaf_length=a.leaf_length,drift=a.drift,turns=a.turns,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.start_clearance,a.drift);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"falling_leaf.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"turns":a.turns,"scope":"Original prescribed airborne rigid-leaf motion; no aerodynamic simulation."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Fall error: {exc}",file=sys.stderr);sys.exit(2)

"""Original seeded synthetic rising mote animation; no physical aerosol model."""
import argparse,json,math,random,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
SCENE_NAME="Rising_Dust_Motes_Study"


def validate(frames,count,seed,lift,drift,radius):
    for v,lo,hi,label in ((frames,24,120,"frames"),(count,8,40,"count"),(seed,0,65535,"seed")):
        if type(v) is not int or not lo<=v<=hi:raise ValueError(f"{label} must be integer in [{lo},{hi}]")
    for v,lo,hi,label in ((lift,.30,.90,"lift"),(drift,.15,.50,"drift"),(radius,.012,.045,"radius")):
        if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def specs(count,seed,frames):
    rng=random.Random(seed);out=[]
    for i in range(count):
        birth=rng.randint(0,max(1,int((frames-1)*.22)))
        death=rng.randint(int((frames-1)*.77),frames-1)
        if i==0:birth=0;death=frames-1
        out.append({"start":(rng.uniform(-.65,.65),rng.uniform(-.5,.5),rng.uniform(.12,.56)),
                    "birth":birth,"death":death,"phase":rng.uniform(0,math.tau),
                    "lift_factor":rng.uniform(.62,1),"drift_factor":rng.uniform(.65,1),
                    "size":rng.uniform(.65,1)})
    return out


def pose(index,sp,lift,drift):
    u=max(0,min(1,(index-sp["birth"])/(sp["death"]-sp["birth"])))
    x,y,z=sp["start"];ph=sp["phase"]
    # Wind term increases smoothly, gentle deterministic side sway returns to its base.
    dx=drift*sp["drift_factor"]*u+.085*math.sin(math.tau*u+ph)*math.sin(math.pi*u)
    dy=.12*math.sin(math.tau*u+ph)*math.sin(math.pi*u)
    dz=lift*sp["lift_factor"]*u
    visible=sp["birth"]<=index<=sp["death"]
    envelope=.10+.90*math.sin(math.pi*u)**.58
    return (x+dx,y+dy,z+dz),sp["size"]*envelope,visible


def particle_mesh(radius,mat):
    me=bpy.data.meshes.new("Original mote sphere");bm=bmesh.new()
    bmesh.ops.create_uvsphere(bm,u_segments=10,v_segments=8,radius=radius)
    bm.to_mesh(me);bm.free();me.materials.append(mat)
    for p in me.polygons:p.use_smooth=True
    return me


def obj(scene,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=loc;return o


def build(*,frames,count,seed,lift,drift,radius,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,count,seed,lift,drift,radius);configs=specs(count,seed,frames)
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    m=bpy.data.materials.new("Original warm mote emission");m.use_nodes=True
    n=m.node_tree.nodes;n.clear();e=n.new("ShaderNodeEmission");e.inputs["Color"].default_value=(.85,.46,.16,1)
    e.inputs["Strength"].default_value=1.8;out=n.new("ShaderNodeOutputMaterial");m.node_tree.links.new(e.outputs[0],out.inputs["Surface"])
    me=particle_mesh(radius,m);particles=[]
    for i,sp in enumerate(configs):
        o=obj(s,f"Original drifting mote {i+1}",me);particles.append(o)
        for j in range(frames):
            point,scale,visible=pose(j,sp,lift,drift);f=j+1
            o.location=point;o.scale=(scale,)*3;o.hide_render=not visible
            o.keyframe_insert(data_path="location",frame=f);o.keyframe_insert(data_path="scale",frame=f)
            o.keyframe_insert(data_path="hide_render",frame=f)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='CONSTANT' if fc.data_path=="hide_render" else 'LINEAR'
    s.frame_set(1);return s,particles,configs


def demo(s):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((.22,0,.8))
    d=bpy.data.cameras.new("Fixed mote-field camera");d.type='ORTHO';d.ortho_scale=2.4
    cam=obj(s,"Fixed mote-field camera",d,center+Vector((0,-4,1.5)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,u in (("early",.18),("middle",.50),("late",.80)):
        s.frame_set(round(1+(s.frame_end-1)*u));s.render.filepath=str(directory/f"{label}.png")
        bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--count",required=True,type=int);p.add_argument("--seed",required=True,type=int)
    p.add_argument("--lift",required=True,type=float);p.add_argument("--drift",required=True,type=float);p.add_argument("--radius",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,particles,configs=build(frames=a.frames,count=a.count,seed=a.seed,lift=a.lift,drift=a.drift,radius=a.radius,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"rising_motes.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"count":a.count,"scope":"Synthetic authored atmospheric animation, not aerosol simulation."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Mote error: {exc}",file=sys.stderr);sys.exit(2)

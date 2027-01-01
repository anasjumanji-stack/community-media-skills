"""Original bounded downhill channel and illustrative runoff bead markers."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
SCENE_NAME="Runoff_Channel_Flow_Study"
SEGMENTS=60
CLEARANCE=.012


def validate(frames,markers,length,drop,width,amplitude,radius):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    if type(markers) is not int or not 3<=markers<=6:raise ValueError("markers must be integer in [3,6]")
    for v,lo,hi,l in ((length,2,4,"length"),(drop,.4,.9,"drop"),(width,.28,.55,"width"),
                     (amplitude,.25,.55,"amplitude"),(radius,.035,.065,"radius")):
        if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError(f"{l} must be finite in [{lo},{hi}]")


def center(u,length,drop,amplitude):
    return Vector((length*(u-.5),amplitude*math.sin(2*math.pi*u),.13+drop*(1-u)))


def lateral(u,length,amplitude):
    t=Vector((length,2*math.pi*amplitude*math.cos(2*math.pi*u),0))
    return Vector((-t.y,t.x,0)).normalized()


def parameter(index,frames,marker,markers):
    return .06+.36*marker/(markers-1)+.50*index/(frames-1)


def mat(name,c,rough=.65):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*c,1);p.inputs["Roughness"].default_value=rough
    return m


def obj(s,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;return o


def channel(s,length,drop,width,amplitude):
    vv=[];faces=[]
    # Five sections across: outer raised bank, inner bed edge, center, opposite edge/bank.
    for i in range(SEGMENTS+1):
        u=i/SEGMENTS;c=center(u,length,drop,amplitude);l=lateral(u,length,amplitude)
        for w,z in ((-.72,.10),(-.5,0),(0,0),(.5,0),(.72,.10)):
            vv.append(c+l*(width*w)+Vector((0,0,z)))
    for i in range(SEGMENTS):
        a=5*i;b=a+5
        for j in range(4):faces.append((a+j,b+j,b+j+1,a+j+1))
    me=bpy.data.meshes.new("Original curved channel bed and banks");me.from_pydata(vv,[],faces);me.update()
    me.materials.append(mat("Channel bed teal-blue",(.055,.24,.29),.55));me.materials.append(mat("Raised earthy channel banks",(.33,.17,.072),.77))
    for p in me.polygons:p.material_index=1 if p.index%4 in (0,3) else 0
    return obj(s,"Fixed original downhill channel",me)


def bead(s,label,radius,color):
    me=bpy.data.meshes.new(label);bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=18,v_segments=12,radius=radius)
    bm.to_mesh(me);bm.free();me.materials.append(mat(label,color,.28))
    for p in me.polygons:p.use_smooth=True
    return obj(s,label,me)


def build(*,frames,markers,length,drop,width,amplitude,radius,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,markers,length,drop,width,amplitude,radius)
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    bed=channel(s,length,drop,width,amplitude)
    colors=((.08,.55,.75),(.72,.32,.055),(.38,.66,.11),(.48,.16,.58),(.15,.68,.57),(.67,.14,.13))
    beads=[]
    for j in range(markers):
        o=bead(s,f"Distinct runoff marker {j+1}",radius,colors[j]);beads.append(o)
        for i in range(frames):
            u=parameter(i,frames,j,markers);p=center(u,length,drop,amplitude)
            o.location=p+Vector((0,0,radius+CLEARANCE));o.keyframe_insert(data_path="location",frame=i+1)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    me=bpy.data.meshes.new("Original neutral channel floor")
    me.from_pydata([(-3,-2,0),(3,-2,0),(3,2,0),(-3,2,0)],[],[(0,1,2,3)])
    me.materials.append(mat("Neutral ground",(.16,.13,.11)));ground=obj(s,"Neutral ground reference",me)
    s.frame_set(1);return s,bed,beads,ground


def demo(s,length,drop):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;target=Vector((0,0,drop*.5))
    for n,off,power,size in (("key",(-3,-3,5),600,3),("fill",(3,-1,3),160,3),("rim",(1,3,4),280,2)):
        d=bpy.data.lights.new("Demo "+n,'AREA');d.energy=power;d.size=size
        o=obj(s,"Demo "+n,d,target+Vector(off));o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed runoff camera");d.type='ORTHO';d.ortho_scale=length+.8
    cam=obj(s,"Fixed runoff camera",d,target+Vector((.6,-3.4,4.5)));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("start",1),("middle",(1+s.frame_end)//2),("end",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--markers",required=True,type=int)
    p.add_argument("--length",required=True,type=float);p.add_argument("--drop",required=True,type=float)
    p.add_argument("--width",required=True,type=float);p.add_argument("--amplitude",required=True,type=float);p.add_argument("--radius",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,bed,beads,ground=build(frames=a.frames,markers=a.markers,length=a.length,drop=a.drop,width=a.width,amplitude=a.amplitude,radius=a.radius,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.length,a.drop);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"runoff_channel.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"markers":a.markers,"scope":"Prescribed marker motion, no fluid or engineering model."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Channel error: {exc}",file=sys.stderr);sys.exit(2)

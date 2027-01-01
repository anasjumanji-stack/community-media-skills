"""Original marked waterline geometric animation, no fluid simulation."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
SCENE_NAME="Water_Rise_Mark_Study"
DEPTH=.64
CROSSING_TOLERANCE=1e-6


def validate(frames,height,width,markers,start_fraction,end_fraction):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    if type(markers) is not int or not 3<=markers<=8:raise ValueError("markers must be integer in [3,8]")
    for v,lo,hi,label in ((height,.8,2.4,"height"),(width,.55,1.3,"width"),
                          (start_fraction,.05,.30,"start-fraction"),(end_fraction,.65,.95,"end-fraction")):
        if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def levels(frames,height,start,end):
    return [height*(start+(end-start)*(u*u*(3-2*u))) for u in (i/(frames-1) for i in range(frames))]


def mat(name,rgb,rough=.65):
    m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);m.use_nodes=True
    shader=m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=(*rgb,1);shader.inputs["Roughness"].default_value=rough
    return m


def obj(s,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;return o


def cube(s,name,half,material,loc):
    me=bpy.data.meshes.new(name);bm=bmesh.new();bmesh.ops.create_cube(bm,size=2)
    for v in bm.verts:
        for i in range(3):v.co[i]*=half[i]
    bm.to_mesh(me);bm.free();me.materials.append(material);return obj(s,name,me,loc)


def build(*,frames,height,width,markers,start_fraction,end_fraction,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,height,width,markers,start_fraction,end_fraction)
    values=levels(frames,height,start_fraction,end_fraction)
    marker_heights=[k*height/(markers+1) for k in range(1,markers+1)]
    crossing={str(k+1):next(i+1 for i,z in enumerate(values) if z>=m-CROSSING_TOLERANCE)
              for k,m in enumerate(marker_heights) if values[0]<m-CROSSING_TOLERANCE and m<=values[-1]+CROSSING_TOLERANCE}
    if not crossing:raise ValueError("no marker crossing in requested range")
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    wall=mat("Synthetic neutral vessel",(.22,.24,.25));edge=mat("Warm marker ticks",(.64,.37,.07))
    bodymat=mat("Illustrative blue fill",(.035,.22,.48),.36);surfacemat=mat("Horizontal waterline highlight",(.09,.48,.62),.27)
    # Open front cross-section: back and side rails fixed. Water level readable.
    cube(s,"Vessel base",(width/2+.055,DEPTH/2+.05,.04),wall,(0,0,-.04))
    cube(s,"Vessel back",(width/2+.055,.04,height/2),wall,(0,DEPTH/2+.04,height/2))
    for sign in (-1,1):
        cube(s,"Vessel side",( .04,DEPTH/2+.04,height/2),wall,(sign*(width/2+.04),0,height/2))
    ticks=[]
    for i,z in enumerate(marker_heights):
        ticks.append(cube(s,f"Fixed level marker {i+1}",(.075,.025,.013),edge,
                          (-width/2-.08,-DEPTH/2-.035,z)))
    # Unit-height solid with symmetric base; key Z scale and center exactly.
    fill=cube(s,"Prescribed illustrative water fill",(width/2-.012,DEPTH/2-.012,.5),bodymat,(0,0,0))
    me=bpy.data.meshes.new("Actual horizontal animated water plane")
    hw=width/2-.012;hd=DEPTH/2-.012
    me.from_pydata([(-hw,-hd,0),(hw,-hd,0),(hw,hd,0),(-hw,hd,0)],[],[(0,1,2,3)])
    me.materials.append(surfacemat);surface=obj(s,"Rising horizontal waterline",me)
    for f,z in enumerate(values,1):
        fill.scale=(1,1,z);fill.location=(0,0,z/2)
        fill.keyframe_insert(data_path="location",frame=f);fill.keyframe_insert(data_path="scale",frame=f)
        surface.location=(0,0,z);surface.keyframe_insert(data_path="location",frame=f)
    for o in (fill,surface):
        for fc in o.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='LINEAR'
    s.frame_set(1);return s,fill,surface,ticks,crossing


def demo(s,height,width):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((0,0,height*.5))
    for name,off,power,size in (("key",(-3,-4,5),550,3),("fill",(4,-1,3),170,3),("rim",(1,3,4),300,2)):
        d=bpy.data.lights.new("Demo "+name,'AREA');d.energy=power;d.size=size
        o=obj(s,"Demo "+name,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed waterline camera");d.type='ORTHO';d.ortho_scale=max(1.5,height+.65,width+.8)
    cam=obj(s,"Fixed waterline camera",d,center+Vector((1.35,-4.8,1.9)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("initial",1),("middle",(1+s.frame_end)//2),("final",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--height",required=True,type=float)
    p.add_argument("--width",required=True,type=float);p.add_argument("--markers",required=True,type=int)
    p.add_argument("--start-fraction",required=True,type=float);p.add_argument("--end-fraction",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,fill,surface,ticks,crossing=build(frames=a.frames,height=a.height,width=a.width,markers=a.markers,start_fraction=a.start_fraction,end_fraction=a.end_fraction,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.height,a.width);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"water_rise.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"expected_marker_crossings":crossing,"scope":"Illustrative water-plane animation; no fluid sim."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Rise error: {exc}",file=sys.stderr);sys.exit(2)

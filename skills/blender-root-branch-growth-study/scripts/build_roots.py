"""Original connected root graph with staged deformation; not biology."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
SCENE_NAME="Root_Branch_Growth_Study"
# (parent index, full relative offset, start, finish, taper radius factor)
BRANCHES=[
    (0,(.02,0,-.32),.00,.22,.88),
    (1,(-.06,.025,-.32),.14,.39,.76),
    (2,(.045,-.03,-.30),.31,.62,.62),
    (3,(-.07,.035,-.20),.54,.82,.34),
    (1,(-.25,.04,-.17),.25,.53,.60),
    (5,(-.24,-.025,-.12),.47,.76,.38),
    (6,(-.14,.02,-.14),.66,1.00,.20),
    (2,(.24,-.055,-.13),.39,.65,.60),
    (8,(.25,.045,-.17),.56,.84,.35),
    (9,(.14,.015,-.15),.75,1.00,.18),
    (5,(-.10,.10,-.20),.54,.82,.30),
    (8,(.13,-.13,-.19),.64,.98,.30),
    (3,(-.20,-.04,-.16),.64,.91,.32),
    (13,(-.13,.04,-.11),.78,1.00,.17),
]
EDGES=[(p,i+1) for i,(p,_,_,_,_) in enumerate(BRANCHES)]


def validate(frames,scale,radius):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    for x,lo,hi,l in ((scale,.65,1.35,"scale"),(radius,.025,.070,"radius")):
        if type(x) not in (int,float) or not lo<=x<=hi or not math.isfinite(x):raise ValueError(f"{l} must be finite in [{lo},{hi}]")


def smooth(u):
    u=max(0,min(1,u));return u*u*(3-2*u)


def positions(u,scale):
    xyz=[Vector((0,0,0))]
    for parent,offset,start,end,taper in BRANCHES:
        growth=.08+.92*smooth((u-start)/(end-start))
        xyz.append(xyz[parent]+Vector(offset)*(scale*growth))
    return xyz


def mat(name,rgb):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*rgb,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*rgb,1)
    p.inputs["Roughness"].default_value=.71;return m


def obj(s,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;return o


def build(*,frames,scale,radius,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,scale,radius)
    rows=[positions(i/(frames-1),scale) for i in range(frames)]
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    me=bpy.data.meshes.new("Original shared-junction root centerline");me.from_pydata(rows[0],EDGES,[]);me.update()
    me.materials.append(mat("Warm original root tone",(.46,.25,.09)))
    root=obj(s,"Growing connected root network",me)
    root.shape_key_add(name="Compact initial connected root")
    for i in range(1,frames):
        k=root.shape_key_add(name=f"Root growth pose {i+1}")
        for j,v in enumerate(rows[i]):k.data[j].co=v
        k.value=0;k.keyframe_insert(data_path="value",frame=i)
        k.value=1;k.keyframe_insert(data_path="value",frame=i+1)
        if i+2<=frames:k.value=0;k.keyframe_insert(data_path="value",frame=i+2)
    for fc in me.shape_keys.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'
    # Blender Skin builds actual rendered surface around this one connected graph.
    skin=root.modifiers.new("Renderable connected root skin",'SKIN');skin.use_smooth_shade=True
    data=me.skin_vertices[0].data
    for i,sv in enumerate(data):
        factor=1.0 if i==0 else BRANCHES[i-1][4];sv.radius=(radius*factor,radius*factor)
        sv.use_root=(i==0)
    # Simple distant dark soil cross-section background.
    bm=bpy.data.meshes.new("Synthetic soil backing")
    bm.from_pydata([(-2,.60,-2),(2,.60,-2),(2,.60,.5),(-2,.60,.5)],[],[(0,1,2,3)])
    bm.materials.append(mat("Dark soil cross-section",(.09,.045,.023)));back=obj(s,"Synthetic soil background",bm)
    s.frame_set(1);return s,root,skin,back


def demo(s,scale):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((0,0,-.53*scale))
    for n,off,pow,size in (("key",(-3,-3,4),550,3),("fill",(3,-1,3),180,3),("rim",(1,2,3),280,2)):
        d=bpy.data.lights.new("Demo "+n,'AREA');d.energy=pow;d.size=size
        o=obj(s,"Demo "+n,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed root camera");d.type='ORTHO';d.ortho_scale=max(1.7,1.65*scale)
    cam=obj(s,"Fixed root camera",d,center+Vector((.6,-4,.8)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("compact",1),("middle",(1+s.frame_end)//2),("branched",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--scale",required=True,type=float);p.add_argument("--radius",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,root,skin,back=build(frames=a.frames,scale=a.scale,radius=a.radius,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.scale);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"root_branch.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"scope":"Synthetic staged connected root geometry, not biological simulation."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Root error: {exc}",file=sys.stderr);sys.exit(2)

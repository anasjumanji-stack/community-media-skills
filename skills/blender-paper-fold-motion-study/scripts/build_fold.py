"""Original connected three-panel two-crease synthetic fold."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
SCENE_NAME="Paper_Fold_Motion_Study"


def validate(frames,panel_width,sheet_height,left_angle,right_angle):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    for v,lo,hi,label in ((panel_width,.25,1,"panel-width"),(sheet_height,.40,1.50,"sheet-height"),
                          (left_angle,15,90,"left-angle"),(right_angle,15,90,"right-angle")):
        if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def smooth(t):
    t=max(0,min(1,t));return t*t*(3-2*t)


def vertices(u,w,h,left_deg,right_deg):
    if not 0<=u<=1:raise ValueError("frame fraction out of bounds")
    left=math.radians(left_deg)*smooth(u/.48)
    right=math.radians(right_deg)*smooth((u-.48)/.52)
    # Four shared cross-sections, two vertices each. Central crease vertices
    # remain exactly fixed, and outer cross-sections rotate around the creases.
    z=.04
    sections=[(-w/2-w*math.cos(left),z+w*math.sin(left)),
              (-w/2,z),(w/2,z),(w/2+w*math.cos(right),z+w*math.sin(right))]
    return [(x,y,zz) for x,zz in sections for y in (-h/2,h/2)]


def mat(name,rgb):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*rgb,1)
    shader=m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=(*rgb,1)
    shader.inputs["Roughness"].default_value=.72;return m


def obj(scene,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=loc;return o


def build(*,frames,panel_width,sheet_height,left_angle,right_angle,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,panel_width,sheet_height,left_angle,right_angle)
    rows=[vertices(i/(frames-1),panel_width,sheet_height,left_angle,right_angle) for i in range(frames)]
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    me=bpy.data.meshes.new("Single contiguous paper sheet")
    me.from_pydata(rows[0],[],[(2*j,2*j+2,2*j+3,2*j+1) for j in range(3)]);me.update()
    for name,rgb in (("Pale cream left paper",(.74,.62,.42)),("Pale cream middle paper",(.82,.73,.54)),
                     ("Pale cream right paper",(.70,.57,.38))):me.materials.append(mat(name,rgb))
    for p in me.polygons:p.material_index=p.index
    paper=obj(s,"Connected three-panel paper sheet",me)
    paper.shape_key_add(name="Flat sheet basis")
    # One-hot integer-frame shape keys preserve shared vertices in one real mesh.
    for i in range(1,frames):
        k=paper.shape_key_add(name=f"Fold pose {i+1}")
        for j,v in enumerate(rows[i]):k.data[j].co=v
        k.value=0;k.keyframe_insert(data_path="value",frame=i)
        k.value=1;k.keyframe_insert(data_path="value",frame=i+1)
        if i+2<=frames:k.value=0;k.keyframe_insert(data_path="value",frame=i+2)
    for fc in me.shape_keys.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'
    fm=bpy.data.meshes.new("Original neutral folding surface")
    fm.from_pydata([(-2,-2,0),(2,-2,0),(2,2,0),(-2,2,0)],[],[(0,1,2,3)])
    fm.materials.append(mat("Synthetic worktop",(.14,.20,.22)));floor=obj(s,"Synthetic folding surface",fm)
    s.frame_set(1);return s,paper,floor


def demo(s,w,h):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((0,0,w*.25))
    for name,off,power,size in (("key",(-3,-3,5),620,3),("fill",(4,-1,3),160,3),("rim",(1,3,4),290,2)):
        d=bpy.data.lights.new("Demo "+name,'AREA');d.energy=power;d.size=size
        o=obj(s,"Demo "+name,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed fold camera");d.type='ORTHO';d.ortho_scale=max(1.6,3*w+.55,h+.5)
    cam=obj(s,"Fixed fold camera",d,center+Vector((2,-4,4)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("flat",1),("left_folded",(s.frame_end+1)//2),("both_folded",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--panel-width",required=True,type=float)
    p.add_argument("--sheet-height",required=True,type=float);p.add_argument("--left-angle",required=True,type=float)
    p.add_argument("--right-angle",required=True,type=float);p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,paper,floor=build(frames=a.frames,panel_width=a.panel_width,sheet_height=a.sheet_height,left_angle=a.left_angle,right_angle=a.right_angle,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.panel_width,a.sheet_height);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"paper_fold.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"scope":"Synthetic connected fold, not paper mechanics."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Fold error: {exc}",file=sys.stderr);sys.exit(2)

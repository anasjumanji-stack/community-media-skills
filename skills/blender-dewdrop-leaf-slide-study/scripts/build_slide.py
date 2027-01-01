"""Original prescribed bead-on-leaf slide, no fluid solver."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
SCENE_NAME="Dewdrop_Leaf_Slide_Study"
SECTIONS=40


def validate(frames,length,width,slope,bead_radius):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    for x,lo,hi,l in ((length,1.3,3,"length"),(width,.3,1,"width"),(slope,.15,.60,"slope"),(bead_radius,.06,.16,"bead-radius")):
        if type(x) not in (int,float) or not lo<=x<=hi or not math.isfinite(x):raise ValueError(f"{l} must be finite in [{lo},{hi}]")


def curve(u,length,slope):
    point=Vector((length*(u-.5),0,.35+slope*(1-u)**2))
    tangent=Vector((length,0,-2*slope*(1-u))).normalized()
    normal=Vector((-tangent.z,0,tangent.x)).normalized()
    return point,tangent,normal


def progress(frame,frames):
    v=(frame-1)/(frames-1)
    return .15+.70*v*v*(3-2*v)


def mat(name,c,rough=.55,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*c,1)
    p.inputs["Roughness"].default_value=rough;p.inputs["Metallic"].default_value=metal;return m


def obj(s,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;return o


def build(*,frames,length,width,slope,bead_radius,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,length,width,slope,bead_radius)
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    vv=[];faces=[]
    for i in range(SECTIONS+1):
        u=i/SECTIONS;center,_,_=curve(u,length,slope)
        half=width/2*(.025+.975*math.sin(math.pi*u)**.85)
        for side in (-1,0,1):
            vv.append((center.x,side*half,center.z+.05*side*side*math.sin(math.pi*u)))
    for i in range(SECTIONS):
        a=3*i;b=a+3;faces.extend([(a,b,b+1,a+1),(a+1,b+1,b+2,a+2)])
    me=bpy.data.meshes.new("Original curved leaf surface");me.from_pydata(vv,[],faces);me.update()
    me.materials.append(mat("Leaf emerald side",(.055,.34,.08),.48))
    me.materials.append(mat("Leaf lighter side",(.11,.42,.095),.50))
    for p in me.polygons:p.material_index=p.index%2;p.use_smooth=True
    leaf=obj(s,"Original curved leaf",me)
    mod=leaf.modifiers.new("Thin illustrative leaf thickness",'SOLIDIFY');mod.thickness=.009;mod.offset=-1
    dm=bpy.data.meshes.new("Shiny spherical water bead");bm=bmesh.new()
    bmesh.ops.create_uvsphere(bm,u_segments=28,v_segments=18,radius=bead_radius);bm.to_mesh(dm);bm.free()
    dm.materials.append(mat("Stylized glossy blue bead",(.055,.42,.64),.18,.16))
    for p in dm.polygons:p.use_smooth=True
    bead=obj(s,"Sliding original bead",dm)
    guide=obj(s,"Analytic contact and tangent guide");guide.empty_display_type='ARROWS';guide.empty_display_size=.10
    for f in range(1,frames+1):
        point,tangent,normal=curve(progress(f,frames),length,slope)
        bead.location=point+normal*bead_radius;bead.keyframe_insert(data_path="location",frame=f)
        guide.location=point;guide.rotation_euler=tangent.to_track_quat('X','Z').to_euler()
        guide.keyframe_insert(data_path="location",frame=f);guide.keyframe_insert(data_path="rotation_euler",frame=f)
    for o in (bead,guide):
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    s.frame_set(1);return s,leaf,bead,guide


def demo(s,length,slope):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((0,0,.35+slope*.45))
    for n,off,power,size in (("key",(-3,-3,4),580,3),("fill",(3,-2,3),170,3),("rim",(1,3,4),290,2)):
        d=bpy.data.lights.new("Demo "+n,'AREA');d.energy=power;d.size=size
        o=obj(s,"Demo "+n,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed leaf camera");d.type='ORTHO';d.ortho_scale=length+.65
    cam=obj(s,"Fixed leaf camera",d,center+Vector((.8,-4,3)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("start",1),("middle",(1+s.frame_end)//2),("end",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--length",required=True,type=float)
    p.add_argument("--width",required=True,type=float);p.add_argument("--slope",required=True,type=float)
    p.add_argument("--bead-radius",required=True,type=float);p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,leaf,bead,guide=build(frames=a.frames,length=a.length,width=a.width,slope=a.slope,bead_radius=a.bead_radius,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.length,a.slope);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"dewdrop_slide.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"scope":"Prescribed analytic contact proxy; no fluid model."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Slide error: {exc}",file=sys.stderr);sys.exit(2)

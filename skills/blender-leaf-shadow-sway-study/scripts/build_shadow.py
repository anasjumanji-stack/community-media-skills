"""Original fixed-light foliage shadow study, not plant or airflow physics."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
SCENE_NAME="Leaf_Shadow_Sway_Study"
SIZE=96


def validate(frames,count,leaf_span,max_angle,cycles):
    for v,lo,hi,label in ((frames,24,120,"frames"),(count,3,7,"count"),(cycles,1,2,"cycles")):
        if type(v) is not int or not lo<=v<=hi:raise ValueError(f"{label} must be integer in [{lo},{hi}]")
    for v,lo,hi,label in ((leaf_span,.28,.50,"leaf-span"),(max_angle,15,42,"max-angle")):
        if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def sway(u,max_angle,cycles,index):
    a=math.radians(max_angle);phase=index*.48
    return (.10*math.sin(2*math.pi*cycles*u+phase),
            .35*a*math.sin(2*math.pi*cycles*u+phase+.55),
            a*math.sin(2*math.pi*cycles*u+phase))


def mat(name,c):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*c,1);p.inputs["Roughness"].default_value=.75
    return m


def obj(s,name,data=None,loc=(0,0,0),parent=None):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.parent=parent;o.location=loc;return o


def leaf(s,name,span,material,parent):
    vv=[(0,0,0)];ff=[];n=12
    for i in range(1,n):
        u=i/n;half=.29*span*math.sin(math.pi*u)**.85
        for side in (-1,0,1):vv.append((span*u,side*half,.055*span*math.sin(math.pi*u)+(0 if side else .025*span*math.sin(math.pi*u))))
    vv.append((span,0,0));ff.extend([(0,1,2),(0,2,3)])
    for i in range(n-2):
        a=1+3*i;b=a+3;ff.extend([(a,b,b+1,a+1),(a+1,b+1,b+2,a+2)])
    a=1+(n-2)*3;tip=len(vv)-1;ff.extend([(a,a+1,tip),(a+1,a+2,tip)])
    me=bpy.data.meshes.new(name);me.from_pydata(vv,[],ff);me.update();me.materials.append(material)
    o=obj(s,name,me,parent=parent)
    thick=o.modifiers.new("Thin opaque leaf surface",'SOLIDIFY');thick.thickness=.008
    return o


def branch(s,pts,material):
    cu=bpy.data.curves.new("Fixed original foliage branch",'CURVE');cu.dimensions='3D';cu.bevel_depth=.018;cu.bevel_resolution=2
    sp=cu.splines.new("POLY");sp.points.add(len(pts)-1)
    for p,v in zip(sp.points,pts):p.co=(*v,1)
    cu.materials.append(material);return obj(s,"Stationary foliage branch",cu)


def build(*,frames,count,leaf_span,max_angle,cycles,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,count,leaf_span,max_angle,cycles)
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=SIZE
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    s.view_settings.view_transform='Standard';s.view_settings.exposure=0;s.view_settings.gamma=1
    # Orthographic top-down scene: leaves remain left, oblique directional light
    # displaces their cast shadows to an intentionally separate receiver ROI.
    plane=bpy.data.meshes.new("Stationary diffuse shadow receiver")
    plane.from_pydata([(-2,-2,0),(2,-2,0),(2,2,0),(-2,2,0)],[],[(0,1,2,3)])
    plane.materials.append(mat("Uniform neutral receiver",(.62,.62,.62)));receiver=obj(s,"Fixed receiver plane",plane)
    bm=mat("Original stem brown",(.20,.105,.042))
    branches=branch(s,[(-1,-.83,.65),(-.86,0,.68),(-1,.83,.65)],bm)
    greens=(mat("Original olive foliage",(.10,.34,.07)),mat("Original teal foliage",(.045,.26,.14)))
    foliage=[]
    for i in range(count):
        y=-.72+1.44*i/(count-1);x=-.90+.045*math.sin(i*.9);z=.65+.04*math.sin(i*1.3)
        a=Vector((x,y,z));hinge=obj(s,f"Fixed anchor leaf hinge {i+1}",loc=a)
        lm=leaf(s,f"Original opaque leaf {i+1}",leaf_span*(.85+.15*math.sin(i+1)**2),greens[i%2],hinge)
        foliage.append((hinge,lm))
        for f in range(1,frames+1):
            u=(f-1)/(frames-1);ang=sway(u,max_angle,cycles,i)
            # Small alternating neutral spread makes the foliage visually distinct.
            hinge.rotation_euler=(ang[0],ang[1],ang[2]+(-1)**i*.18)
            hinge.keyframe_insert(data_path="rotation_euler",frame=f)
        for fc in hinge.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    data=bpy.data.lights.new("Fixed oblique sunlight",'SUN');data.energy=2.2;data.angle=.035
    light=obj(s,"Fixed oblique sunlight",data,(-3,0,2))
    light.rotation_euler=Vector((3,0,-2)).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new("Fixed overhead shadow camera");data.type='ORTHO';data.ortho_scale=2.8
    camera=obj(s,"Fixed overhead shadow camera",data,(0,0,4));camera.rotation_euler=(0,0,0);s.camera=camera
    s.frame_set(1);return s,foliage,branches,receiver,light,camera


def shadow_proxy(pixels,w,h):
    """Darkness-weighted centroid in the receiver-only right side, not quality."""
    if (w,h)!=(SIZE,SIZE) or len(pixels)!=w*h*4:raise ValueError("expected synthetic preview dimensions")
    cells=[]
    for y in range(int(h*.12),int(h*.88)):
        for x in range(int(w*.51),int(w*.91)):
            i=(y*w+x)*4;r,g,b=pixels[i:i+3]
            cells.append((x,y,.2126*r+.7152*g+.0722*b))
    base=sorted(z for _,_,z in cells)[int(.90*len(cells))]
    weights=[(x,y,max(0,base-z-.075)) for x,y,z in cells]
    mass=sum(q for _,_,q in weights)
    return {"darkness_weight":mass,"centroid_x":sum(x*q for x,y,q in weights)/mass if mass else None,
            "centroid_y":sum(y*q for x,y,q in weights)/mass if mass else None,
            "receiver_pixels":len(cells),"scope":"Synthetic receiver ROI darkness proxy only."}


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic fixed camera required")
    bpy.context.window.scene=s;results={}
    for label,u in (("sway_a",.10),("sway_b",.38),("sway_c",.72)):
        s.frame_set(round(1+(s.frame_end-1)*u));path=directory/f"{label}.png"
        s.render.filepath=str(path);bpy.ops.render.render(write_still=True,scene=s.name)
        im=bpy.data.images.load(str(path),check_existing=False)
        try:results[label]=shadow_proxy(list(im.pixels),*im.size)
        finally:bpy.data.images.remove(im)
    s.frame_set(1);return results


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--count",required=True,type=int)
    p.add_argument("--leaf-span",required=True,type=float);p.add_argument("--max-angle",required=True,type=float)
    p.add_argument("--oscillations",dest="cycles",required=True,type=int);p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,foliage,branches,receiver,light,camera=build(frames=a.frames,count=a.count,leaf_span=a.leaf_span,max_angle=a.max_angle,cycles=a.cycles,authorized=a.create_blank_test_scene)
    report={"scene":s.name,"frames":a.frames,"scope":"Synthetic foliage/receiver shadows; not airflow or image quality."}
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:report["shadow_proxies"]=render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"leaf_shadow.blend"))
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Shadow error: {exc}",file=sys.stderr);sys.exit(2)

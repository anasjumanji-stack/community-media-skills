#!/usr/bin/env python3
"""Original bounded keyframed rain impact study; no external assets or simulation."""
import argparse
import json
import math
import sys
from pathlib import Path

SCENE_NAME="Blender_Rain_Drop_Study"
DEFAULT_DROPS=((-0.58,-0.3,1.7,12,.047),(.51,-.52,1.45,16,.052),(-.1,.58,1.88,20,.054),(.54,.55,1.25,24,.042))

def num(v,lo,hi,label):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError(f"{label} must be finite in {lo}..{hi}")
    return float(v)

def integer(v,lo,hi,label):
    if type(v) is not int or not lo<=v<=hi:
        raise ValueError(f"{label} must be an integer in {lo}..{hi}")
    return v

def validate_settings(*,drops=DEFAULT_DROPS,frames=35,fps=12,ripple_life=9):
    frames=integer(frames,12,36,"frames");fps=integer(fps,8,24,"fps")
    ripple_life=integer(ripple_life,5,12,"ripple_life")
    if not isinstance(drops,(tuple,list)) or not 1<=len(drops)<=12:
        raise ValueError("drops must be a list of 1..12 explicit (x,y,height,impact_frame,radius) entries")
    validated=[]
    for i,d in enumerate(drops):
        if not isinstance(d,(tuple,list)) or len(d)!=5:
            raise ValueError(f"drop {i} requires x, y, height, impact frame, radius")
        x,y,h,t,r=d
        x=num(x,-.85,.85,"x");y=num(y,-.85,.85,"y");h=num(h,.70,2.2,"height")
        t=integer(t,5,min(24,frames-ripple_life),"impact frame")
        r=num(r,.025,.085,"radius")
        validated.append((x,y,h,t,r))
    # Duplicate centers/impact can confound visual timing: reject exact event duplicate.
    events={(x,y,t) for x,y,h,t,r in validated}
    if len(events)!=len(validated):raise ValueError("duplicate impact position and frame")
    return dict(drops=tuple(validated),frames=frames,fps=fps,ripple_life=ripple_life)

def drop_pose(d,frame,settings):
    """Deterministic bounded visual fall. Bottom clearance is never negative."""
    if type(frame) is not int or not 1<=frame<=settings["frames"]:raise ValueError("frame out of range")
    x,y,h,t,r=d
    if frame<=t:
        u=(frame-1)/(t-1)
        vertical=r*(1.85*(1-u)+.45*u)
        horizontal=r*(1-.13*u+.21*u*u)
        bottom=h*(1-u*u)
        return dict(location=(x,y,bottom+vertical),scale=(horizontal,horizontal,vertical),
                    visible=True,bottom=bottom,impact=(frame==t))
    # Remains above ground with zero visual activity after contact; hidden, not sunk through plane.
    tiny=r*.001
    return dict(location=(x,y,tiny),scale=(tiny,tiny,tiny),visible=False,bottom=0.0,impact=False)

def ripple_pose(d,frame,settings):
    x,y,h,t,r=d;life=settings["ripple_life"]
    if type(frame) is not int or not 1<=frame<=settings["frames"]:raise ValueError("frame out of range")
    u=(frame-t)/life;active=0<=u<1
    rad=(.055 + .29*max(0,min(1,u))) if active else .001
    # Ring remains on the surface, expands only during its bounded visible impact interval.
    return dict(location=(x,y,.013),scale=(rad,rad,.0085),visible=active)

def splash_pose(d,frame,settings,index):
    x,y,h,t,r=d
    if type(frame) is not int or not 1<=frame<=settings["frames"]:raise ValueError("frame out of range")
    if type(index) is not int or not 0<=index<4:raise ValueError("splash index out of range")
    life=min(5,settings["ripple_life"]);u=(frame-t)/life
    active=0<=u<1
    a=index*math.pi/2+.35
    v=max(0,min(1,u));s=.018*(1-.5*v) if active else .001
    distance=.05+.16*v if active else 0
    z=s+.10*math.sin(math.pi*v) if active else s
    return dict(location=(x+distance*math.cos(a),y+distance*math.sin(a),z),
                scale=(s,s,s),visible=active)

def create_study(*,authorized=False,**overrides):
    import bpy
    import bmesh
    from mathutils import Vector
    cfg=validate_settings(**overrides)
    if authorized is not True:raise ValueError("explicit fresh synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires unloaded background factory-startup session")
    if bpy.data.scenes.get(SCENE_NAME) is not None:raise ValueError("study scene already exists")
    scene=bpy.data.scenes.new(SCENE_NAME)
    scene.frame_start=1;scene.frame_end=cfg["frames"];scene.render.fps=cfg["fps"]
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8
    scene.cycles.use_denoising=False;scene.cycles.seed=0;scene.cycles.max_bounces=3
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.resolution_x=128;scene.render.resolution_y=128;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGB";scene.render.image_settings.compression=50
    scene.view_settings.view_transform="AgX"
    def material(name,col,rough,metal=0):
        m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*col,1)
        p=m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Base Color"].default_value=(*col,1);p.inputs["Roughness"].default_value=rough
        p.inputs["Metallic"].default_value=metal
        return m
    water=material("Synthetic_Rain_Surface",(.10,.26,.31),.23,.13)
    dropmat=material("Synthetic_Rain_Droplets",(.43,.77,.86),.12,.22)
    ringmat=material("Synthetic_Ripple_Highlights",(.56,.84,.86),.23,.15)
    bankmat=material("Synthetic_Rain_Bank",(.23,.155,.093),.74)
    def object_mesh(name,mesh,mat):
        o=bpy.data.objects.new(name,mesh);scene.collection.objects.link(o);mesh.materials.append(mat)
        for f in mesh.polygons:f.use_smooth=True
        return o
    def sphere_mesh(name,mat):
        bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=20,v_segments=12,radius=1)
        me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free();me.update();return me
    def torus_mesh(name):
        # Unit center radius, small cross-section; anisotropic object scaling expands horizontally.
        v=[];f=[];N=48;M=8
        for i in range(N):
            a=2*math.pi*i/N
            for j in range(M):
                b=2*math.pi*j/M
                rad=1+.045*math.cos(b);v.append((rad*math.cos(a),rad*math.sin(a),math.sin(b)))
        for i in range(N):
            for j in range(M):
                f.append((i*M+j,((i+1)%N)*M+j,((i+1)%N)*M+(j+1)%M,i*M+(j+1)%M))
        me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update();return me
    def plane(name,z,size,mat):
        me=bpy.data.meshes.new(name);me.from_pydata([(-size,-size,z),(size,-size,z),(size,size,z),(-size,size,z)],[],[(0,1,2,3)]);me.update()
        return object_mesh(name,me,mat)
    surface=plane("Stationary_Receiving_Surface",0,1.35,water)
    plane("Stationary_Surrounding_Bank",-.025,1.75,bankmat)
    def apply(o,pose,frame):
        o.location=pose["location"];o.scale=pose["scale"];o.hide_render=not pose["visible"]
        for field in ("location","scale","hide_render"):o.keyframe_insert(field,frame=frame)
    def linear_keys(o):
        action=o.animation_data.action
        if hasattr(action,"fcurves"):curves=action.fcurves
        else:
            curves=[f for layer in action.layers for strip in layer.strips for bag in strip.channelbags for f in bag.fcurves]
        for curve in curves:
            for k in curve.keyframe_points:k.interpolation="CONSTANT" if curve.data_path=="hide_render" else "LINEAR"
    results=[]
    for i,d in enumerate(cfg["drops"]):
        drop=object_mesh(f"Study_Falling_Drop_{i:02d}",sphere_mesh(f"Drop_Mesh_{i:02d}",dropmat),dropmat)
        ring=object_mesh(f"Study_Impact_Ring_{i:02d}",torus_mesh(f"Ring_Mesh_{i:02d}"),ringmat)
        splash=[object_mesh(f"Study_Splash_{i:02d}_{j}",sphere_mesh(f"Splash_Mesh_{i:02d}_{j}",dropmat),dropmat) for j in range(4)]
        for frame in range(1,cfg["frames"]+1):
            apply(drop,drop_pose(d,frame,cfg),frame);apply(ring,ripple_pose(d,frame,cfg),frame)
            for j,o in enumerate(splash):apply(o,splash_pose(d,frame,cfg,j),frame)
        for o in [drop,ring,*splash]:linear_keys(o)
        results.append(dict(drop=drop,ring=ring,splash=splash))
    world=bpy.data.worlds.new("Synthetic_Rain_World");world.use_nodes=True;scene.world=world
    bg=world.node_tree.nodes.get("Background");bg.inputs["Color"].default_value=(.36,.49,.65,1);bg.inputs["Strength"].default_value=.35
    for name,pos,power,color,size in [
        ("Rain_Key",(-3,-2,5),625,(1,.81,.62),3),
        ("Cool_Specular",(2,3,4),470,(.68,.86,1),2),
        ("Soft_Fill",(3,-3,3),210,(.81,.92,1),3)]:
        l=bpy.data.lights.new(name,"AREA");l.energy=power;l.color=color;l.shape="DISK";l.size=size
        o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,.6))-o.location).to_track_quat("-Z","Y").to_euler()
    camdata=bpy.data.cameras.new("Stationary_Rain_Camera");camdata.type="ORTHO";camdata.ortho_scale=4.7
    cam=bpy.data.objects.new("Stationary_Rain_Camera",camdata);scene.collection.objects.link(cam)
    cam.location=(3.3,-5.5,3.0);cam.rotation_euler=(Vector((0,0,.85))-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.camera=cam;scene.frame_set(1)
    return scene,results,cfg

def parse_drop(vals):
    x,y,h,t,r=vals
    try:
        if not str(t).lstrip("+").isdigit():raise ValueError("impact frame must be integer")
        return (float(x),float(y),float(h),int(t),float(r))
    except ValueError as e:raise argparse.ArgumentTypeError(str(e)) from e

def main(argv=None):
    import bpy
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-study",required=True,action="store_true")
    p.add_argument("--drop",nargs=5,action="append",metavar=("X","Y","HEIGHT","IMPACT","RADIUS"))
    p.add_argument("--frames",type=int,default=35);p.add_argument("--fps",type=int,default=12);p.add_argument("--ripple-life",type=int,default=9)
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path)
    a=p.parse_args(argv)
    if a.render_demo!=bool(a.output_dir):p.error("--render-demo requires explicit new --output-dir, and vice versa")
    if a.output_dir is not None and (a.output_dir.exists() or a.output_dir.is_symlink()):p.error("output directory already exists")
    drops=DEFAULT_DROPS if a.drop is None else tuple(parse_drop(v) for v in a.drop)
    scene,objects,cfg=create_study(authorized=a.create_blank_study,drops=drops,frames=a.frames,fps=a.fps,ripple_life=a.ripple_life)
    result={"scene":scene.name,"frames":cfg["frames"],"drops":len(cfg["drops"]),"study":"keyframed visual impact, not fluid simulation"}
    if a.render_demo:
        a.output_dir.mkdir(parents=True,exist_ok=False)
        startup=bpy.context.window.scene
        try:
            bpy.context.window.scene=scene
            frames=(1,min(d[3] for d in cfg["drops"])+min(2,cfg["ripple_life"]-1))
            for n in frames:
                scene.frame_set(n);bpy.context.view_layer.update()
                path=a.output_dir/f"frame-{n:03d}.png";scene.render.filepath=str(path.resolve())
                bpy.ops.render.render(write_still=True,scene=scene.name)
                if not path.is_file():raise RuntimeError("render not written")
            result["rendered_frames"]=frames
        finally:bpy.context.window.scene=startup
    print(json.dumps(result))
    return result
if __name__=="__main__":main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])

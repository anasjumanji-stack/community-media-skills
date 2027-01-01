"""Original anchored seedling bend; prescribed arc geometry, not plant mechanics."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
SCENE_NAME="Seedling_Wind_Bend_Study"
RINGS=29
SIDES=12
BASE_Z=.045


def validate(frames,length,max_angle,cycles,leaf_span):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    if type(cycles) is not int or not 1<=cycles<=3:raise ValueError("cycles must be integer in [1,3]")
    for x,lo,hi,label in ((length,.65,1.60,"length"),(max_angle,12,42,"max-angle"),(leaf_span,.18,.50,"leaf-span")):
        if type(x) not in (int,float) or not lo<=x<=hi or not math.isfinite(x):raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def bend_angle(u,max_angle,cycles):
    return math.radians(max_angle)*math.sin(2*math.pi*cycles*u)*math.sin(math.pi*u)


def center(fraction,length,angle):
    if abs(angle)<1e-9:return Vector((0,0,BASE_Z+length*fraction))
    a=angle*fraction
    return Vector((length*(1-math.cos(a))/angle,0,BASE_Z+length*math.sin(a)/angle))


def tangent(fraction,angle):
    a=angle*fraction
    return Vector((math.sin(a),0,math.cos(a)))


def stem_vertices(length,angle):
    vv=[]
    for i in range(RINGS):
        u=i/(RINGS-1);p=center(u,length,angle)
        a=angle*u;normal=Vector((math.cos(a),0,-math.sin(a)));lateral=Vector((0,1,0))
        radius=.032*(1-.60*u)
        for j in range(SIDES):
            q=math.tau*j/SIDES
            vv.append(p+radius*(math.cos(q)*normal+math.sin(q)*lateral))
    return vv


def mat(name,c,rough=.60):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*c,1);p.inputs["Roughness"].default_value=rough
    return m


def obj(s,name,data=None,loc=(0,0,0),parent=None):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.parent=parent;o.location=loc;return o


def mesh(s,name,vv,ff,material,loc=(0,0,0),parent=None):
    me=bpy.data.meshes.new(name);me.from_pydata(vv,[],ff);me.update();me.materials.append(material)
    return obj(s,name,me,loc,parent)


def leaf_mesh(s,name,span,material,parent):
    vv=[(0,0,0)];n=14
    for i in range(1,n):
        t=i/n;half=.26*span*math.sin(math.pi*t)**.8
        for side in (-1,0,1):vv.append((span*t,side*half,.12*span*math.sin(math.pi*t)+(0 if side else .033*span*math.sin(math.pi*t))))
    vv.append((span,0,.025*span));ff=[(0,1,2),(0,2,3)]
    for i in range(n-2):
        a=1+i*3;b=a+3;ff.extend([(a,b,b+1,a+1),(a+1,b+1,b+2,a+2)])
    a=1+(n-2)*3;tip=len(vv)-1;ff.extend([(a,a+1,tip),(a+1,a+2,tip)])
    return mesh(s,name,vv,ff,material,parent=parent)


def fixed_root(s,name,points,material):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=4;cu.bevel_depth=.018;cu.bevel_resolution=2
    sp=cu.splines.new('POLY');sp.points.add(len(points)-1)
    for p,v in zip(sp.points,points):p.co=(*v,1)
    cu.materials.append(material);return obj(s,name,cu)


def build(*,frames,length,max_angle,cycles,leaf_span,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,length,max_angle,cycles,leaf_span)
    angles=[bend_angle(i/(frames-1),max_angle,cycles) for i in range(frames)]
    s=bpy.data.scenes.new(SCENE_NAME);s.world=None;s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    ff=[]
    for i in range(RINGS-1):
        for j in range(SIDES):
            k=(j+1)%SIDES;ff.append((i*SIDES+j,i*SIDES+k,(i+1)*SIDES+k,(i+1)*SIDES+j))
    ff.extend([tuple(reversed(range(SIDES))),tuple((RINGS-1)*SIDES+j for j in range(SIDES))])
    stem=mesh(s,"Original bending seedling stem",stem_vertices(length,0),ff,mat("Forest green stem",(.07,.37,.065)))
    for p in stem.data.polygons:p.use_smooth=True
    stem.shape_key_add(name="Neutral stem")
    for i in range(1,frames):
        k=stem.shape_key_add(name=f"Wind bend {i+1}")
        for j,v in enumerate(stem_vertices(length,angles[i])):k.data[j].co=v
        k.value=0;k.keyframe_insert(data_path="value",frame=i)
        k.value=1;k.keyframe_insert(data_path="value",frame=i+1)
        if i+2<=frames:k.value=0;k.keyframe_insert(data_path="value",frame=i+2)
    for fc in stem.data.shape_keys.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'
    leaves=[]
    for n,side,fraction in ((0,-1,.70),(1,1,.94)):
        hinge=obj(s,f"Leaf attachment hinge {n+1}");flutter=obj(s,f"Leaf local flutter {n+1}",parent=hinge)
        leaf=leaf_mesh(s,f"Original attached leaf {n+1}",leaf_span*(.86 if n==0 else 1),
                       mat(f"Seedling green leaf {n+1}",(.12+.04*n,.47-.08*n,.06),.52),flutter)
        leaves.append((hinge,flutter,leaf,side,fraction))
    for f,a in enumerate(angles,1):
        u=(f-1)/(frames-1)
        for j,(hinge,flutter,leaf,side,frac) in enumerate(leaves):
            hinge.location=center(frac,length,a);hinge.rotation_euler=(0,a*frac,0)
            flutter.rotation_euler=(.12*math.sin(2*math.pi*cycles*u+j*.7)*math.sin(math.pi*u),0,math.pi if side<0 else 0)
            for prop in ("location","rotation_euler"):hinge.keyframe_insert(data_path=prop,frame=f)
            flutter.keyframe_insert(data_path="rotation_euler",frame=f)
    for hinge,flutter,leaf,side,frac in leaves:
        for o in (hinge,flutter):
            for fc in o.animation_data.action.fcurves:
                for p in fc.keyframe_points:p.interpolation='LINEAR'
    rootmat=mat("Fixed shallow root amber",(.26,.12,.045),.78)
    roots=[]
    for side in (-1,1):
        roots.append(fixed_root(s,"Fixed base root toward side "+str(side),[(0,0,BASE_Z),(side*.10,-.035,.02),(side*.25,-.12,-.04)],rootmat))
    roots.append(fixed_root(s,"Fixed base tap root",[(0,0,BASE_Z),(0,-.03,-.017),(.035,-.09,-.10)],rootmat))
    # Cross-section reference ground beneath the visible shallow root end.
    ground=mesh(s,"Synthetic soil reference surface",[(-1.6,-1.3,0),(1.6,-1.3,0),(1.6,1.3,0),(-1.6,1.3,0)],[(0,1,2,3)],
                mat("Original muted soil",(.14,.081,.038),.85))
    s.frame_set(1);return s,stem,leaves,roots,ground,angles


def demo(s,length,leaf_span):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((0,0,length*.55))
    for n,off,power,size in (("key",(-3,-3,4),550,3),("fill",(3,-1,3),160,3),("rim",(1,3,4),300,2)):
        d=bpy.data.lights.new("Demo "+n,'AREA');d.energy=power;d.size=size
        o=obj(s,"Demo "+n,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed seedling camera");d.type='ORTHO';d.ortho_scale=max(1.6,length+2*leaf_span+.35)
    cam=obj(s,"Fixed seedling camera",d,center+Vector((.55,-4,1.6)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,angles,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    choices=(("neutral",1),("positive",1+max(range(len(angles)),key=angles.__getitem__)),
             ("negative",1+min(range(len(angles)),key=angles.__getitem__)))
    for label,f in choices:
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--length",required=True,type=float)
    p.add_argument("--max-angle",required=True,type=float);p.add_argument("--cycles",required=True,type=int)
    p.add_argument("--leaf-span",required=True,type=float);p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,stem,leaves,roots,ground,angles=build(frames=a.frames,length=a.length,max_angle=a.max_angle,cycles=a.cycles,leaf_span=a.leaf_span,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.length,a.leaf_span);render_demo(s,angles,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"seedling_wind_bend.blend"))
    print(json.dumps({"scene":s.name,"frames":a.frames,"cycles":a.cycles,"scope":"Prescribed anchored bend, not airflow or plant mechanics."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Bend error: {exc}",file=sys.stderr);sys.exit(2)

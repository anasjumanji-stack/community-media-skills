"""Original synthetic contact/deformation study, not fluid simulation."""
import argparse, json, math, sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

SCENE_NAME="Water_Drop_Contact_Study"


def validate(frames,radius,flatten,rebound):
    if type(frames) is not int or not 24<=frames<=120:
        raise ValueError("frames must be integer in [24,120]")
    for value,lo,hi,label in ((radius,.08,.35,"radius"),(flatten,.35,.70,"flatten"),
                              (rebound,.08,.45,"rebound")):
        if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
            raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)


def pose(u,flatten,rebound):
    if not 0<=u<=1:
        raise ValueError("pose parameter outside 0..1")
    if u<=.25:
        sz=1+(flatten-1)*smooth(u/.25)
        clearance=0
    elif u<=.55:
        sz=flatten+(1.08-flatten)*smooth((u-.25)/.30)
        clearance=rebound*math.sin(math.pi*(u-.25)/.60)**2
    elif u<=.85:
        sz=1.08+(.82-1.08)*smooth((u-.55)/.30)
        clearance=rebound*math.sin(math.pi*(u-.25)/.60)**2
    else:
        sz=.82+.18*smooth((u-.85)/.15)
        clearance=0
    horizontal=1/math.sqrt(sz)
    return horizontal,sz,clearance


def mat(name,color,rough=.5,metal=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metal
    return m


def obj(scene,name,mesh=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,mesh);scene.collection.objects.link(o);o.location=loc
    return o


def sphere(scene,r,m):
    me=bpy.data.meshes.new("Droplet ellipsoid geometry")
    bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=36,v_segments=24,radius=r)
    bm.to_mesh(me);bm.free();me.materials.append(m)
    for p in me.polygons:p.use_smooth=True
    return obj(scene,"Deforming synthetic droplet",me)


def ring_mesh(scene,r,m):
    verts=[];faces=[];major=48;minor=8;thick=.012
    for i in range(major):
        a=2*math.pi*i/major
        for j in range(minor):
            b=2*math.pi*j/minor;rr=r+thick*math.cos(b)
            verts.append((rr*math.cos(a),rr*math.sin(a),thick*math.sin(b)))
    for i in range(major):
        for j in range(minor):
            faces.append((i*minor+j,((i+1)%major)*minor+j,
                          ((i+1)%major)*minor+(j+1)%minor,i*minor+(j+1)%minor))
    me=bpy.data.meshes.new("Original surface ring mesh");me.from_pydata(verts,[],faces);me.update()
    me.materials.append(m)
    for p in me.polygons:p.use_smooth=True
    return obj(scene,"Expanding illustrative contact ring",me,(0,0,.015))


def build(*,frames,radius,flatten,rebound,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,radius,flatten,rebound)
    scene=bpy.data.scenes.new(SCENE_NAME);scene.world=None
    scene.frame_start=1;scene.frame_end=frames;scene.render.fps=24
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=8
    scene.cycles.use_denoising=False;scene.cycles.seed=0
    scene.render.threads_mode='FIXED';scene.render.threads=2
    scene.render.resolution_x=scene.render.resolution_y=96;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    me=bpy.data.meshes.new("Flat illustrative water surface")
    me.from_pydata([(-2,-2,0),(2,-2,0),(2,2,0),(-2,2,0)],[],[(0,1,2,3)])
    me.materials.append(mat("Synthetic teal surface",(.06,.26,.30),.29,.08))
    surface=obj(scene,"Water level z=0",me)
    drop=sphere(scene,radius,mat("Glossy illustrative droplet",(.10,.42,.54),.19,.13))
    ring=ring_mesh(scene,radius*1.12,mat("Surface ring highlight",(.24,.55,.55),.28,.08))
    for f in range(1,frames+1):
        u=(f-1)/(frames-1);h,z,clearance=pose(u,flatten,rebound)
        drop.scale=(h,h,z);drop.location=(0,0,radius*z+clearance)
        drop.keyframe_insert(data_path="scale",frame=f)
        drop.keyframe_insert(data_path="location",frame=f)
        expansion=smooth(u);growth=1+2.2*expansion
        ring.scale=(growth,growth,max(.15,1-.85*expansion))
        ring.keyframe_insert(data_path="scale",frame=f)
    for o in (drop,ring):
        for fc in o.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='LINEAR'
    scene.frame_set(1)
    return scene,drop,ring,surface


def demo(scene,radius,rebound):
    if scene.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=scene
    center=Vector((0,0,(2*radius+rebound)*.43))
    for name,loc,power,size in (("Key",(-2,-3,4),430,2.5),("Fill",(3,-1,2),150,3),
                                ("Rim",(1,3,3),260,2)):
        d=bpy.data.lights.new("Demo "+name,'AREA');d.energy=power;d.size=size
        o=obj(scene,"Demo "+name,d,loc);o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed contact camera");d.type='ORTHO';d.ortho_scale=max(1.5,radius*8)
    camera=obj(scene,"Fixed contact camera",d,center+Vector((1.4,-3.8,2.1)))
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler();scene.camera=camera


def render_demo(scene,directory):
    if scene.name!=SCENE_NAME or scene.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=scene
    for label,u in (("contact",0),("flattened",.25),("rebound",.55)):
        scene.frame_set(round(1+(scene.frame_end-1)*u))
        scene.render.filepath=str(directory/f"{label}.png")
        bpy.ops.render.render(write_still=True,scene=scene.name)
    scene.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--radius",required=True,type=float)
    p.add_argument("--flatten",required=True,type=float);p.add_argument("--rebound",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true")
    p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    scene,drop,ring,surface=build(frames=a.frames,radius=a.radius,flatten=a.flatten,rebound=a.rebound,
                                  authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(scene,a.radius,a.rebound);render_demo(scene,out)
        if a.save_blend:
            bpy.context.window.scene=scene;scene.frame_set(1)
            bpy.ops.wm.save_as_mainfile(filepath=str(out/"water_contact.blend"))
    print(json.dumps({"scene":scene.name,"frames":a.frames,"scope":"Synthetic pose study, not fluid solver."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Contact error: {exc}",file=sys.stderr);sys.exit(2)

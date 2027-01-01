"""Original independently translating stylized cloud layers, not meteorology."""
import argparse,json,math,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
SCENE_NAME="Cloud_Layer_Drift_Study"


def validate(frames,layers,base_drift,altitude_gap):
    if type(frames) is not int or not 24<=frames<=120:raise ValueError("frames must be integer in [24,120]")
    if type(layers) is not int or not 2<=layers<=4:raise ValueError("layers must be integer in [2,4]")
    for v,lo,hi,l in ((base_drift,.25,.80,"base-drift"),(altitude_gap,.4,.8,"altitude-gap")):
        if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError(f"{l} must be finite in [{lo},{hi}]")


def layer_pose(index,frames,layer,base_drift,gap):
    u=index/(frames-1);p=u*u*(3-2*u)
    return (-.55+.16*math.sin(layer*1.7)+base_drift*(1+.45*layer)*p,
            .45*layer,.45+layer*gap)


def mat(name,c,emission=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*c,1)
    p.inputs["Roughness"].default_value=.82
    p.inputs["Emission Color"].default_value=(*c,1);p.inputs["Emission Strength"].default_value=emission
    return m


def obj(s,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;return o


def cloud_mesh(layer,material):
    # Unique hand-authored lobe distribution; each layer is independently owned.
    vv=[];ff=[];n=4+layer
    for j in range(n):
        bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=18,v_segments=12,radius=1)
        bm.verts.ensure_lookup_table();bm.verts.index_update()
        x=(j-(n-1)/2)*.245
        center=(x,.045*math.sin(j*1.9+layer),.055*math.sin(j*1.6+layer*.7))
        dims=(.32+.034*math.sin(j*.9+layer),.17+.022*math.cos(j*1.2),.15+.045*(.5+.5*math.cos(j*1.4+layer)))
        start=len(vv)
        for v in bm.verts:vv.append(tuple(center[k]+v.co[k]*dims[k] for k in range(3)))
        for f in bm.faces:ff.append(tuple(start+v.index for v in f.verts))
        bm.free()
    me=bpy.data.meshes.new(f"Original cloud-lobe geometry {layer+1}");me.from_pydata(vv,[],ff);me.update();me.materials.append(material)
    for p in me.polygons:p.use_smooth=True
    return me


def build(*,frames,layers,base_drift,altitude_gap,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(frames,layers,base_drift,altitude_gap)
    s=bpy.data.scenes.new(SCENE_NAME);s.frame_start=1;s.frame_end=frames;s.render.fps=24
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=False;s.cycles.seed=0
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=s.render.resolution_y=96
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    world=bpy.data.worlds.new("Original synthetic blue sky");world.use_nodes=True
    bg=world.node_tree.nodes.get("Background");bg.inputs["Color"].default_value=(.12,.29,.47,1);bg.inputs["Strength"].default_value=.60;s.world=world
    clouds=[]
    for i in range(layers):
        c=(.55+.07*i,.64+.06*i,.73+.05*i)
        o=obj(s,f"Independent cloud layer {i+1}",cloud_mesh(i,mat(f"Original cloud tone {i+1}",c,.13)))
        clouds.append(o)
        for j in range(frames):
            o.location=layer_pose(j,frames,i,base_drift,altitude_gap);o.keyframe_insert(data_path="location",frame=j+1)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    s.frame_set(1);return s,clouds


def demo(s,layers,base_drift,gap):
    if s.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=s;center=Vector((base_drift*(1+.45*(layers-1))/2-.25,.4,.45+(layers-1)*gap/2))
    sun=bpy.data.lights.new("Fixed cloud key sun",'SUN');sun.energy=1.4;sun.angle=.10
    lamp=obj(s,"Fixed cloud key sunlight",sun);lamp.rotation_euler=Vector((.5,.7,-1)).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed cloud-layer camera");d.type='ORTHO';d.ortho_scale=max(2.9,base_drift*(1+.45*(layers-1))+2.1,(layers-1)*gap+1.1)
    cam=obj(s,"Fixed cloud-layer camera",d,center+Vector((.15,-5,.12)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.camera=cam


def render_demo(s,directory):
    if s.name!=SCENE_NAME or s.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=s
    for label,f in (("start",1),("middle",(1+s.frame_end)//2),("end",s.frame_end)):
        s.frame_set(f);s.render.filepath=str(directory/f"{label}.png");bpy.ops.render.render(write_still=True,scene=s.name)
    s.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int);p.add_argument("--layers",required=True,type=int)
    p.add_argument("--base-drift",required=True,type=float);p.add_argument("--altitude-gap",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    s,clouds=build(frames=a.frames,layers=a.layers,base_drift=a.base_drift,altitude_gap=a.altitude_gap,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(s,a.layers,a.base_drift,a.altitude_gap);render_demo(s,out)
        if a.save_blend:
            bpy.context.window.scene=s;s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"cloud_drift.blend"))
    print(json.dumps({"scene":s.name,"layers":a.layers,"frames":a.frames,"scope":"Synthetic prescribed cloud drift, not meteorology."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Cloud error: {exc}",file=sys.stderr);sys.exit(2)

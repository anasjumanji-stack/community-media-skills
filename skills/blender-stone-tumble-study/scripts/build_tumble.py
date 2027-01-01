"""Original polygon-pivot tumble in a new synthetic Blender scene."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector

SCENE_NAME="Stone_Tumble_Study"
# Counterclockwise convex cross-section with first bottom edge horizontal.
POLY=((-0.52,-0.40),(.38,-.40),(.61,-.08),(.34,.45),(-.31,.52),(-.62,.09))


def validate(turns,frames_per_turn,scale,width):
    if type(turns) is not int or not 1<=turns<=6:raise ValueError("turns must be integer in [1,6]")
    if type(frames_per_turn) is not int or not 8<=frames_per_turn<=32:
        raise ValueError("frames-per-turn must be integer in [8,32]")
    for value,lo,hi,label in ((scale,.30,1.20,"scale"),(width,.20,1.00,"width")):
        if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
            raise ValueError(f"{label} must be finite in [{lo},{hi}]")


def rot(xz,angle):
    x,z=xz;c,s=math.cos(angle),math.sin(angle)
    return (c*x+s*z,-s*x+c*z)


def poses(turns,frames_per_turn,scale):
    poly=[(x*scale,z*scale) for x,z in POLY]
    trans=(0,-poly[0][1]);theta=0
    rows=[];pivots=[];n=len(poly)
    for step in range(turns):
        pivot_idx=(step+1)%n;next_idx=(step+2)%n
        base=poly[pivot_idx];pb=rot(base,theta)
        pivot=(trans[0]+pb[0],trans[1]+pb[1])
        edge=(poly[next_idx][0]-base[0],poly[next_idx][1]-base[1])
        dx,dz=rot(edge,theta)
        angle=math.atan2(dz,dx)%(2*math.pi)
        if not 0<angle<math.pi:raise ValueError("invalid convex pivot geometry")
        pivots.append((pivot_idx,pivot))
        for f in range(frames_per_turn+1):
            if step>0 and f==0:continue
            u=f/frames_per_turn;ease=u*u*(3-2*u);a=theta+angle*ease
            q=rot(base,a);t=(pivot[0]-q[0],pivot[1]-q[1])
            zmin=min(rot(p,a)[1]+t[1] for p in poly)
            if zmin< -1e-8 or abs(zmin)>1e-8:raise ValueError("analytic floor contact failure")
            rows.append((a,t,pivot_idx,pivot))
        theta=rows[-1][0];trans=rows[-1][1]
    return poly,rows,pivots


def mat(name,rgb):
    m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*rgb,1)
    p.inputs["Roughness"].default_value=.8;return m


def obj(scene,name,data=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=loc;return o


def rock_mesh(poly,width):
    n=len(poly);verts=[(x,y,z) for y in (-width/2,width/2) for x,z in poly]
    # Cap faces and each ground-bearing extruded edge. No rounding modifier,
    # so the actual contact mesh contains exactly the analytically used vertices.
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    for i in range(n):
        j=(i+1)%n;faces.append((i,n+i,n+j,j))
    me=bpy.data.meshes.new("Original faceted stone mesh");me.from_pydata(verts,[],faces);me.update()
    colors=((.28,.25,.21),(.38,.32,.25),(.23,.22,.19),(.43,.36,.27))
    for j,c in enumerate(colors):me.materials.append(mat(f"Stone facet tone {j+1}",c))
    for p in me.polygons:p.material_index=p.index%len(colors)
    return me


def build(*,turns,frames_per_turn,scale,width,authorized=False):
    if not authorized:raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):raise ValueError("synthetic scene name already exists")
    validate(turns,frames_per_turn,scale,width)
    poly,rows,pivots=poses(turns,frames_per_turn,scale)
    scene=bpy.data.scenes.new(SCENE_NAME);scene.world=None;scene.frame_start=1;scene.frame_end=len(rows)
    scene.render.fps=24;scene.render.engine='CYCLES';scene.cycles.device='CPU'
    scene.cycles.samples=8;scene.cycles.use_denoising=False;scene.cycles.seed=0
    scene.render.threads_mode='FIXED';scene.render.threads=2
    scene.render.resolution_x=scene.render.resolution_y=96;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    stone=obj(scene,"Original angular tumbling stone",rock_mesh(poly,width))
    stone.rotation_mode='XYZ'
    mark=obj(scene,"Current exact pivot marker");mark.empty_display_type='SPHERE';mark.empty_display_size=.07
    end=rows[-1][1][0];half=max(3,end/2+2)
    me=bpy.data.meshes.new("Synthetic flat floor")
    me.from_pydata([(end/2-half,-3,0),(end/2+half,-3,0),(end/2+half,3,0),(end/2-half,3,0)],[],[(0,1,2,3)])
    me.materials.append(mat("Synthetic stone-dust floor",(.18,.17,.16)))
    floor=obj(scene,"Floor z=0",me)
    for f,(angle,t,idx,pivot) in enumerate(rows,1):
        stone.location=(t[0],0,t[1]);stone.rotation_euler=(0,angle,0)
        stone.keyframe_insert(data_path="location",frame=f)
        stone.keyframe_insert(data_path="rotation_euler",frame=f)
        mark.location=(pivot[0],0,pivot[1]);mark.keyframe_insert(data_path="location",frame=f)
    for o in (stone,mark):
        for fc in o.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='LINEAR'
    scene.frame_set(1)
    return scene,stone,mark,floor,rows,pivots


def demo(scene,rows,scale):
    if scene.name!=SCENE_NAME or bpy.data.filepath:raise ValueError("synthetic scene only")
    bpy.context.window.scene=scene
    center=Vector((rows[-1][1][0]/2,0,.45*scale))
    for name,off,power,size in (("key",(-3,-4,5),650,3),("fill",(4,-2,3),150,3),("rim",(1,3,4),290,2)):
        d=bpy.data.lights.new("Demo "+name,'AREA');d.energy=power;d.size=size
        o=obj(scene,"Demo "+name,d,center+Vector(off));o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    d=bpy.data.cameras.new("Fixed tumble camera");d.type='ORTHO';d.ortho_scale=max(2.4,rows[-1][1][0]+2.2*scale)
    cam=obj(scene,"Fixed tumble camera",d,center+Vector((1,-5,2.4)))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.camera=cam


def render_demo(scene,directory):
    if scene.name!=SCENE_NAME or scene.camera is None:raise ValueError("synthetic camera required")
    bpy.context.window.scene=scene
    for label,f in (("start",1),("midpoint",(1+scene.frame_end)//2),("end",scene.frame_end)):
        scene.frame_set(f);scene.render.filepath=str(directory/f"{label}.png")
        bpy.ops.render.render(write_still=True,scene=scene.name)
    scene.frame_set(1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--turns",required=True,type=int);p.add_argument("--frames-per-turn",required=True,type=int)
    p.add_argument("--scale",required=True,type=float);p.add_argument("--width",required=True,type=float)
    p.add_argument("--save-blend",action="store_true");p.add_argument("--render-demo",action="store_true")
    p.add_argument("--output-dir",type=Path);a=p.parse_args(argv)
    if (a.save_blend or a.render_demo)!=(a.output_dir is not None):raise ValueError("output directory required exactly with save/render")
    if a.output_dir is not None:
        out=a.output_dir.absolute()
        if out.exists() or out.is_symlink():raise ValueError("output directory must not exist")
    scene,stone,mark,floor,rows,pivots=build(turns=a.turns,frames_per_turn=a.frames_per_turn,scale=a.scale,width=a.width,authorized=a.create_blank_test_scene)
    if a.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if a.render_demo:demo(scene,rows,a.scale);render_demo(scene,out)
        if a.save_blend:
            bpy.context.window.scene=scene;scene.frame_set(1)
            bpy.ops.wm.save_as_mainfile(filepath=str(out/"stone_tumble.blend"))
    print(json.dumps({"scene":scene.name,"frames":scene.frame_end,"turns":a.turns,"scope":"Polygon-pivot study, no rigid-body simulation."}))


if __name__=="__main__":
    try:main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (OSError,ValueError) as exc:print(f"Tumble error: {exc}",file=sys.stderr);sys.exit(2)

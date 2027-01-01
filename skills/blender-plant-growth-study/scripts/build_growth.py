#!/usr/bin/env python3
"""Author a synthetic seed, soil, growing stem and unfolding leaf animation."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

SCENE_NAME="Plant_Growth_Study"
BASE_Z=-.24
STEM_RINGS=25
STEM_SIDES=12


def validate(frames,height,leaf_span):
    if type(frames) is not int or not 24 <= frames <= 240:
        raise ValueError("frames must be an integer in [24,240]")
    if not math.isfinite(height) or not .75 <= height <= 2.5:
        raise ValueError("height must be finite in [.75,2.5]")
    if not math.isfinite(leaf_span) or not .2 <= leaf_span <= 1:
        raise ValueError("leaf-span must be finite in [.2,1]")


def material(name,color,roughness=.72):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*color,1)
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=(*color,1)
    shader.inputs["Roughness"].default_value=roughness
    return mat


def parented(scene,name,data=None,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data)
    scene.collection.objects.link(o)
    o.parent=parent
    o.location=loc
    return o


def primitive(scene,name,loc,scale,mat,shape="sphere",parent=None):
    mesh=bpy.data.meshes.new(name)
    bm=bmesh.new()
    if shape=="sphere":
        bmesh.ops.create_uvsphere(bm,u_segments=18,v_segments=12,radius=1)
    else:
        bmesh.ops.create_cube(bm,size=2)
    for v in bm.verts:
        for c in range(3):
            v.co[c]*=scale[c]
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    if shape=="sphere":
        for polygon in mesh.polygons:
            polygon.use_smooth=True
    return parented(scene,name,mesh,parent,loc)


def stem_center(t,height):
    """Full stem centerline, base fixed even while shape changes."""
    return Vector((.12*height*math.sin(t*math.pi*.80),0,BASE_Z+(height-BASE_Z)*t))


def rings(height,radius):
    verts=[]
    for i in range(STEM_RINGS):
        t=i/(STEM_RINGS-1)
        center=stem_center(t,height)
        r=radius*(1-.63*t)
        for j in range(STEM_SIDES):
            a=2*math.pi*j/STEM_SIDES
            verts.append((center.x+r*math.cos(a),center.y+r*math.sin(a),center.z))
    return verts


def stem_mesh(scene,height,mat):
    initial_height=-.16
    short=rings(initial_height,.036)
    extended=rings(height,.045)
    faces=[]
    for i in range(STEM_RINGS-1):
        for j in range(STEM_SIDES):
            nj=(j+1)%STEM_SIDES
            faces.append((i*STEM_SIDES+j,i*STEM_SIDES+nj,
                          (i+1)*STEM_SIDES+nj,(i+1)*STEM_SIDES+j))
    faces.extend([tuple(reversed(range(STEM_SIDES))),
                  tuple((STEM_RINGS-1)*STEM_SIDES+j for j in range(STEM_SIDES))])
    mesh=bpy.data.meshes.new("Original growing stem geometry")
    mesh.from_pydata(short,[],faces)
    mesh.update()
    mesh.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth=True
    obj=parented(scene,"Growing stem",mesh)
    obj.shape_key_add(name="Seed stem basis")
    shape=obj.shape_key_add(name="Emergence and elongation")
    for i,v in enumerate(extended):
        shape.data[i].co=v
    return obj,shape


def leaf_geometry(span,opened):
    # Lenticular leaf with longitudinal curve and a crease-like middle ridge.
    # The curled basis is narrow in X and tall in Z; open shape broadens in X/Y.
    verts=[(0,0,0)]
    sections=12
    for i in range(1,sections):
        t=i/sections
        width=.29*span*math.sin(math.pi*t)**.85
        for side in (-1,0,1):
            if opened:
                x=span*t
                y=side*width
                z=.10*span*math.sin(math.pi*t)+(0 if side else .035*span*math.sin(math.pi*t))
            else:
                x=.22*span*t
                y=side*width*.16
                z=.77*span*t+.11*span*math.sin(math.pi*t)
            verts.append((x,y,z))
    verts.append((span if opened else .22*span,0,0 if opened else .77*span))
    faces=[(0,1,2),(0,2,3)]
    for i in range(sections-2):
        a=1+3*i
        b=a+3
        faces.extend([(a,b,b+1,a+1),(a+1,b+1,b+2,a+2)])
    last=1+3*(sections-2)
    tip=len(verts)-1
    faces.extend([(last,last+1,tip),(last+1,last+2,tip)])
    return verts,faces


def make_leaf(scene,name,span,mat,root):
    curled,faces=leaf_geometry(span,False)
    opened,_=leaf_geometry(span,True)
    me=bpy.data.meshes.new(f"{name} original unfolding mesh")
    me.from_pydata(curled,[],faces)
    me.update()
    me.materials.append(mat)
    obj=parented(scene,name,me,root)
    obj.shape_key_add(name="Curled leaf basis")
    shape=obj.shape_key_add(name="Leaf unfurls")
    for i,v in enumerate(opened):
        shape.data[i].co=v
    mod=obj.modifiers.new("Thin leaf thickness","SOLIDIFY")
    mod.thickness=.012
    mod.offset=0
    return obj,shape


def setkey(obj,path,frame):
    obj.keyframe_insert(data_path=path,frame=frame)


def animate_linear(data):
    if data.animation_data and data.animation_data.action:
        for fc in data.animation_data.action.fcurves:
            for p in fc.keyframe_points:
                p.interpolation='LINEAR'
            fc.update()


def build_growth(*,frames,height,leaf_span,authorized=False):
    if not authorized:
        raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):
        raise ValueError("synthetic scene name already exists")
    validate(frames,height,leaf_span)
    scene=bpy.data.scenes.new(SCENE_NAME)
    scene.world=None
    scene.frame_start=1
    scene.frame_end=frames
    scene.render.fps=24
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=8
    scene.cycles.use_denoising=False
    scene.cycles.seed=0
    scene.render.resolution_x=96
    scene.render.resolution_y=96
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    soil=material("Warm synthetic loam",(.28,.13,.06))
    soil2=material("Light clay soil layer",(.39,.21,.10))
    pebble=material("Original mineral grains",(.44,.28,.14))
    bark=material("Seed warm coat",(.47,.24,.08))
    stem_mat=material("Growing stem green",(.15,.40,.09),.60)
    leaf_mats=(material("Fresh yellow green leaf",(.24,.53,.09),.55),
               material("Fresh deep green leaf",(.08,.35,.10),.55))
    # An explicit stylized soil cross-section with exposed central seed recess.
    # Side beds have visible upper elevations; rear bed frames the seed from behind.
    for side in (-1,1):
        primitive(scene,"Cross-section topsoil bed", (side*.71,.13,-.22),(.51,.66,.22),soil,"cube")
        primitive(scene,"Cross-section mineral layer",(side*.71,.13,-.49),(.51,.66,.07),soil2,"cube")
    primitive(scene,"Rear soil bed",(0,.63,-.23),(1.22,.26,.23),soil,"cube")
    primitive(scene,"Recess lower soil",(0,-.08,-.49),(.21,.47,.07),soil2,"cube")
    for i in range(16):
        side=-1 if i%2==0 else 1
        xx=side*(.27+.87*((i*7)%17)/16)
        yy=-.45+.75*((i*11)%17)/16
        primitive(scene,"Hand-modeled surface aggregate",(xx,yy,.015),
                  (.046+.02*(i%3),.035+.01*(i%2),.022),pebble)
    seed=[]
    # Paired seed volumes open apart, visually revealing the growing stem.
    for side in (-1,1):
        pivot=parented(scene,f"Seed half {'left' if side<0 else 'right'} hinge",
                       loc=(side*.09,-.015,-.28))
        piece=primitive(scene,"Seed coat half",(side*.045,0,0),(.10,.11,.14),
                        bark,parent=pivot)
        seed.append((side,pivot,piece))
    stem,stem_shape=stem_mesh(scene,height,stem_mat)
    leaves={}
    for j,(name,side,fraction) in enumerate((("Lower leaf",-1,.59),("Upper leaf",1,.83))):
        hinge=parented(scene,f"{name} hinge")
        leaf,shape=make_leaf(scene,name,leaf_span*(.86 if j==0 else 1),leaf_mats[j],hinge)
        leaves[name]=(hinge,leaf,shape,side,fraction)
    # All changes occur at integer frames. A continuous smooth parameter drives
    # actual shape-key values, hinge location, opening rotation and scale.
    for f in range(1,frames+1):
        u=(f-1)/(frames-1)
        def ease(t):
            t=max(0,min(1,t))
            return t*t*(3-2*t)
        progress=ease((u-.10)/.90)
        stem_shape.value=progress
        stem_shape.keyframe_insert(data_path="value",frame=f)
        split=ease((u-.05)/.36)
        for side,pivot,piece in seed:
            pivot.location=(side*(.09+.13*split),-.015,-.28-.035*split)
            pivot.rotation_euler=(0,side*.70*split,0)
            setkey(pivot,"location",f)
            setkey(pivot,"rotation_euler",f)
        for j,(name,(hinge,leaf,shape,side,fraction)) in enumerate(leaves.items()):
            # Hinge follows exact interpolated stem center; leaves wait until the
            # stem has actually emerged. Later unfolding has staggered timing.
            short=stem_center(fraction,-.16)
            long=stem_center(fraction,height)
            hinge.location=short.lerp(long,progress)
            opening=ease((u-(.37+.10*j))/(.50-.06*j))
            growing=ease((u-(.30+.08*j))/(.55-.04*j))
            hinge.rotation_euler=(0,-.30*(1-opening),math.pi if side<0 else 0)
            hinge.scale=(.015+.985*growing,)*3
            setkey(hinge,"location",f)
            setkey(hinge,"rotation_euler",f)
            setkey(hinge,"scale",f)
            shape.value=opening
            shape.keyframe_insert(data_path="value",frame=f)
    animate_linear(stem.data.shape_keys)
    for _,pivot,_ in seed:
        animate_linear(pivot)
    for hinge,leaf,shape,_,_ in leaves.values():
        animate_linear(hinge)
        animate_linear(leaf.data.shape_keys)
    scene.frame_set(1)
    return scene,stem,seed,leaves


def make_demo(scene,height,leaf_span):
    if scene.name!=SCENE_NAME or bpy.data.filepath:
        raise ValueError("demo available only in new synthetic scene")
    bpy.context.window.scene=scene
    target=Vector((0,0,(height-.48)/2))
    for label,offset,power,size in (("key",(-3,-4,5),650,3),("fill",(4,-2,3),180,4),
                                  ("rim",(1,4,4),400,2)):
        data=bpy.data.lights.new(f"Demo {label}",'AREA')
        data.energy=power
        data.size=size
        ob=parented(scene,f"Demo {label}",data,loc=target+Vector(offset))
        ob.rotation_euler=(target-ob.location).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new("Fixed study camera")
    data.type='ORTHO'
    data.ortho_scale=max(3.0,height+1.15,leaf_span*2+.9)
    cam=parented(scene,"Fixed study camera",data,loc=target+Vector((1.15,-6,2.6)))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.camera=cam


def render_demo(scene,directory):
    if scene.name!=SCENE_NAME or scene.camera is None:
        raise ValueError("needs synthetic scene with its fixed preview camera")
    bpy.context.window.scene=scene
    frames=(1,(1+scene.frame_end)//2,scene.frame_end)
    try:
        for label,f in zip(("seed_start","emergence_midpoint","unfolded_end"),frames):
            scene.frame_set(f)
            scene.render.filepath=str(directory/f"{label}.png")
            bpy.ops.render.render(write_still=True,scene=scene.name)
    finally:
        scene.frame_set(1)


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--frames",required=True,type=int)
    p.add_argument("--height",required=True,type=float)
    p.add_argument("--leaf-span",required=True,type=float)
    p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true")
    p.add_argument("--output-dir",type=Path)
    return p


def main(argv=None):
    args=parser().parse_args(argv)
    if (args.save_blend or args.render_demo)!=(args.output_dir is not None):
        raise ValueError("output directory required exactly when saving or rendering")
    if args.output_dir is not None:
        out=args.output_dir.absolute()
        if out.exists() or out.is_symlink():
            raise ValueError("output directory must not exist")
    scene,stem,seed,leaves=build_growth(frames=args.frames,height=args.height,
        leaf_span=args.leaf_span,authorized=args.create_blank_test_scene)
    if args.output_dir is not None:
        out.mkdir(mode=0o700,parents=False,exist_ok=False)
        if args.render_demo:
            make_demo(scene,args.height,args.leaf_span)
            render_demo(scene,out)
        if args.save_blend:
            bpy.context.window.scene=scene
            scene.frame_set(1)
            bpy.ops.wm.save_as_mainfile(filepath=str(out/"plant_growth.blend"))
    print(json.dumps({"scene":scene.name,"frames":[scene.frame_start,scene.frame_end],
        "full_stem_height":args.height,"leaf_span":args.leaf_span,
        "scope":"Synthetic illustrative deformation; not a biological simulation."}))


if __name__=="__main__":
    try:
        main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (ValueError,OSError) as exc:
        print(f"Plant growth error: {exc}",file=sys.stderr)
        sys.exit(2)

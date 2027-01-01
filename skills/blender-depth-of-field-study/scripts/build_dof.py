#!/usr/bin/env python3
"""Create a fixed-camera, actual depth-of-field synthetic comparison in Blender."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCENE_NAME="Depth_Of_Field_Study"
WIDTH,HEIGHT=144,96
SENSOR_WIDTH=36
CENTERS={"near":.20,"middle":.50,"far":.80}
BOARD_FRACTION=.21
BOARD_HEIGHT_FRACTION=.58
PATTERN_STRIPES=6


def validate(distances,lens,f_stop):
    if not all(type(x) in (int,float) and .6<=x<=10 and math.isfinite(x) for x in distances):
        raise ValueError("distances must be finite in [.6,10]")
    if not distances[1]-distances[0]>=.15 or not distances[2]-distances[1]>=.15:
        raise ValueError("near, middle, far must be increasing with gaps >=.15")
    if type(lens) not in (int,float) or not 25<=lens<=85 or not math.isfinite(lens):
        raise ValueError("lens-mm must be finite in [25,85]")
    if type(f_stop) not in (int,float) or not .2<=f_stop<=16 or not math.isfinite(f_stop):
        raise ValueError("f-stop must be finite in [.2,16]")


def emission_material(name,rgb):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    e=nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value=(*rgb,1)
    e.inputs["Strength"].default_value=1
    out=nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(e.outputs["Emission"],out.inputs["Surface"])
    return mat


def board(scene,label,depth,lens,white,black):
    # Place boards so all have equal pinhole-projected dimensions and distinct
    # horizontal regions. Surfaces lie at exact camera-axis depth.
    scale=depth*SENSOR_WIDTH/lens
    x=(CENTERS[label]-.5)*scale
    halfw=BOARD_FRACTION*scale/2
    halfh=BOARD_HEIGHT_FRACTION*scale*(HEIGHT/WIDTH)/2
    verts=[];faces=[]
    for index in range(PATTERN_STRIPES):
        xa=x-halfw+2*halfw*index/PATTERN_STRIPES
        xb=x-halfw+2*halfw*(index+1)/PATTERN_STRIPES
        n=len(verts)
        verts.extend([(xa,depth,1.5-halfh),(xb,depth,1.5-halfh),
                      (xb,depth,1.5+halfh),(xa,depth,1.5+halfh)])
        faces.append((n,n+1,n+2,n+3))
    mesh=bpy.data.meshes.new(f"{label} original stripe board geometry")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    mesh.materials.append(white)
    mesh.materials.append(black)
    for poly in mesh.polygons:
        poly.material_index=poly.index%2
    obj=bpy.data.objects.new(f"{label} depth subject",mesh)
    scene.collection.objects.link(obj)
    return obj


def build_study(*,near_distance,middle_distance,far_distance,lens_mm,f_stop,authorized=False):
    if not authorized:
        raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires a fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME):
        raise ValueError("synthetic scene name already exists")
    distances=(near_distance,middle_distance,far_distance)
    validate(distances,lens_mm,f_stop)

    scene=bpy.data.scenes.new(SCENE_NAME)
    scene.world=None
    scene.render.engine='CYCLES'
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.cycles.device='CPU'
    scene.cycles.samples=32
    scene.cycles.seed=123
    scene.cycles.use_denoising=False
    scene.render.resolution_x=WIDTH
    scene.render.resolution_y=HEIGHT
    scene.render.resolution_percentage=100
    scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    # Neutral display transform removes an unnecessary variable between renders.
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=0
    scene.view_settings.gamma=1
    white=emission_material("Synthetic white stripe",(.85,.85,.85))
    black=emission_material("Synthetic dark stripe",(.015,.015,.015))
    subjects={name:board(scene,name,depth,lens_mm,white,black)
              for name,depth in zip(CENTERS,distances)}
    data=bpy.data.cameras.new("Fixed depth study camera")
    data.type='PERSP'
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=SENSOR_WIDTH
    data.lens=lens_mm
    data.clip_start=.01
    data.clip_end=100
    data.dof.use_dof=True
    data.dof.focus_object=None
    data.dof.focus_distance=near_distance
    data.dof.aperture_fstop=f_stop
    camera=bpy.data.objects.new("Fixed depth study camera",data)
    scene.collection.objects.link(camera)
    camera.location=(0,0,1.5)
    camera.rotation_euler=Vector((0,1,0)).to_track_quat('-Z','Y').to_euler()
    scene.camera=camera
    return scene,camera,subjects


def edge_proxies(pixels,width,height):
    """Mean horizontal adjacent-pixel luminance difference in board interiors."""
    if (width,height)!=(WIDTH,HEIGHT) or len(pixels)!=width*height*4:
        raise ValueError("expected the fixed synthetic render dimensions")
    def luminance(x,y):
        index=(y*width+x)*4
        r,g,b=pixels[index:index+3]
        return .2126*r+.7152*g+.0722*b
    result={}
    for name,center in CENTERS.items():
        # Deliberately inset inside panel, excluding outer-canvas edge borders.
        x0=math.ceil((center-.082)*width)
        x1=math.floor((center+.082)*width)
        y0=math.ceil(.28*height)
        y1=math.floor(.72*height)
        changes=[abs(luminance(x+1,y)-luminance(x,y))
                 for y in range(y0,y1) for x in range(x0,x1-1)]
        result[name]=sum(changes)/len(changes)
    return result


def compare_render(scene,camera,near,far,directory):
    if scene.name!=SCENE_NAME or scene.camera!=camera:
        raise ValueError("comparison only in synthetic study with its camera")
    bpy.context.window.scene=scene
    initial=camera.data.dof.focus_distance
    results={}
    try:
        for label,distance in (("near_focus",near),("far_focus",far)):
            camera.data.dof.focus_distance=distance
            bpy.context.view_layer.update()
            path=directory/f"{label}.png"
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=scene.name)
            image=bpy.data.images.load(str(path),check_existing=False)
            try:
                results[label]=edge_proxies(list(image.pixels),*image.size)
            finally:
                bpy.data.images.remove(image)
    finally:
        camera.data.dof.focus_distance=initial
        bpy.context.view_layer.update()
    return results


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--near-distance",required=True,type=float)
    p.add_argument("--middle-distance",required=True,type=float)
    p.add_argument("--far-distance",required=True,type=float)
    p.add_argument("--lens-mm",required=True,type=float)
    p.add_argument("--f-stop",required=True,type=float)
    p.add_argument("--render-compare",action="store_true")
    p.add_argument("--save-blend",action="store_true")
    p.add_argument("--output-dir",type=Path)
    return p


def main(argv=None):
    args=parser().parse_args(argv)
    if (args.save_blend or args.render_compare)!=(args.output_dir is not None):
        raise ValueError("output directory required exactly when saving or rendering")
    if args.output_dir is not None:
        output=args.output_dir.absolute()
        if output.exists() or output.is_symlink():
            raise ValueError("output directory must not exist")
    scene,camera,subjects=build_study(near_distance=args.near_distance,
        middle_distance=args.middle_distance,far_distance=args.far_distance,
        lens_mm=args.lens_mm,f_stop=args.f_stop,authorized=args.create_blank_test_scene)
    report={"scene":scene.name,"subject_depths":[args.near_distance,args.middle_distance,args.far_distance],
            "lens_mm":args.lens_mm,"f_stop":args.f_stop,
            "scope":"Synthetic edge proxy only; no image quality or real footage assessment."}
    if args.output_dir is not None:
        output.mkdir(mode=0o700,parents=False,exist_ok=False)
        if args.render_compare:
            report["edge_proxies"]=compare_render(scene,camera,args.near_distance,
                                                args.far_distance,output)
        if args.save_blend:
            bpy.context.window.scene=scene
            bpy.ops.wm.save_as_mainfile(filepath=str(output/"depth_of_field.blend"))
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    try:
        main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (ValueError,OSError) as exc:
        print(f"Depth study error: {exc}",file=sys.stderr)
        sys.exit(2)

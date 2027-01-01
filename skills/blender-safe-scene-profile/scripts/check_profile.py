"""Create an in-memory Blender scene and verify requested settings."""
import argparse
import json
import math
import sys

PREFIX = "SCENE_SETTINGS_REPORT="


def bounded_int(low, high):
    def parse(value):
        try:
            number = int(value)
        except (ValueError, OverflowError):
            raise argparse.ArgumentTypeError("invalid integer") from None
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"expected integer in {low}..{high}")
        return number
    return parse


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=bounded_int(64, 4096), required=True)
    parser.add_argument("--height", type=bounded_int(64, 4096), required=True)
    parser.add_argument("--fps", type=bounded_int(1, 120), required=True)
    parser.add_argument("--samples", type=bounded_int(1, 512), required=True)
    parser.add_argument("--threads", type=bounded_int(1, 64), required=True)
    parser.add_argument("--view-transform", choices=("Standard", "AgX"), required=True)
    return parser.parse_args(argv)


def create_scene(bpy, args):
    if not bpy.app.background or bpy.data.filepath:
        raise ValueError("requires_background_factory_startup_no_project")
    scene = bpy.data.scenes.new("SyntheticSettingsScene")
    mesh = bpy.data.meshes.new("SyntheticUnitCube")
    vertices = [(-.5,-.5,-.5), (.5,-.5,-.5), (.5,.5,-.5), (-.5,.5,-.5),
                (-.5,-.5,.5), (.5,-.5,.5), (.5,.5,.5), (-.5,.5,.5)]
    faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5),
             (2,3,7,6), (3,0,4,7)]
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    scene.collection.objects.link(bpy.data.objects.new("SyntheticCube", mesh))
    render = scene.render
    render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    render.threads_mode = "FIXED"
    render.threads = args.threads
    render.resolution_x = args.width
    render.resolution_y = args.height
    render.resolution_percentage = 100
    render.pixel_aspect_x = 1
    render.pixel_aspect_y = 1
    render.fps = args.fps
    render.fps_base = 1.0
    render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = args.view_transform
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    return scene


def snapshot(scene):
    render = scene.render
    return {
        "engine": render.engine, "cycles_device": scene.cycles.device,
        "samples": scene.cycles.samples, "threads_mode": render.threads_mode,
        "threads": render.threads, "width": render.resolution_x,
        "height": render.resolution_y, "resolution_percentage": render.resolution_percentage,
        "pixel_aspect_x": render.pixel_aspect_x, "pixel_aspect_y": render.pixel_aspect_y,
        "fps": render.fps, "fps_base": render.fps_base,
        "file_format": render.image_settings.file_format,
        "view_transform": scene.view_settings.view_transform,
        "exposure": scene.view_settings.exposure, "gamma": scene.view_settings.gamma,
        "object_count": len(scene.objects),
    }


def verify(actual, args):
    expected = {
        "engine": "CYCLES", "cycles_device": "CPU", "samples": args.samples,
        "threads_mode": "FIXED", "threads": args.threads,
        "width": args.width, "height": args.height, "resolution_percentage": 100,
        "pixel_aspect_x": 1.0, "pixel_aspect_y": 1.0,
        "fps": args.fps, "fps_base": 1.0, "file_format": "PNG",
        "view_transform": args.view_transform, "exposure": 0.0, "gamma": 1.0,
        "object_count": 1,
    }
    mismatch = sorted(k for k, value in expected.items() if actual.get(k) != value)
    return {"readback_matches": not mismatch, "mismatched_fields": mismatch,
            "settings": actual, "aspect_ratio": actual["width"] / actual["height"],
            "synthetic_scene_only": True, "render_performed": False,
            "project_saved": False, "manual_review_required": True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments_after_separator")
    args = arguments(sys.argv[sys.argv.index("--")+1:])
    # Imported only inside the existing Blender process.
    import bpy
    scene = create_scene(bpy, args)
    report = verify(snapshot(scene), args)
    print(PREFIX + json.dumps(report, sort_keys=True), flush=True)
    if not report["readback_matches"]:
        raise RuntimeError("settings_readback_mismatch")


if __name__ == "__main__":
    run()

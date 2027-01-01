"""Fresh Blender primitive handoff study with evaluated keyframes."""
import argparse
import json
import math
import sys

PREFIX = "HANDOFF_STUDY_REPORT="
PARCEL = .25
PROXY = .20
CONTACT_SEPARATION = PARCEL + PROXY
TOLERANCE = 1e-5


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=49)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--travel", type=float, default=3)
    args = parser.parse_args(argv)
    if not (25 <= args.frames <= 241 and args.frames % 2 == 1):
        parser.error("frames must be odd and within 25..241")
    if not 12 <= args.fps <= 60:
        parser.error("fps must be within 12..60")
    if not math.isfinite(args.travel) or not .5 <= args.travel <= 10:
        parser.error("travel must be finite and within .5..10")
    return args


def ease(t):
    return t*t*(3-2*t)


def positions(frame, frames, travel):
    midpoint = (frames+1)//2
    retreat = max(.5, travel/2)
    if frame <= midpoint:
        u = ease((frame-1)/(midpoint-1))
        parcel = -travel/2 + travel/2*u
        giver = parcel-CONTACT_SEPARATION
        receiver = CONTACT_SEPARATION + retreat*(1-u)
    else:
        u = ease((frame-midpoint)/(frames-midpoint))
        parcel = travel/2*u
        giver = -CONTACT_SEPARATION-retreat*u
        receiver = parcel+CONTACT_SEPARATION
    return giver, parcel, receiver


def cube(bpy, scene, name, half):
    mesh = bpy.data.meshes.new(name + "Mesh")
    vertices = [(-half,-half,-half),(half,-half,-half),(half,half,-half),(-half,half,-half),
                (-half,-half,half),(half,-half,half),(half,half,half),(-half,half,half)]
    faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def create_scene(bpy, args):
    if (not bpy.app.background or bpy.data.filepath or
            "--factory-startup" not in sys.argv or "--disable-autoexec" not in sys.argv):
        raise ValueError("requires_background_factory_startup_disable_autoexec_no_project")
    scene = bpy.data.scenes.new("SyntheticHandoffStudy")
    if bpy.context.window is not None:
        bpy.context.window.scene = scene
    scene.frame_start, scene.frame_end = 1, args.frames
    scene.render.fps = args.fps
    scene.render.fps_base = 1.0
    objects = [cube(bpy, scene, name, half) for name, half in (
        ("GiverProxy", PROXY), ("Parcel", PARCEL), ("ReceiverProxy", PROXY))]
    for frame in range(1, args.frames+1):
        for obj, x in zip(objects, positions(frame, args.frames, args.travel)):
            obj.location = (x,0,0)
            obj.keyframe_insert(data_path="location", frame=frame, group="HandoffPosition")
    # Blender 4.x action.fcurves exposes curves for this object's first slot.
    for obj in objects:
        for curve in obj.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    return scene, objects


def face_gaps(values):
    giver, parcel, receiver = values
    return (parcel-giver-CONTACT_SEPARATION,
            receiver-parcel-CONTACT_SEPARATION,
            receiver-giver-2*PROXY)


def evaluate(scene, objects, args):
    midpoint = (args.frames+1)//2
    max_error = 0.0
    min_gap = float("inf")
    max_carry_gap = 0.0
    start_receiver_gap = end_giver_gap = None
    midpoint_gaps = None
    max_other_axis = 0.0
    parcel_steps = []
    counts = []
    for obj in objects:
        counts.append(sum(len(curve.keyframe_points) for curve in obj.animation_data.action.fcurves))
    for frame in range(1, args.frames+1):
        scene.frame_set(frame)
        values = tuple(float(obj.location.x) for obj in objects)
        max_other_axis = max(max_other_axis, *(abs(float(getattr(obj.location, axis)))
                                                  for obj in objects for axis in ("y","z")))
        expected = positions(frame, args.frames, args.travel)
        max_error = max(max_error, *(abs(x-y) for x,y in zip(values, expected)))
        gaps = face_gaps(values)
        min_gap = min(min_gap, *gaps)
        if frame <= midpoint:
            max_carry_gap = max(max_carry_gap, abs(gaps[0]))
        if frame >= midpoint:
            max_carry_gap = max(max_carry_gap, abs(gaps[1]))
        if frame == 1:
            start_receiver_gap = gaps[1]
        if frame == midpoint:
            midpoint_gaps = gaps[:2]
        if frame == args.frames:
            end_giver_gap = gaps[0]
        parcel_steps.append(values[1])
    checks = {
        "evaluated_positions_match": max_error <= TOLERANCE,
        "only_x_motion": max_other_axis <= TOLERANCE,
        "all_sampled_face_gaps_nonnegative": min_gap >= -TOLERANCE,
        "carrying_face_contact": max_carry_gap <= TOLERANCE,
        "midpoint_double_contact": all(abs(x) <= TOLERANCE for x in midpoint_gaps),
        "initial_receiver_clearance": start_receiver_gap > TOLERANCE,
        "final_giver_clearance": end_giver_gap > TOLERANCE,
        "parcel_monotonic": all(b >= a-TOLERANCE for a,b in zip(parcel_steps,parcel_steps[1:])),
        "parcel_matches_travel": abs(parcel_steps[-1]-parcel_steps[0]-args.travel) <= TOLERANCE,
        "baked_position_keys": all(c == args.frames*3 for c in counts),
    }
    return {"checks_passed": all(checks.values()), "checks": checks,
            "frame_count": args.frames, "fps": args.fps, "midpoint_frame": midpoint,
            "keyframe_count_per_object": counts, "max_position_error": max_error,
            "minimum_sampled_face_gap": min_gap, "max_carry_gap": max_carry_gap,
            "midpoint_face_gaps": list(midpoint_gaps),
            "initial_receiver_gap": start_receiver_gap, "final_giver_gap": end_giver_gap,
            "synthetic_proxy_only": True, "render_performed": False,
            "project_saved": False, "manual_review_required": True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments_after_separator")
    args = arguments(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene, objects = create_scene(bpy, args)
    report = evaluate(scene, objects, args)
    print(PREFIX+json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("handoff_proxy_check_failed")


if __name__ == "__main__":
    run()

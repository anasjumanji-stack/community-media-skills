---
name: organic-surface-material-presets
description: Create original procedural Blender materials for natural matte bark, stone, soil, and clay, with repeatable noise, tonal variation, and fine bump detail. Use when authoring or polishing local 3D animation surfaces without downloaded textures.
---

# Organic surface material presets

Use the provided Blender Python module to create new procedural materials without third-party textures, external dependencies or network access. The presets are starting points for stylized physically based surfaces, not scanned or scientifically exact material models.

Before altering artwork, confirm the target object and intended look. Create a new material and preview it first; the module does not change any object merely by creating a material. It never overwrites an existing named material. The optional assignment helper accepts an explicitly selected mesh object only, refuses shared mesh data, and by default refuses objects with any existing material slots. Replacing one existing slot requires an explicit slot number and replacement opt-in. Preserve existing artwork and project copies.

## Use inside Blender Python

Import `scripts/organic_materials.py` in Blender's Python environment. The following options are keyword arguments:

- `preset`: `bark`, `stone`, `soil`, or `clay`.
- `seed`: integer 0–65535, selects deterministic noise phase.
- `detail_scale`: 0.1–10, multiplier on procedural spatial frequencies. A value of 1 is the preset default.
- `bump_strength`: 0–1 optional strength override. The default is preset-specific, and bump affects shading only, not geometry or silhouettes.
- `roughness`: 0.2–1 optional matte roughness override.
- `name`: optional new material name. Existing materials are not reused or overwritten.

Example from Blender's Python console (replace the path and object name with your approved local targets):

```python
import sys
sys.path.insert(0, "/path/to/organic-surface-material-presets/scripts")
from organic_materials import create_material, assign_to_object
material = create_material("bark", seed=17, detail_scale=1.2)
# After checking the explicit object really has no existing material:
assign_to_object(bpy.data.objects["ApprovedMesh"], material)
```

The shader uses Generated coordinates normalized to the object's bounding box, anisotropic coarse/fine noise, color-ramp tonal variations, layered bump, and a nonmetallic matte Principled BSDF. Apply scale or adjust detail scale and object mapping deliberately when previewing differently proportioned objects. Generated coordinates are useful for deterministic local studies, but patterns can stretch on elongated meshes. Bark uses a stronger vertical direction; stone, soil and clay use different grain scales and contrast. These are surface-shading cues only; geometry, leaf edges, chips, branches and physically shaped details still require modeling.

Test synthetic surfaces under appropriate lighting before applying to original art. See `tests/test_materials.py` for isolated stand-alone graph/assignment checks and an optional small synthetic render. Run it with Blender in background mode, e.g. `blender -b -t 2 --python-exit-code 1 -P tests/test_materials.py`. Set an explicit new, nonexistent PNG path in `ORGANIC_TEST_RENDER` to render a tiny synthetic PNG. This test does not save a Blender project or modify existing artwork. No rendering quality, photorealism, commercial rights or production suitability is inferred from a graph test or synthetic preview alone.

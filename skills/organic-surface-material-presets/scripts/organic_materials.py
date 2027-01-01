"""Original deterministic Blender node presets, no texture files or network."""
import math
import bpy

PRESETS = {
    # Palette values are scene-linear RGB; dark to light for diffuse color ramp.
    "bark": {
        "colors": [(0.046, .021, .010), (.107, .059, .027), (.24, .146, .077)],
        "stretch": (5.8, 5.8, .70), "coarse": 3.5, "fine": 38,
        "roughness": .87, "strength": .38, "distance": .095, "detail": 5.0,
    },
    "stone": {
        "colors": [(.095, .105, .108), (.235, .245, .244), (.43, .445, .43)],
        "stretch": (1.0, 1.0, 1.0), "coarse": 5.6, "fine": 42,
        "roughness": .79, "strength": .31, "distance": .065, "detail": 4.5,
    },
    "soil": {
        "colors": [(.030, .012, .006), (.090, .048, .023), (.20, .118, .054)],
        "stretch": (1.2, 1.2, 1.7), "coarse": 7.5, "fine": 60,
        "roughness": .94, "strength": .43, "distance": .075, "detail": 5.2,
    },
    "clay": {
        "colors": [(.16, .072, .041), (.37, .183, .105), (.59, .345, .221)],
        "stretch": (1.0, 1.0, 1.2), "coarse": 3.0, "fine": 55,
        "roughness": .76, "strength": .15, "distance": .028, "detail": 3.0,
    },
}

def _finite_number(value, low, high, label):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label}: expected finite number in {low}..{high}")
    return float(value)

def create_material(preset, *, seed=0, detail_scale=1.0, bump_strength=None,
                    roughness=None, name=None):
    """Build a new independent material. Does not assign to objects."""
    if type(preset) is not str or preset not in PRESETS:
        raise ValueError("Unknown organic material preset")
    if type(seed) is not int or not 0 <= seed <= 65535:
        raise ValueError("seed: expected integer 0..65535")
    values = PRESETS[preset]
    scale = _finite_number(detail_scale, .1, 10, "detail_scale")
    strength = values["strength"] if bump_strength is None else _finite_number(bump_strength, 0, 1, "bump_strength")
    rough = values["roughness"] if roughness is None else _finite_number(roughness, .2, 1, "roughness")
    name = name if name is not None else f"Organic_{preset.title()}_Seed{seed}"
    if type(name) is not str or not 1 <= len(name) <= 55 or not name.strip() or not all(c.isprintable() for c in name):
        raise ValueError("Invalid material name")
    if bpy.data.materials.get(name) is not None:
        raise ValueError("Material name already exists; use a new name")
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*values["colors"][1], 1)
    mat.roughness = rough
    nt = mat.node_tree
    nt.nodes.clear()
    def add(kind, label, x, y):
        node = nt.nodes.new(kind)
        node.name = label
        node.label = label
        node.location = (x, y)
        return node
    def link(a, output, b, input):
        nt.links.new(a.outputs[output], b.inputs[input])
    coord = add("ShaderNodeTexCoord", "Object-relative generated coordinates", -1050, 100)
    mapping = add("ShaderNodeVectorMath", "Directional grain stretch", -850, 100)
    mapping.operation = "MULTIPLY"
    mapping.inputs[1].default_value = values["stretch"]
    link(coord, "Generated", mapping, 0)
    coarse = add("ShaderNodeTexNoise", "Coarse organic variation", -640, 220)
    fine = add("ShaderNodeTexNoise", "Fine grain variation", -640, -230)
    for i, (node, frequency, detail) in enumerate([
        (coarse, values["coarse"], values["detail"]),
        (fine, values["fine"], max(2, values["detail"]-.6)),
    ]):
        node.noise_dimensions = "4D"
        node.inputs["W"].default_value = (seed / 257.0) + i * 17.51
        node.inputs["Scale"].default_value = frequency * scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = .62
        link(mapping, "Vector", node, "Vector")
    ramp = add("ShaderNodeValToRGB", "Natural diffuse color ramp", -320, 240)
    elements = ramp.color_ramp.elements
    elements[0].position = .21
    elements[0].color = (*values["colors"][0], 1)
    elements[1].position = .79
    elements[1].color = (*values["colors"][2], 1)
    mid = elements.new(.50)
    mid.color = (*values["colors"][1], 1)
    ramp.color_ramp.interpolation = "EASE"
    link(coarse, "Fac", ramp, "Fac")
    coarse_bump = add("ShaderNodeBump", "Broad relief shading", -310, -30)
    coarse_bump.inputs["Strength"].default_value = strength * .58
    coarse_bump.inputs["Distance"].default_value = values["distance"]
    link(coarse, "Fac", coarse_bump, "Height")
    fine_bump = add("ShaderNodeBump", "Fine grain shading", -75, -180)
    fine_bump.inputs["Strength"].default_value = strength * .62
    fine_bump.inputs["Distance"].default_value = values["distance"] * .28
    link(fine, "Fac", fine_bump, "Height")
    link(coarse_bump, "Normal", fine_bump, "Normal")
    shader = add("ShaderNodeBsdfPrincipled", "Matte dielectric surface", 160, 140)
    shader.inputs["Metallic"].default_value = 0
    shader.inputs["Roughness"].default_value = rough
    link(ramp, "Color", shader, "Base Color")
    link(fine_bump, "Normal", shader, "Normal")
    out = add("ShaderNodeOutputMaterial", "Surface output", 470, 140)
    link(shader, "BSDF", out, "Surface")
    return mat

def assign_to_object(obj, material, *, slot=None, replace=False):
    """Explicitly assign to an unshared local mesh. Never replace by default."""
    if not isinstance(obj, bpy.types.Object) or obj.type != "MESH":
        raise ValueError("Explicit mesh object required")
    if not isinstance(material, bpy.types.Material):
        raise ValueError("Explicit new material required")
    if obj.library is not None or obj.data.library is not None or obj.data.users != 1:
        raise ValueError("Linked or shared mesh data: make an authorized copy before assigning")
    if type(replace) is not bool:
        raise ValueError("replace must be boolean")
    mats = obj.data.materials
    if len(mats) == 0:
        if replace or slot is not None:
            raise ValueError("Empty material list: omit replacement and slot options")
        mats.append(material)
    else:
        if not replace or type(slot) is not int or not 0 <= slot < len(mats):
            raise ValueError("Existing material slots: explicit replace=True and valid slot required")
        if obj.material_slots[slot].link != "DATA":
            raise ValueError("Object-linked material slot: explicit separate workflow required")
        mats[slot] = material
    return material

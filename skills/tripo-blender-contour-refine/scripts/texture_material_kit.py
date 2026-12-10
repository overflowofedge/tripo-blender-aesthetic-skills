import bpy
import math
from mathutils import Vector


def _get_world_bounds(obj):
    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [p.x for p in bbox]
    ys = [p.y for p in bbox]
    zs = [p.z for p in bbox]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def audit_materials_and_textures(obj_name: str):
    """
    Inspect materials, UV layers, image texture dimensions, packing status,
    and color spaces on the target object.
    """
    obj = bpy.data.objects[obj_name]
    uv_layers = [uv.name for uv in obj.data.uv_layers] if obj.type == 'MESH' else []
    report = {
        "object": obj.name,
        "uv_layers": uv_layers,
        "material_count": len(obj.material_slots),
        "materials": [],
    }

    for slot in obj.material_slots:
        mat = slot.material
        if not mat:
            report["materials"].append({"name": None, "status": "empty_slot"})
            continue
        mat_info = {"name": mat.name, "use_nodes": mat.use_nodes, "textures": []}
        if mat.use_nodes and mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == 'TEX_IMAGE':
                    img = node.image
                    linked_inputs = [s.to_socket.name for o in node.outputs for s in o.links]
                    mat_info["textures"].append({
                        "node_label": node.label or node.name,
                        "image_name": img.name if img else None,
                        "size": tuple(img.size) if img else (0, 0),
                        "colorspace": img.colorspace_settings.name if img else None,
                        "packed": bool(img and img.packed_file),
                        "filepath": img.filepath if img else None,
                        "linked_to": linked_inputs,
                    })
        report["materials"].append(mat_info)
    return report


def fix_texture_colorspaces(obj_name: str):
    """
    Enforce sRGB on Base Color / Emissive textures and Non-Color on
    Metallic, Roughness, Normal, Bump, AO, and Mask textures.
    """
    obj = bpy.data.objects[obj_name]
    changes = []
    non_color_keywords = ("normal", "rough", "metal", "ao", "ambient", "bump", "height", "mask", "alpha", "spec")
    srgb_keywords = ("base", "albedo", "color", "diffuse", "emissive", "emission")

    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type != 'TEX_IMAGE' or not node.image:
                continue
            img = node.image
            linked_names = " ".join(s.to_socket.name.lower() for o in node.outputs for s in o.links)
            img_name_l = img.name.lower()

            target_cs = None
            if any(k in linked_names for k in ("base color", "emission", "color")) and "normal" not in linked_names:
                target_cs = "sRGB"
            elif any(k in linked_names for k in ("roughness", "metallic", "normal", "height", "alpha", "specular")):
                target_cs = "Non-Color"
            elif any(k in img_name_l for k in non_color_keywords):
                target_cs = "Non-Color"
            elif any(k in img_name_l for k in srgb_keywords):
                target_cs = "sRGB"

            if target_cs and img.colorspace_settings.name != target_cs:
                old_cs = img.colorspace_settings.name
                img.colorspace_settings.name = target_cs
                changes.append((img.name, old_cs, target_cs))
    return changes


def setup_region_closeup_cameras(obj_name: str, front_axis: str = "-Y"):
    """
    Create 85mm close-up cameras for holistic character inspection:
    Torso/Outfit, Lower/Boots, and Back/Hair details.
    """
    obj = bpy.data.objects[obj_name]
    min_x, max_x, min_y, max_y, min_z, max_z = _get_world_bounds(obj)
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    height = max_z - min_z
    dist_front = max(height * 0.55, 0.6)

    sign = -1.0 if front_axis == "-Y" else 1.0
    front_rot = (math.radians(90), 0, 0) if front_axis == "-Y" else (math.radians(90), 0, math.radians(180))
    back_rot = (math.radians(90), 0, math.radians(180)) if front_axis == "-Y" else (math.radians(90), 0, 0)

    specs = {
        "Cam_Torso_85mm": ((cx, cy + sign * dist_front, min_z + height * 0.62), front_rot),
        "Cam_Lower_85mm": ((cx, cy + sign * dist_front, min_z + height * 0.25), front_rot),
        "Cam_Back_85mm": ((cx, cy - sign * dist_front, min_z + height * 0.68), back_rot),
    }

    created = []
    for name, (loc, rot) in specs.items():
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
        cam_data = bpy.data.cameras.new(name)
        cam_data.type = 'PERSP'
        cam_data.lens = 85.0
        cam_obj = bpy.data.objects.new(name, cam_data)
        bpy.context.collection.objects.link(cam_obj)
        cam_obj.location = loc
        cam_obj.rotation_euler = rot
        created.append(cam_obj)
    return created


def setup_diagnostic_lights(obj_name: str, mode: str = "neutral", front_axis: str = "-Y"):
    """
    Create diagnostic studio lighting centered on the character:
    - 'neutral': balanced 3-point neutral lighting for Base Color and silhouette.
    - 'grazing': strong raking/rim lighting to reveal roughness, plastic skin, dead eyes, and seams.
    """
    obj = bpy.data.objects[obj_name]
    min_x, max_x, min_y, max_y, min_z, max_z = _get_world_bounds(obj)
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    cz = (min_z + max_z) / 2.0
    h = max(max_z - min_z, 0.5)
    sign = -1.0 if front_axis == "-Y" else 1.0

    for name in ("Diag_Key", "Diag_Fill", "Diag_Rim"):
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)

    if mode == "grazing":
        light_specs = [
            ("Diag_Key", (cx + h * 1.4, cy + sign * h * 0.25, cz + h * 0.45), 140.0 * h * h, h * 0.3),
            ("Diag_Fill", (cx - h * 1.5, cy + sign * h * 0.6, cz), 20.0 * h * h, h * 0.8),
            ("Diag_Rim", (cx - h * 0.8, cy - sign * h * 1.2, cz + h * 0.6), 160.0 * h * h, h * 0.4),
        ]
    else:
        light_specs = [
            ("Diag_Key", (cx + h * 0.9, cy + sign * h * 1.3, cz + h * 0.5), 90.0 * h * h, h * 0.8),
            ("Diag_Fill", (cx - h * 1.1, cy + sign * h * 1.1, cz + h * 0.2), 45.0 * h * h, h * 1.2),
            ("Diag_Rim", (cx, cy - sign * h * 1.3, cz + h * 0.6), 60.0 * h * h, h * 0.7),
        ]

    target = Vector((cx, cy, cz))
    created = []
    for name, loc, energy, size in light_specs:
        ldata = bpy.data.lights.new(name=name, type='AREA')
        ldata.energy = energy
        ldata.size = size
        ldata.color = (1.0, 1.0, 1.0)
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = target - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        created.append(lobj)
    return created


def apply_pbr_region_preset(mat_name: str, region: str):
    """
    Apply safe PBR shader baseline to a semantic material slot without touching Base Color.
    region: 'eyes' | 'skin' | 'hair' | 'cloth' | 'silk' | 'leather' | 'metal'
    """
    mat = bpy.data.materials[mat_name]
    if not mat.use_nodes or not mat.node_tree:
        return False
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bsdf:
        return False

    def set_inp(name, val):
        if name in bsdf.inputs and not bsdf.inputs[name].is_linked:
            bsdf.inputs[name].default_value = val

    if region == "eyes":
        set_inp("Metallic", 0.0)
        set_inp("Roughness", 0.03)
        set_inp("Coat Weight", 1.0)
        set_inp("Coat Roughness", 0.02)
    elif region == "skin":
        set_inp("Metallic", 0.0)
        set_inp("Roughness", 0.45)
        set_inp("Subsurface Weight", 0.12)
        set_inp("Subsurface Scale", 0.008)
    elif region == "hair":
        set_inp("Metallic", 0.0)
        set_inp("Roughness", 0.35)
        set_inp("Anisotropic", 0.45)
    elif region == "cloth":
        set_inp("Metallic", 0.0)
        set_inp("Roughness", 0.85)
        set_inp("Sheen Weight", 0.35)
    elif region == "silk":
        set_inp("Metallic", 0.0)
        set_inp("Roughness", 0.38)
        set_inp("Anisotropic", 0.35)
    elif region == "leather":
        set_inp("Metallic", 0.0)
        set_inp("Roughness", 0.42)
        set_inp("Coat Weight", 0.15)
    elif region == "metal":
        set_inp("Metallic", 1.0)
        set_inp("Roughness", 0.22)
    else:
        raise ValueError(f"Unknown region preset: {region}")
    return True

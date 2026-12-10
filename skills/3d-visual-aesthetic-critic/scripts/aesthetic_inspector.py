import os
import bpy
import bmesh
from mathutils import Vector


def inspect_mesh_health(obj_name: str):
    """
    Audit mesh topology health: vertex/face count, transforms, ground contact,
    disconnected floating islands, and zero-area UV faces.
    """
    obj = bpy.data.objects[obj_name]
    mesh = obj.data
    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    zs = [p.z for p in bbox]
    xs = [p.x for p in bbox]
    ys = [p.y for p in bbox]

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    # Count disconnected islands via BFS
    visited = set()
    island_sizes = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        visited.add(v.index)
        count = 0
        while stack:
            curr = stack.pop()
            count += 1
            for e in curr.link_edges:
                other = e.other_vert(curr)
                if other.index not in visited:
                    visited.add(other.index)
                    stack.append(other)
        island_sizes.append(count)
    island_sizes.sort(reverse=True)
    tiny_floating_islands = [s for s in island_sizes[1:] if s < 50]

    # Check zero-area UV faces
    zero_uv_faces = 0
    uv_layer = bm.loops.layers.uv.active
    if uv_layer:
        for f in bm.faces:
            uvs = [l[uv_layer].uv for l in f.loops]
            if len(uvs) >= 3:
                area = 0.0
                for i in range(1, len(uvs) - 1):
                    area += abs((uvs[i] - uvs[0]).cross(uvs[i + 1] - uvs[0])) * 0.5
                if area < 1e-10:
                    zero_uv_faces += 1
    bm.free()

    return {
        "object": obj.name,
        "vertices": len(mesh.vertices),
        "faces": len(mesh.polygons),
        "dimensions": (round(max(xs) - min(xs), 4), round(max(ys) - min(ys), 4), round(max(zs) - min(zs), 4)),
        "z_min": round(min(zs), 4),
        "unapplied_scale": tuple(round(s, 4) for s in obj.scale) != (1.0, 1.0, 1.0),
        "island_count": len(island_sizes),
        "tiny_floating_islands": len(tiny_floating_islands),
        "uv_layers": [uv.name for uv in mesh.uv_layers],
        "zero_uv_faces": zero_uv_faces,
    }


def inspect_material_syndrome(obj_name: str):
    """
    Detect Single-Material Plastic Syndrome and texture color-space misconfigurations.
    """
    obj = bpy.data.objects[obj_name]
    slot_count = len(obj.material_slots)
    issues = []
    if slot_count <= 1:
        issues.append("single_material_slot: skin, eyes, hair, cloth, and metal may share identical shader parameters")

    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image:
                img = node.image
                links = [s.to_socket.name.lower() for o in node.outputs for s in o.links]
                cs = img.colorspace_settings.name
                if any(k in links for k in ("roughness", "metallic", "normal", "height", "alpha")) and cs != "Non-Color":
                    issues.append(f"colorspace_error: {img.name} linked to {links} uses '{cs}' instead of 'Non-Color'")
                elif any(k in links for k in ("base color", "emission")) and cs != "sRGB":
                    issues.append(f"colorspace_error: {img.name} linked to {links} uses '{cs}' instead of 'sRGB'")

    return {
        "object": obj.name,
        "material_slots": slot_count,
        "issues": issues,
    }


def _get_or_create_clay_material():
    name = "_Critic_Clay_Override"
    mat = bpy.data.materials.get(name)
    if not mat:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.52, 0.50, 0.48, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.55
            bsdf.inputs["Metallic"].default_value = 0.0
    return mat


def render_diagnostic_suite(
    obj_name: str,
    output_dir: str,
    cameras: list = None,
    modes: tuple = ("clay", "neutral", "grazing"),
    samples: int = 16,
    resolution: int = 1024,
):
    """
    Single-pass batch renderer for fast EEVEE aesthetic inspection.
    Temporarily applies Clay override when mode == 'clay' and restores original materials cleanly.
    """
    os.makedirs(output_dir, exist_ok=True)
    scene = bpy.context.scene
    obj = bpy.data.objects[obj_name]

    # Pick available diagnostic cameras if not specified
    if cameras is None:
        default_cams = ["Cam_Front", "Cam_Left", "Cam_Back", "Cam_Face_85mm", "Cam_Torso_85mm"]
        cameras = [c for c in default_cams if c in bpy.data.objects]

    # Save render settings
    prev_engine = scene.render.engine
    prev_res_x = scene.render.resolution_x
    prev_res_y = scene.render.resolution_y
    prev_cam = scene.camera
    prev_filepath = scene.render.filepath
    prev_mats = [slot.material for slot in obj.material_slots]

    # Set fast EEVEE preview
    if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    else:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples

    rendered_files = []
    try:
        for mode in modes:
            if mode == "clay":
                clay_mat = _get_or_create_clay_material()
                for slot in obj.material_slots:
                    slot.material = clay_mat
            else:
                for idx, slot in enumerate(obj.material_slots):
                    slot.material = prev_mats[idx]

            for cam_name in cameras:
                cam_obj = bpy.data.objects.get(cam_name)
                if not cam_obj:
                    continue
                scene.camera = cam_obj
                out_path = os.path.join(output_dir, f"{mode}_{cam_name}.png")
                scene.render.filepath = out_path
                bpy.ops.render.render(write_still=True)
                rendered_files.append(out_path)
    finally:
        for idx, slot in enumerate(obj.material_slots):
            slot.material = prev_mats[idx]
        scene.render.engine = prev_engine
        scene.render.resolution_x = prev_res_x
        scene.render.resolution_y = prev_res_y
        scene.camera = prev_cam
        scene.render.filepath = prev_filepath

    return rendered_files

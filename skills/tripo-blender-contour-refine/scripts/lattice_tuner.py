import bpy
import math
from mathutils import Vector


def get_world_bounds(obj):
    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [p.x for p in bbox]
    ys = [p.y for p in bbox]
    zs = [p.z for p in bbox]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def create_face_protect_group(obj_name: str, group_name: str = "Face_Protect", z_min_ratio: float = 0.72, z_max_ratio: float = 1.0):
    """Create a vertex group protecting the head/face region from global smooth/decimate/remesh."""
    obj = bpy.data.objects[obj_name]
    _, _, _, _, min_z, max_z = get_world_bounds(obj)
    z_bot = min_z + (max_z - min_z) * z_min_ratio
    z_top = min_z + (max_z - min_z) * z_max_ratio

    vg = obj.vertex_groups.get(group_name) or obj.vertex_groups.new(name=group_name)
    indices = []
    for v in obj.data.vertices:
        wz = (obj.matrix_world @ v.co).z
        if z_bot <= wz <= z_top:
            indices.append(v.index)
    if indices:
        vg.add(indices, 1.0, 'REPLACE')
    return vg


def create_region_lattice(
    obj_name: str,
    lattice_name: str = "Head_Lattice",
    z_min_ratio: float = 0.72,
    z_max_ratio: float = 1.0,
    res_u: int = 5,
    res_v: int = 5,
    res_w: int = 5,
):
    """Create a non-destructive B-spline Lattice wrapping a height ratio of the target object."""
    obj = bpy.data.objects[obj_name]
    min_x, max_x, min_y, max_y, min_z, max_z = get_world_bounds(obj)

    z_bot = min_z + (max_z - min_z) * z_min_ratio
    z_top = min_z + (max_z - min_z) * z_max_ratio

    center = Vector(((min_x + max_x) / 2.0, (min_y + max_y) / 2.0, (z_bot + z_top) / 2.0))
    size = Vector((
        max((max_x - min_x) * 1.10, 0.05),
        max((max_y - min_y) * 1.10, 0.05),
        max((z_top - z_bot) * 1.05, 0.05),
    ))

    if lattice_name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[lattice_name], do_unlink=True)

    lat_data = bpy.data.lattices.new(lattice_name)
    lat_data.points_u = res_u
    lat_data.points_v = res_v
    lat_data.points_w = res_w
    lat_data.interpolation_type_u = 'KEY_BSPLINE'
    lat_data.interpolation_type_v = 'KEY_BSPLINE'
    lat_data.interpolation_type_w = 'KEY_BSPLINE'

    lat_obj = bpy.data.objects.new(lattice_name, lat_data)
    bpy.context.collection.objects.link(lat_obj)
    lat_obj.location = center
    lat_obj.scale = size

    mod = obj.modifiers.get(lattice_name) or obj.modifiers.new(name=lattice_name, type='LATTICE')
    mod.object = lat_obj
    return lat_obj


def symmetric_nudge_lattice(
    lattice_name: str,
    u_indices: list,
    v_indices: list,
    w_indices: list,
    delta_x: float = 0.0,
    delta_y: float = 0.0,
    delta_z: float = 0.0,
):
    """Symmetrically nudge lattice control points across X (u-axis). Recommended step: 0.01 ~ 0.04."""
    lat_obj = bpy.data.objects[lattice_name]
    lat = lat_obj.data
    ru, rv, rw = lat.points_u, lat.points_v, lat.points_w

    def idx(u, v, w):
        return w * (ru * rv) + v * ru + u

    visited = set()
    for w in w_indices:
        for v in v_indices:
            for u in u_indices:
                if (u, v, w) not in visited:
                    p = lat.points[idx(u, v, w)]
                    p.co_deform.x += delta_x
                    p.co_deform.y += delta_y
                    p.co_deform.z += delta_z
                    visited.add((u, v, w))

                mirror_u = (ru - 1) - u
                if (mirror_u, v, w) not in visited:
                    mp = lat.points[idx(mirror_u, v, w)]
                    mp.co_deform.x -= delta_x
                    mp.co_deform.y += delta_y
                    mp.co_deform.z += delta_z
                    visited.add((mirror_u, v, w))


def nudge_lattice_points(
    lattice_name: str,
    u_indices: list,
    v_indices: list,
    w_indices: list,
    delta_x: float = 0.0,
    delta_y: float = 0.0,
    delta_z: float = 0.0,
):
    """Asymmetric nudge for hair bangs, side accessories, or one-sided contour fixes."""
    lat_obj = bpy.data.objects[lattice_name]
    lat = lat_obj.data
    ru, rv, rw = lat.points_u, lat.points_v, lat.points_w

    def idx(u, v, w):
        return w * (ru * rv) + v * ru + u

    for w in w_indices:
        for v in v_indices:
            for u in u_indices:
                p = lat.points[idx(u, v, w)]
                p.co_deform.x += delta_x
                p.co_deform.y += delta_y
                p.co_deform.z += delta_z


def setup_ortho_verify_cameras(obj_name: str, front_axis: str = "-Y", face_z_ratio: float = 0.86):
    """
    Create 4 orthographic cameras (Front/Back/Left/Right) with uniform ortho_scale
    plus an 85mm facial close-up camera. Default assumes glTF import facing -Y.
    """
    obj = bpy.data.objects[obj_name]
    min_x, max_x, min_y, max_y, min_z, max_z = get_world_bounds(obj)
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    cz = (min_z + max_z) / 2.0
    height = max_z - min_z
    width = max(max_x - min_x, max_y - min_y)
    ortho_scale = max(height, width) * 1.12
    dist = max(height, width) * 2.5

    if front_axis == "-Y":
        cam_specs = {
            "Cam_Front": ((cx, cy - dist, cz), (math.radians(90), 0, 0)),
            "Cam_Back": ((cx, cy + dist, cz), (math.radians(90), 0, math.radians(180))),
            "Cam_Left": ((cx + dist, cy, cz), (math.radians(90), 0, math.radians(90))),
            "Cam_Right": ((cx - dist, cy, cz), (math.radians(90), 0, math.radians(-90))),
        }
        face_loc = (cx, cy - max(height * 0.45, 0.5), min_z + height * face_z_ratio)
        face_rot = (math.radians(90), 0, 0)
    else:
        cam_specs = {
            "Cam_Front": ((cx, cy + dist, cz), (math.radians(90), 0, math.radians(180))),
            "Cam_Back": ((cx, cy - dist, cz), (math.radians(90), 0, 0)),
            "Cam_Left": ((cx - dist, cy, cz), (math.radians(90), 0, math.radians(-90))),
            "Cam_Right": ((cx + dist, cy, cz), (math.radians(90), 0, math.radians(90))),
        }
        face_loc = (cx, cy + max(height * 0.45, 0.5), min_z + height * face_z_ratio)
        face_rot = (math.radians(90), 0, math.radians(180))

    created = []
    for name, (loc, rot) in cam_specs.items():
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
        cam_data = bpy.data.cameras.new(name)
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = ortho_scale
        cam_obj = bpy.data.objects.new(name, cam_data)
        bpy.context.collection.objects.link(cam_obj)
        cam_obj.location = loc
        cam_obj.rotation_euler = rot
        created.append(cam_obj)

    face_name = "Cam_Face_85mm"
    if face_name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[face_name], do_unlink=True)
    face_data = bpy.data.cameras.new(face_name)
    face_data.type = 'PERSP'
    face_data.lens = 85.0
    face_obj = bpy.data.objects.new(face_name, face_data)
    bpy.context.collection.objects.link(face_obj)
    face_obj.location = face_loc
    face_obj.rotation_euler = face_rot
    created.append(face_obj)
    return created

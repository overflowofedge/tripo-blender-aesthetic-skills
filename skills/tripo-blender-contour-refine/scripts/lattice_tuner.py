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


# Internal metadata distinguishes a lattice created by this helper from a name
# collision. In particular, never delete an object just because its name matches.
_REGION_CONFIG = "tripo_region_config"
_REGION_GROUP = "tripo_region_group"


def _finite_float(value, label):
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be a finite number")
    return result


def _region_buckets(obj, lower, upper, falloff):
    """Use undeformed mesh vertices in world Z to keep region membership stable."""
    if not obj.data.vertices:
        raise ValueError("The target mesh has no vertices")
    bpy.context.view_layer.update()
    matrix = obj.matrix_world
    min_x = min_y = min_z = math.inf
    max_x = max_y = max_z = -math.inf
    heights = []
    for vertex in obj.data.vertices:
        x, y, z = matrix @ vertex.co
        if not all(math.isfinite(value) for value in (x, y, z)):
            raise ValueError("The target mesh has non-finite coordinates")
        min_x, max_x = min(min_x, x), max(max_x, x)
        min_y, max_y = min(min_y, y), max(max_y, y)
        min_z, max_z = min(min_z, z), max(max_z, z)
        heights.append(z)
    height = max_z - min_z
    if height <= 0.0:
        raise ValueError("The target mesh must have a positive world-Z height")

    z_bot = min_z + height * lower
    z_top = min_z + height * upper
    # Fade only inside internal boundaries; exterior endpoints retain full
    # weight. A full-height lattice is therefore unrestricted by the ramp.
    width = min(height * falloff, (z_top - z_bot) * 0.5)
    buckets = {}
    for index, z in enumerate(heights):
        ratio = (z - min_z) / height
        if ratio < lower or ratio > upper:
            continue
        weight = 1.0
        if width > 0.0:
            if lower > 0.0:
                weight = min(weight, (z - z_bot) / width)
            if upper < 1.0:
                weight = min(weight, (z_top - z) / width)
        # Smoothstep avoids a hard seam. Quantise to 1001 levels so high-poly
        # characters use batched vertex-group writes instead of one per vertex.
        weight = max(0.0, min(1.0, weight))
        level = round(1000 * weight * weight * (3.0 - 2.0 * weight))
        if level:
            buckets.setdefault(level, []).append(index)
    if not buckets:
        raise ValueError("No target vertices have nonzero weight in the requested Z region")

    center = Vector(((min_x + max_x) / 2.0, (min_y + max_y) / 2.0, (z_bot + z_top) / 2.0))
    size = Vector((max((max_x - min_x) * 1.10, 0.05),
                   max((max_y - min_y) * 1.10, 0.05),
                   max((z_top - z_bot) * 1.05, 0.05)))
    return center, size, buckets


def _add_region_group(obj, lattice_name, buckets):
    # Blender allocates a unique suffix if the suggested name already belongs
    # to a user's group; do not clear or overwrite that group or Face_Protect.
    group = obj.vertex_groups.new(name=f"{lattice_name}_Region")
    try:
        for level, indices in buckets.items():
            group.add(indices, level / 1000.0, 'REPLACE')
    except Exception:
        obj.vertex_groups.remove(group)
        raise
    return group


def _resolutions(lattice):
    return lattice.points_u, lattice.points_v, lattice.points_w


def create_region_lattice(
    obj_name: str,
    lattice_name: str = "Head_Lattice",
    z_min_ratio: float = 0.72,
    z_max_ratio: float = 1.0,
    res_u: int = 5,
    res_v: int = 5,
    res_w: int = 5,
    falloff_ratio: float = 0.05,
):
    """Create a live B-spline Lattice restricted to the requested world-Z region.

    The separate modifier group is zero outside the region. The inside-only
    smooth falloff is 5% of mesh height by default, capped at half the region.
    Repeating an identical request preserves the existing lattice and nudges;
    use a new name to create a different region/resolution.
    """
    lower = _finite_float(z_min_ratio, "z_min_ratio")
    upper = _finite_float(z_max_ratio, "z_max_ratio")
    falloff = _finite_float(falloff_ratio, "falloff_ratio")
    if not 0.0 <= lower < upper <= 1.0:
        raise ValueError("Require 0 <= z_min_ratio < z_max_ratio <= 1")
    if not 0.0 <= falloff <= 1.0:
        raise ValueError("falloff_ratio must be between 0 and 1")
    resolution = (res_u, res_v, res_w)
    if any(type(value) is not int or not 1 <= value <= 64 for value in resolution):
        raise ValueError("Lattice resolutions must be integers between 1 and 64")
    if not isinstance(lattice_name, str) or not lattice_name.strip():
        raise ValueError("lattice_name must be a non-empty string")
    obj = bpy.data.objects.get(obj_name)
    if obj is None or obj.type != 'MESH' or obj.mode != 'OBJECT':
        raise ValueError("Target must be a mesh in Object Mode")
    if obj.data.users > 1:
        raise ValueError("Make the candidate mesh single-user before creating a lattice")

    config = (lower, upper, falloff)
    lat_obj = bpy.data.objects.get(lattice_name)
    mod = obj.modifiers.get(lattice_name)
    if lat_obj is not None or mod is not None:
        if (lat_obj is None or lat_obj.type != 'LATTICE' or lat_obj.mode != 'OBJECT'
                or mod is None or mod.type != 'LATTICE' or mod.object != lat_obj):
            raise ValueError("Lattice name is already in use; choose a unique lattice_name")
        if _resolutions(lat_obj.data) != resolution:
            raise ValueError("Existing lattice resolution differs; choose a new lattice_name")
        old_config = lat_obj.get(_REGION_CONFIG)
        if old_config is not None:
            if (tuple(old_config) != config or not mod.vertex_group
                    or mod.vertex_group != lat_obj.get(_REGION_GROUP)
                    or mod.invert_vertex_group or obj.vertex_groups.get(mod.vertex_group) is None):
                raise ValueError("Existing lattice configuration/group differs; keep it or choose a new lattice_name")
            return lat_obj
        # Safely adopt a legacy unweighted lattice only if its existing
        # transform matches this exact request. Never replace its points or a
        # manually assigned group, even on a same-named modifier.
        if mod.vertex_group or mod.invert_vertex_group or lat_obj.parent is not None:
            raise ValueError("Existing lattice is not an unweighted legacy lattice; choose a new name")
        center, size, buckets = _region_buckets(obj, lower, upper, falloff)
        from mathutils import Matrix
        expected = Matrix.Translation(center) @ Matrix.Diagonal((*size, 1.0))
        bpy.context.view_layer.update()
        if any(abs(a - b) > 1e-5 for row_a, row_b in zip(lat_obj.matrix_world, expected)
               for a, b in zip(row_a, row_b)):
            raise ValueError("Legacy lattice does not match the requested bounds; choose a new lattice_name")
        group = _add_region_group(obj, lattice_name, buckets)
        try:
            mod.vertex_group = group.name
            lat_obj[_REGION_CONFIG] = list(config)
            lat_obj[_REGION_GROUP] = group.name
        except Exception:
            mod.vertex_group = ""
            if _REGION_CONFIG in lat_obj:
                del lat_obj[_REGION_CONFIG]
            if _REGION_GROUP in lat_obj:
                del lat_obj[_REGION_GROUP]
            obj.vertex_groups.remove(group)
            raise
        return lat_obj

    center, size, buckets = _region_buckets(obj, lower, upper, falloff)
    # Create and wire only new resources; if Blender rejects a resolution or
    # assignment, roll back those resources without touching user data.
    lat_data = lat_obj = mod = group = None
    try:
        lat_data = bpy.data.lattices.new(lattice_name)
        lat_data.points_u, lat_data.points_v, lat_data.points_w = resolution
        if _resolutions(lat_data) != resolution:
            raise ValueError("Blender cannot represent the requested lattice resolution")
        lat_data.interpolation_type_u = 'KEY_BSPLINE'
        lat_data.interpolation_type_v = 'KEY_BSPLINE'
        lat_data.interpolation_type_w = 'KEY_BSPLINE'
        lat_obj = bpy.data.objects.new(lattice_name, lat_data)
        if lat_obj.name != lattice_name:
            raise ValueError("Blender changed the lattice name; choose a shorter unique name")
        bpy.context.collection.objects.link(lat_obj)
        lat_obj.location = center
        lat_obj.scale = size
        group = _add_region_group(obj, lattice_name, buckets)
        mod = obj.modifiers.new(name=lattice_name, type='LATTICE')
        mod.object = lat_obj
        mod.vertex_group = group.name
        lat_obj[_REGION_CONFIG] = list(config)
        lat_obj[_REGION_GROUP] = group.name
        return lat_obj
    except Exception:
        if mod is not None:
            obj.modifiers.remove(mod)
        if group is not None:
            obj.vertex_groups.remove(group)
        if lat_obj is not None:
            bpy.data.objects.remove(lat_obj, do_unlink=True)
        if lat_data is not None:
            bpy.data.lattices.remove(lat_data)
        raise


def _checked_indices(values, limit, label):
    try:
        indices = list(values)
    except TypeError as exc:
        raise ValueError(f"{label} must contain integer indices") from exc
    if any(type(value) is not int or not 0 <= value < limit for value in indices):
        raise ValueError(f"{label} must contain integers in [0, {limit - 1}]")
    return set(indices)


def _nudge_inputs(lattice_name, u_indices, v_indices, w_indices, delta_x, delta_y, delta_z):
    lat_obj = bpy.data.objects.get(lattice_name)
    if lat_obj is None or lat_obj.type != 'LATTICE' or lat_obj.mode != 'OBJECT':
        raise ValueError("Target must be a lattice in Object Mode")
    lat = lat_obj.data
    ru, rv, rw = _resolutions(lat)
    u = _checked_indices(u_indices, ru, "u_indices")
    v = _checked_indices(v_indices, rv, "v_indices")
    w = _checked_indices(w_indices, rw, "w_indices")
    dx, dy, dz = (_finite_float(delta_x, "delta_x"), _finite_float(delta_y, "delta_y"),
                  _finite_float(delta_z, "delta_z"))
    return lat, u, v, w, dx, dy, dz


def symmetric_nudge_lattice(
    lattice_name: str,
    u_indices: list,
    v_indices: list,
    w_indices: list,
    delta_x: float = 0.0,
    delta_y: float = 0.0,
    delta_z: float = 0.0,
):
    """Apply mirrored increments; self-mirroring center points never move in X.

    A selected side receives +delta_x, its opposite receives -delta_x. If
    both sides are selected, lower U is the driver, independent of input order.
    Existing offsets from deliberate asymmetric edits are not reset.
    """
    lat, us, vs, ws, dx, dy, dz = _nudge_inputs(
        lattice_name, u_indices, v_indices, w_indices, delta_x, delta_y, delta_z)
    ru, rv, _ = _resolutions(lat)
    for w in ws:
        for v in vs:
            for u in sorted(us):
                mirror_u = ru - 1 - u
                if mirror_u < u and mirror_u in us:
                    continue  # pair was already handled by its lower-U driver
                p = lat.points[w * ru * rv + v * ru + u]
                if mirror_u == u:
                    p.co_deform += Vector((0.0, dy, dz))
                else:
                    p.co_deform += Vector((dx, dy, dz))
                    mirror = lat.points[w * ru * rv + v * ru + mirror_u]
                    mirror.co_deform += Vector((-dx, dy, dz))


def nudge_lattice_points(
    lattice_name: str,
    u_indices: list,
    v_indices: list,
    w_indices: list,
    delta_x: float = 0.0,
    delta_y: float = 0.0,
    delta_z: float = 0.0,
):
    """Asymmetric nudge; validate all indices before moving any points."""
    lat, us, vs, ws, dx, dy, dz = _nudge_inputs(
        lattice_name, u_indices, v_indices, w_indices, delta_x, delta_y, delta_z)
    ru, rv, _ = _resolutions(lat)
    for w in ws:
        for v in vs:
            for u in us:
                lat.points[w * ru * rv + v * ru + u].co_deform += Vector((dx, dy, dz))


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

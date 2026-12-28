"""Headless Blender regression tests on synthetic meshes; no GPU or models needed.

Run from the repository root with:
    blender -b --factory-startup --python-exit-code 1 --python tests/test_lattice_tuner.py
"""
import importlib.util
import math
from pathlib import Path
import sys
import unittest

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "tripo-blender-contour-refine" / "scripts" / "lattice_tuner.py"
spec = importlib.util.spec_from_file_location("lattice_tuner", SCRIPT)
tuner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tuner)
EPS = 2e-6


def make_character():
    """Square rings have head, neck, torso and feet plus a real UV layer."""
    heights = (0.0, 1.0, 4.0, 6.0, 7.0, 7.2, 7.3, 7.5, 8.0, 9.0, 10.0)
    verts = [(x, y, z) for z in heights for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [(0, 3, 2, 1), tuple(range(len(verts) - 4, len(verts)))]
    for i in range(len(heights) - 1):
        for j in range(4):
            k = (j + 1) % 4
            faces.append((4*i + j, 4*i + k, 4*(i+1) + k, 4*(i+1) + j))
    mesh = bpy.data.meshes.new("FixtureMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name="FixtureUV")
    for i, entry in enumerate(uv.data):
        entry.uv = (i % 7 / 7, i % 11 / 11)
    obj = bpy.data.objects.new("Fixture", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def mesh_snapshot(obj):
    return ([tuple(v.co) for v in obj.data.vertices],
            [tuple(p.vertices) for p in obj.data.polygons],
            [tuple(loop.uv) for loop in obj.data.uv_layers.active.data])


def evaluated_world(obj):
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ v.co for v in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def point(lat, u, v, w):
    data = lat.data
    return data.points[w * data.points_u * data.points_v + v * data.points_u + u]


def point_snapshot(lat):
    return [tuple(p.co_deform) for p in lat.data.points]


def group_weight(obj, group, index):
    return next((g.weight for g in obj.data.vertices[index].groups if g.group == group.index), 0.0)


class TestLattice(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.obj = make_character()

    def test_head_region_no_spill_preserves_mesh_uv_and_existing_groups(self):
        obj = self.obj
        old = mesh_snapshot(obj)
        before = evaluated_world(obj)
        face = obj.vertex_groups.new(name="Face_Protect")
        face.add([0, 1], 0.4, 'REPLACE')
        collision = obj.vertex_groups.new(name="Head_Lattice_Region")
        collision.add([2], 0.7, 'REPLACE')
        lat = tuner.create_region_lattice(obj.name)
        mod = obj.modifiers[lat.name]
        group = obj.vertex_groups[mod.vertex_group]
        self.assertIsNot(group, collision)
        self.assertNotEqual(group.name, collision.name)
        self.assertAlmostEqual(group_weight(obj, face, 0), 0.4, places=6)
        self.assertAlmostEqual(group_weight(obj, collision, 2), 0.7, places=6)
        self.assertEqual(group_weight(obj, group, 0), 0.0)
        # z=7.3 is inside the region's smooth transition, z=8 is at full weight.
        self.assertGreater(group_weight(obj, group, 6*4), 0.0)
        self.assertLess(group_weight(obj, group, 6*4), 1.0)
        self.assertEqual(group_weight(obj, group, 8*4), 1.0)
        tuner.nudge_lattice_points(lat.name, range(5), range(5), [0], delta_y=0.04)
        tuner.nudge_lattice_points(lat.name, range(5), range(5), [4], delta_y=0.03)
        after = evaluated_world(obj)
        outside = [(a-b).length for a, b in zip(after, before) if b.z < 7.2]
        inside = [(a-b).length for a, b in zip(after, before) if b.z > 7.2]
        self.assertLess(max(outside), EPS)
        self.assertGreater(max(inside), 1e-3)
        self.assertEqual(old, mesh_snapshot(obj))

    def test_partial_body_and_head_stack_keep_unselected_vertices_unchanged(self):
        obj = self.obj
        body = tuner.create_region_lattice(obj.name, "Body_Lattice", 0.0, 0.75)
        tuner.nudge_lattice_points(body.name, range(5), range(5), range(5), delta_y=0.03)
        before_head = evaluated_world(obj)
        body_group = obj.vertex_groups[obj.modifiers[body.name].vertex_group]
        self.assertEqual(group_weight(obj, body_group, 0), 1.0)
        self.assertEqual(group_weight(obj, body_group, len(obj.data.vertices)-1), 0.0)
        head = tuner.create_region_lattice(obj.name)
        tuner.nudge_lattice_points(head.name, range(5), range(5), range(5), delta_y=0.04)
        after_head = evaluated_world(obj)
        self.assertLess(max((a-b).length for a, b, v in zip(after_head, before_head, obj.data.vertices)
                            if v.co.z < 7.2), EPS)
        self.assertGreater(max((a-b).length for a, b in zip(after_head, before_head)), 1e-3)

    def test_full_height_and_world_axes(self):
        obj = self.obj
        full = tuner.create_region_lattice(obj.name, "Full", 0.0, 1.0)
        group = obj.vertex_groups[obj.modifiers[full.name].vertex_group]
        self.assertTrue(all(group_weight(obj, group, v.index) == 1 for v in obj.data.vertices))
        obj.rotation_euler.x = math.pi / 2
        obj.location.z = 3.0
        bpy.context.view_layer.update()
        before = evaluated_world(obj)
        region = tuner.create_region_lattice(obj.name, "WorldTop", 0.5, 1.0)
        group = obj.vertex_groups[obj.modifiers[region.name].vertex_group]
        z_mid = (min(v.z for v in before) + max(v.z for v in before)) / 2
        for v, world in zip(obj.data.vertices, before):
            if world.z < z_mid - EPS:
                self.assertEqual(group_weight(obj, group, v.index), 0.0)
            elif world.z > z_mid + EPS:
                self.assertEqual(group_weight(obj, group, v.index), 1.0)
        tuner.nudge_lattice_points(region.name, range(5), range(5), range(5), delta_x=0.04)
        after = evaluated_world(obj)
        self.assertLess(max((a-b).length for a,b in zip(after,before) if b.z < z_mid-EPS), EPS)
        self.assertGreater(max((a-b).length for a,b in zip(after,before) if b.z > z_mid+EPS), 1e-3)

    def test_symmetric_center_and_pairs_order_independent(self):
        lat = tuner.create_region_lattice(self.obj.name)
        left, center, right = (point(lat, u, 2, 2) for u in (0, 2, 4))
        initial = [p.co_deform.copy() for p in (left, center, right)]
        tuner.symmetric_nudge_lattice(lat.name, [4, 2, 0, 2, 4], [2, 2], [2], .04, .02, -.01)
        for p, old, delta in zip((left, center, right), initial,
                                 (Vector((.04,.02,-.01)), Vector((0,.02,-.01)), Vector((-.04,.02,-.01)))):
            self.assertLess((p.co_deform-old-delta).length, EPS)
        # A single upper-U driver still receives the positive signed increment.
        before = right.co_deform.copy()
        tuner.symmetric_nudge_lattice(lat.name, [4], [2], [2], .01)
        self.assertAlmostEqual(right.co_deform.x-before.x, .01, places=6)
        # Deliberate asymmetric center displacement remains supported.
        before = center.co_deform.copy()
        tuner.nudge_lattice_points(lat.name, [2], [2], [2], .01)
        self.assertAlmostEqual(center.co_deform.x-before.x, .01, places=6)

    def test_even_resolution_mirror_and_invalid_indices(self):
        lat = tuner.create_region_lattice(self.obj.name, res_u=4)
        left, right = point(lat, 1, 0, 0), point(lat, 2, 0, 0)
        before_left, before_right = left.co_deform.copy(), right.co_deform.copy()
        tuner.symmetric_nudge_lattice(lat.name, [2, 1], [0], [0], delta_x=.03)
        self.assertAlmostEqual(left.co_deform.x-before_left.x, .03, places=6)
        self.assertAlmostEqual(right.co_deform.x-before_right.x, -.03, places=6)
        before = point_snapshot(lat)
        for method in (tuner.symmetric_nudge_lattice, tuner.nudge_lattice_points):
            for us, vs, ws, dx in (([0, -1], [0], [0], .01), ([0], [5], [0], .01),
                                    ([0], [0], [0,5], .01), ([0], [0], [0], float('nan'))):
                with self.assertRaises(ValueError):
                    method(lat.name, us, vs, ws, dx)
                self.assertEqual(before, point_snapshot(lat))

    def test_repeat_keeps_nudges_and_refuses_conflicts(self):
        obj = self.obj
        lat = tuner.create_region_lattice(obj.name)
        tuner.nudge_lattice_points(lat.name, [1], [1], [1], .04)
        points = point_snapshot(lat)
        groups = len(obj.vertex_groups)
        again = tuner.create_region_lattice(obj.name)
        self.assertEqual(again, lat)
        self.assertEqual(point_snapshot(again), points)
        self.assertEqual(groups, len(obj.vertex_groups))
        self.assertEqual(1, len(obj.modifiers))
        with self.assertRaises(ValueError):
            tuner.create_region_lattice(obj.name, z_min_ratio=.6)
        with self.assertRaises(ValueError):
            tuner.create_region_lattice(obj.name, res_u=3)
        with self.assertRaises(ValueError):
            tuner.create_region_lattice(obj.name, falloff_ratio=.1)
        collision = bpy.data.objects.new("Unrelated", None)
        bpy.context.collection.objects.link(collision)
        with self.assertRaises(ValueError):
            tuner.create_region_lattice(obj.name, "Unrelated")
        self.assertEqual(bpy.data.objects["Unrelated"], collision)
        self.assertEqual(points, point_snapshot(lat))

    def test_legacy_unweighted_lattice_is_upgraded_without_reset(self):
        obj = self.obj
        name = "Head_Lattice"
        data = bpy.data.lattices.new(name)
        data.points_u = data.points_v = data.points_w = 5
        data.interpolation_type_u = data.interpolation_type_v = data.interpolation_type_w = 'KEY_BSPLINE'
        lat = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(lat)
        lat.location = (0, 0, 8.6)
        lat.scale = (2.2, 2.2, 2.8*1.05)
        mod = obj.modifiers.new(name, 'LATTICE')
        mod.object = lat
        tuner.nudge_lattice_points(lat.name, range(5), range(5), [0], delta_y=.04)
        points = point_snapshot(lat)
        before = [obj.matrix_world @ v.co for v in obj.data.vertices]
        self.assertGreater(max((a-b).length for a,b in zip(evaluated_world(obj), before) if b.z<7.2), 1e-3)
        self.assertEqual(tuner.create_region_lattice(obj.name), lat)
        self.assertEqual(points, point_snapshot(lat))
        self.assertTrue(mod.vertex_group)
        self.assertLess(max((a-b).length for a,b in zip(evaluated_world(obj), before) if b.z<7.2), EPS)

    def test_invalid_region_and_shared_source_fail_before_mutation(self):
        obj = self.obj
        for options in ({"z_min_ratio": .9, "z_max_ratio": .2}, {"z_min_ratio": float('inf')},
                        {"res_u": 0}, {"res_v": 65}, {"res_w": 3.2}, {"falloff_ratio": -1},
                        {"z_min_ratio": .2, "z_max_ratio": .3}):
            with self.assertRaises(ValueError):
                tuner.create_region_lattice(obj.name, **options)
            self.assertEqual(0, len(obj.vertex_groups))
            self.assertEqual(0, len(obj.modifiers))
            self.assertIsNone(bpy.data.objects.get("Head_Lattice"))
        linked = obj.copy()
        bpy.context.collection.objects.link(linked)
        self.assertEqual(obj.data, linked.data)
        with self.assertRaisesRegex(ValueError, "single-user"):
            tuner.create_region_lattice(linked.name)
        self.assertEqual(0, len(obj.vertex_groups))
        self.assertEqual(0, len(linked.vertex_groups))
        self.assertEqual(0, len(linked.modifiers))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestLattice)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        # Blender's --python-exit-code turns an uncaught exception into nonzero.
        raise RuntimeError("Lattice regression tests failed")

import unittest
from field.survey import *
from field.cloud import las


class Survey(unittest.TestCase):
    def test_las_to_site_to_export(self):
        y, x = np.mgrid[:9, :10]
        xyz = np.column_stack([a.ravel() for a in (x+500000, 4700000-y, 200+.1*y)])
        dsm, g = from_las(las(xyz, [2]*90), 1, 32616)
        raw = site(g, 'Synthetic')
        self.assertEqual(json.loads(run(raw))['grid']['epsg'], 32616)
        self.assertEqual(run(raw, 'tif'), geotiff(dsm))
        _, gap = from_las(las(xyz, [2]*89+[1]), 1, 32616)
        with self.assertRaises(ValueError):
            site(gap, 'Gap')

    def test_holdout_camera(self):
        g = Grid(np.zeros((5, 5)), 1, -2, 2)
        rng = np.random.default_rng(13)
        xyz = rng.uniform(-2, 2, (16, 3))
        P = np.array([[100, 0, -50, 500], [0, -100, -50, 500], [0, 0, -1, 10.]])
        rows = np.column_stack((xyz, project(P, xyz)[0]))
        rgb = np.zeros((101, 101, 3), dtype='u1')
        rgba, stats = photograph(g, rgb, rows[:11], rows[11:], .01)
        self.assertEqual(stats['covered_fraction'], 1)
        rows[-1, 3] += 5
        with self.assertRaises(ValueError):
            photograph(g, rgb, rows[:11], rows[11:], .01)

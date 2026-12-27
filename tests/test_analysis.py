import unittest
from field.grid import Grid
from field.analysis import *


class Analysis(unittest.TestCase):
    def test_F17_gradient(self):
        s, a = slope(Grid([[0, 2], [0, 2]], 2))
        np.testing.assert_allclose(s, 45)
        np.testing.assert_allclose(a, 270)
        self.assertTrue(np.isnan(slope(Grid(np.ones((2, 2))))[1]).all())

    def test_F16_lines(self):
        g = Grid([[0, 2], [0, 2]], 4, 6, 6)
        path = dict(contours(g))[1.]
        np.testing.assert_allclose(sorted(path), [[8, 2], [8, 6]])
        self.assertEqual(len(contours(Grid([[0, 3], [3, 0]]), 2)), 2)

    def test_F18_drainage(self):
        g = Grid([[3, 2, 3], [2, 1, 2], [1, 0, 1]], 2)
        area, basin, sinks = drainage(g)
        self.assertEqual(area[sinks].sum(), 36)
        self.assertEqual(area[2, 1], 36)
        self.assertEqual(np.unique(basin).tolist(), [7])

    def test_F19_shadow(self):
        g = Grid(np.zeros((5, 5)))
        np.testing.assert_allclose(sunlight(g, 90, 30), .5)
        ridge = g.z.copy()
        ridge[:, 4] = 3
        self.assertEqual(sunlight(g.with_heights(ridge), 90, 30)[2, 1], 0)
        self.assertGreater(sunlight(g.with_heights(ridge), 270, 30)[2, 1], .49)

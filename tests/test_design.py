import unittest
from field.design import *


class Design(unittest.TestCase):
    def test_F20_geometry(self):
        self.assertEqual(measure([[0, 0], [3, 4]])['length_m'], 5)
        self.assertEqual(measure([[0, 0], [3, 0], [3, 4]], True), dict(length_m=12, area_m2=6))

    def test_F22_grade(self):
        from field.grid import Grid
        g = Grid(np.zeros((5, 5)))
        result = grade(g, (2, -2), 2, 1)
        self.assertEqual(result.z[2, 2], 1)
        self.assertEqual(result.z[0, 2], 0)
        self.assertEqual(g.z.sum(), 0)

    def test_F21_balance(self):
        from field.grid import Grid
        g = Grid(np.zeros((2, 2)), 2)
        self.assertEqual(volumes(g, g.with_heights([[-2, 1], [0, np.nan]])),
                         dict(cut_m3=8, fill_m3=4, net_m3=-4, coverage_m2=12))

    def test_F24_canopy(self):
        a = plant('Apple', [0, 0])
        self.assertEqual(plant('Chives', [3, 0], [a])['overlaps'], [0])
        self.assertEqual(plant('Chives', [5, 0], [a])['overlaps'], [])

    def test_F25_zone(self):
        self.assertEqual(zone([[0, 0], [3, 4], [0, 4]], 1)['area_m2'], 6)
        np.testing.assert_allclose(sector([0, 0], 90, 60, 10)[37], [10, 0], atol=1e-8)
        with self.assertRaises(ValueError):
            zone([[0, 0], [3, 3], [0, 4], [3, 0]], 2)

    def test_F26_flow(self):
        line = irrigation([[0, 0], [3, 4]], .5, 2, 20)
        self.assertEqual(line['demand_lph'], 22)
        self.assertTrue(line['over_capacity'])

    def test_F28_totals(self):
        a = irrigation([[0, 0], [1, 0]], .5, 2, 20)
        s = schedule([plant('Apple', [0, 0])]*2, [a, a])
        self.assertEqual(s, dict(plants={'Apple': 2}, pipe_m=2, emitters=6, demand_lph=12))

    def test_F23_section(self):
        from field.grid import Grid
        g = Grid(np.zeros((11, 11)))
        b = swale(g, [[0, -5], [10, -5]], 4, .5, .2)
        np.testing.assert_allclose(b.z[5:10, 5], [-.5, -.375, 0, .2, 0])
        self.assertGreater(volumes(g, b)['fill_m3'], 0)

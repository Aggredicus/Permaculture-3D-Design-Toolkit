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

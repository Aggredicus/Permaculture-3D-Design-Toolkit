import unittest
from field.grid import Grid
from field.analysis import *


class Analysis(unittest.TestCase):
    def test_F17_gradient(self):
        s, a = slope(Grid([[0, 2], [0, 2]], 2))
        np.testing.assert_allclose(s, 45)
        np.testing.assert_allclose(a, 270)
        self.assertTrue(np.isnan(slope(Grid(np.ones((2, 2))))[1]).all())

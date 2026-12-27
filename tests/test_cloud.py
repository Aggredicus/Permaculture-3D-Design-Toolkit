import unittest
from field.cloud import *
from field.grid import Grid


class Cloud(unittest.TestCase):
    def test_F04_las(self):
        b = bytearray(247)
        b[:4] = b'LASF'
        b[24:26] = bytes([1, 2])
        struct.pack_into('<HI', b, 94, 227, 227)
        struct.pack_into('<BHI', b, 104, 0, 20, 1)
        struct.pack_into('<6d', b, 131, .1, .1, .1, 40, 30, 20)
        struct.pack_into('<3i', b, 227, 3, -2, 10)
        b[242] = 34
        xyz, c = read_las(b)
        np.testing.assert_allclose(xyz, [[40.3, 29.8, 21]])
        self.assertEqual(c[0], 2)
        with self.assertRaises(ValueError):
            read_las(b[:-1])

    def test_F05_controls(self):
        a = np.vstack([np.eye(3), [1, 2, 3]])
        b = 3*a + [500000, 4700000, 200]
        r, t, e = fit(a[:3], b[:3])
        np.testing.assert_allclose(a[3] @ r + t, b[3], rtol=0, atol=1e-7)
        self.assertLess(e.max(), 1e-7)

    def test_F10_surface(self):
        g = Grid(np.zeros((2, 2)))
        z = surface([[0, 0, 1], [0, 0, 9], [1, -1, 2]], g).z
        np.testing.assert_equal(z, [[9, np.nan], [np.nan, 2]])

    def test_F14_classes(self):
        g = Grid(np.zeros((7, 7)))
        p = np.column_stack([a.ravel() for a in (*g.xy(), g.z)])
        p[24, 2] = 6
        labels = classify(p, g)
        self.assertEqual(labels[24], 1)
        self.assertEqual((labels == 2).sum(), 48)

    def test_F34_round_trip(self):
        a = [[-7, 1, 0], [10.3567, 2, 5]]
        b, c = read_las(las(a, [1, 2]))
        np.testing.assert_allclose(a, b, atol=.00051)
        np.testing.assert_equal(c, [1, 2])

    def test_F11_terrain(self):
        g = Grid(np.zeros((2, 2)))
        z = terrain([[0, 0, 3], [0, 0, 11], [0, 0, 1]], [2, 1, 2], g).z
        self.assertEqual(z[0, 0], 2)
        self.assertTrue(np.isnan(z[1, 1]))

    def test_F15_register(self):
        a = np.vstack((np.eye(3), [0, 0, 0]))
        b = a[:, [1, 2, 0]] + 3
        p, _ = register(a, a, b, .001)
        np.testing.assert_allclose(p, b)
        with self.assertRaises(ValueError):
            register(a, a, b*2, .001)
        with self.assertRaises(ValueError):
            fit(a*0, b)

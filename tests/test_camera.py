import unittest
from field.camera import *


class Camera(unittest.TestCase):
    def test_F06_pose(self):
        x = np.random.default_rng(7).uniform(size=(15, 3))
        P = np.array([[100, 0, 20, 60], [0, 100, 20, 60], [0, 0, 1, 3.]])
        uv, _ = project(P, x)
        p, c, err = camera(x[:-1], uv[:-1])
        np.testing.assert_allclose(c, [0, 0, -3], atol=1e-8)
        np.testing.assert_allclose(project(p, x[-1])[0], uv[-1])
        self.assertLess(err.max(), 1e-7)
        x[:, 2] = 0
        with self.assertRaises(ValueError):
            camera(x, uv)

    def test_F07_stereo(self):
        a = np.random.default_rng(2).random((64, 96))
        p, valid = stereo(a, np.roll(a, -5, axis=1), 100, .2, 12)
        self.assertGreater(valid.mean(), .75)
        np.testing.assert_allclose(p[:, 2], 4)
        with self.assertRaises(ValueError):
            stereo(a, a*0, 100, .2, 12)

    def test_F09_ortho(self):
        from field.grid import Grid
        g = Grid([[0, 0, 0], [0, 1, np.nan]])
        P = np.array([[2, 0, 0, 0], [0, -2, 0, 0], [0, 0, -1, 2.]])
        image = np.arange(27, dtype='u1').reshape(3, 3, 3)
        result = ortho(g, P, image)
        np.testing.assert_equal(result[1, 1, :3], image[2, 2])
        self.assertEqual(result[1, 2, 3], 0)

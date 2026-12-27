import unittest
from field.splats import *


class Splats(unittest.TestCase):
    def test_F13_front_and_back(self):
        import struct
        def point(z, r, g):
            return struct.pack('<6f8B', 0, 0, z, .1, .1, .1, r, g, 0, 255, 255, 128, 128, 128)
        b = point(1, 255, 0)+point(2, 0, 255)
        image = render(b, np.eye(3, 4), 25, 32, 32)
        np.testing.assert_equal(image[16, 16], [255, 0, 0])
        self.assertGreater(image[17, 16, 0], image[20, 16, 0])
        with self.assertRaises(ValueError):
            render(b[:-1], np.eye(3, 4), 25)

    def test_F12_seed(self):
        data = generate([[0, 0, 2], [1, 0, 2]], np.array([[255, 0, 0], [0, 255, 0]], 'u1'))
        self.assertEqual(len(data), 64)
        self.assertGreater(render(data, np.eye(3, 4), 25, 64, 64)[32, 32, 0], 200)

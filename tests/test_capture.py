import tempfile
import unittest
import shutil
from field.capture import *


class Capture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        a = np.random.default_rng(18).integers(0, 255, (80, 120, 3), dtype='u1')
        for i in range(3):
            Image.fromarray(np.roll(a, -i*4, axis=1)).save(self.root/f'{i}.png')

    def test_F02_phone(self):
        a, b, _ = photos(self.root)
        p, rgb = pair(a, b, 200, .1, 12)
        self.assertEqual(p.shape, rgb.shape)
        np.testing.assert_allclose(p[:, 2], 5)
        with self.assertRaises(ValueError):
            pair(a, a, 200, .1, 12)

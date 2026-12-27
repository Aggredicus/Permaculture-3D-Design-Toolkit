import unittest
from field.grid import Grid
from field.export import *


class Export(unittest.TestCase):
    def test_F35_obj(self):
        lines = list(obj(Grid([[1, 1], [0, 0]])))
        xyz = np.array([list(map(float, l.split()[1:])) for l in lines if l.startswith('v ')])
        faces = [l.split()[1:] for l in lines if l.startswith('f ')]
        self.assertEqual(len(faces), 2)
        for f in faces:
            a, b, c = xyz[np.array(f, int)-1]
            self.assertGreater(np.cross(b-a, c-a)[2], 0)

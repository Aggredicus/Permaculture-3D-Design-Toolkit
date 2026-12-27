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

    def test_F33_geotiff(self):
        from PIL import Image
        import io
        g = Grid([[2, 3], [np.nan, 4]], 2, 300001, 4700001, 32616)
        with Image.open(io.BytesIO(geotiff(g))) as im:
            np.testing.assert_equal(np.array(im), g.z)
            self.assertEqual(im.tag_v2[33922][3:5], (300000, 4700002))
            self.assertIn(32616, im.tag_v2[34735])

    def test_F08_texture(self):
        from zipfile import ZipFile
        from io import BytesIO
        with ZipFile(BytesIO(textured(Grid(np.zeros((2, 2))), np.ones((2, 2, 4), 'u1')))) as z:
            self.assertEqual(len(z.namelist()), 3)
            self.assertIn(b'vt 0.250000000 0.750000000', z.read('site.obj'))
            self.assertIn(b'map_Kd site.png', z.read('site.mtl'))

    def test_F29_scale(self):
        from field.report import plan_svg
        from field.design import schedule
        from xml.etree.ElementTree import fromstring
        g = Grid([[0, 1], [0, 1]], 10)
        page = fromstring(plan_svg(g, [], schedule([], []), 200))
        self.assertEqual(page.attrib['width'], '297mm')
        self.assertIn('scale(5.0)', page[2].attrib['transform'])
        self.assertEqual(float(page[2][0].attrib['width'])*5, 50)
        with self.assertRaises(ValueError):
            plan_svg(g, [], schedule([], []), 20)

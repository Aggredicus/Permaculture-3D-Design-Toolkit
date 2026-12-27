from pathlib import Path
import unittest
from field.project import *


class Project(unittest.TestCase):
    def test_F32_replay(self):
        raw = Path('examples/garden.json').read_bytes()
        out = run(raw)
        self.assertEqual(out, run(raw))
        r = json.loads(out)
        self.assertEqual(r['schedule']['plants']['Apple'], 3)
        self.assertGreater(r['volume']['cut_m3'], 0)
        self.assertTrue(run(raw, 'las').startswith(b'LASF'))
        self.assertIn(b'<svg', run(raw, 'svg'))
        with self.assertRaises(ValueError):
            run(raw, 'tif')  # never invent a CRS
        with self.assertRaises(ValueError):
            run(raw.replace(b'"width": 4', b'"width": -2'))
        with self.assertRaises(ValueError):
            run(raw.replace(b'"number": 1', b'"number": NaN'))

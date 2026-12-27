import unittest
from pathlib import Path
import plan


class Core(unittest.TestCase):
    def test_F31_source_and_plan(self):
        self.assertIn('GNU AFFERO GENERAL PUBLIC LICENSE', Path('LICENSE').read_text())
        done = set()
        for i, _ in plan.order():
            self.assertTrue(plan.deps[i] <= done)
            done.add(i)
        self.assertEqual(len(done), 35)

    def test_F30_grid(self):
        from field.grid import sample, Grid
        g = sample()
        self.assertEqual(g.xy()[1][-1, 0], 0)
        with self.assertRaises(ValueError):
            g.z[1, 0] = 1
        with self.assertRaises(ValueError):
            Grid([[1, 2], [1, 3]], step=0)

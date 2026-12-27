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

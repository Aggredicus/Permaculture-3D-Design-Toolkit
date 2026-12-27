import unittest
from field.design import *


class Design(unittest.TestCase):
    def test_F20_geometry(self):
        self.assertEqual(measure([[0, 0], [3, 4]])['length_m'], 5)
        self.assertEqual(measure([[0, 0], [3, 0], [3, 4]], True), dict(length_m=12, area_m2=6))

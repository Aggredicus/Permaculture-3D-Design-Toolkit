from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from pathlib import Path
from field.store import Store, Denied


class Hosting(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.s = Store(Path(t.name)/'db')
        self.id, self.a = self.s.issue(1, 8)
        _, self.b = self.s.issue(1, 8)

    def test_owner_and_versions(self):
        key = self.s.save(self.a, 'Garden', b'one')['id']
        for task in [lambda: self.s.read(self.b, key), lambda: self.s.read(self.b, key, True, 1),
                     lambda: self.s.save(self.b, 'Title', b'bad', key, 1)]:
            with self.assertRaises(Denied) as e:
                task()
            self.assertEqual(e.exception.code, 404)
        self.assertFalse(self.s.dashboard(self.b)['projects'])
        with self.assertRaises(Denied):
            self.s.save(self.a, 'Two', b'two')
        self.s.save(self.a, 'Title', b'two', key, 1)
        with self.assertRaises(Denied):
            self.s.save(self.a, 'Stale', b'stale', key, 1)
        self.assertEqual(self.s.read(self.a, key), (b'two', 2))
        self.s.disable(self.id)
        with self.assertRaises(Denied):
            self.s.dashboard(self.a)

    def test_monthly_budget_is_atomic(self):
        def reserve(_):
            try:
                return self.s.reserve(self.a, 'json')
            except Denied:
                return None
        with ThreadPoolExecutor(4) as pool:
            tickets = list(filter(None, pool.map(reserve, range(4))))
        self.assertEqual(len(tickets), 1)
        self.s.settle(tickets[0], 213, 'ok')
        self.s.settle(tickets[0], 0, 'ok')
        self.assertEqual(self.s.dashboard(self.a)['used_ms'], 213)
        self.assertEqual(self.s.dashboard(self.b)['used_ms'], 0)

    def test_private_usage_report(self):
        self.s.save(self.a, 'Secret project', b'private')
        ticket = self.s.reserve(self.a, 'obj')
        month = self.s.dashboard(self.a)['period']
        self.s.settle(ticket, 83, 'failed')
        rows = self.s.report(month)
        self.assertNotIn('Secret project', str(rows))
        self.assertNotIn(self.a, str(rows))
        self.assertEqual(sum(r['failed_ms'] for r in rows), 83)
        self.assertEqual(sum(r['jobs'] for r in self.s.report('2001-01')), 0)

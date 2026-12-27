from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from starlette.testclient import TestClient
from field.server import application, Store


class Api(unittest.TestCase):
    def test_requests(self):
        with TemporaryDirectory() as tmp:
            store = Store(Path(tmp)/'test')
            owner, key = store.issue(2, 100)
            url = 'http://127.0.0.1:8765'
            with TestClient(application(store, url), base_url=url) as c:
                path = '/api/projects'
                self.assertEqual(c.get(path).status_code, 401)
                c.headers['Authorization'] = 'Bearer '+key
                self.assertEqual(c.get(path, headers={'Origin': 'https://other.invalid'}).status_code, 403)
                self.assertEqual(c.get(path, headers={'Host': 'other.invalid'}).status_code, 403)
                self.assertEqual(c.get('/LICENSE').status_code, 404)
                self.assertEqual(c.post(path, json={'title': 'a'*530000}).status_code, 413)
                self.assertEqual(c.post(path, content=b'bad').status_code, 415)
                data = {'title': 'Test', 'version': 1}
                rec = c.post(path, json=data).json()
                edit = path+'/'+rec['id']
                self.assertEqual(c.get(edit).json(), data)
                self.assertEqual(c.delete(edit).status_code, 428)
                self.assertEqual(c.put(edit, json=data, headers={'If-Match':'"1"'}).status_code, 200)
                self.assertEqual(c.delete(edit, headers={'If-Match':'"1"'}).status_code, 409)
                self.assertEqual(c.post('/api/run/json', json=data).status_code, 200)
                self.assertEqual(c.post('/api/run/zip', json=data).status_code, 404)
                self.assertEqual(c.post('/api/run/json', json=dict(data, operations=[{}])).status_code, 422)
                self.assertEqual(c.get(path).json()['jobs'], 2)
                self.assertEqual(c.delete(edit, headers={'If-Match':'"2"'}).status_code, 204)
                store.disable(owner)
                self.assertEqual(c.get(path).status_code, 401)

    def test_budget_never_blocks_project_recovery(self):
        with TemporaryDirectory() as tmp:
            store = Store(Path(tmp)/'test')
            owner, key = store.issue(1, 8)
            url = 'http://127.0.0.1:8765'
            with TestClient(application(store, url), base_url=url) as c:
                c.headers['Authorization'] = 'Bearer '+key
                inputs = dict(title='Stored', version=1)
                project = c.post('/api/projects', json=inputs).json()
                job = store.reserve(key, 'json')
                store.settle(job, 8000, 'timeout')
                self.assertEqual(c.post('/api/run/json', json=inputs).status_code, 429)
                self.assertEqual(c.get('/api/projects/'+project['id']).json(), inputs)
                self.assertEqual(c.get('/studio.js').status_code, 200)
                self.assertIn("default-src 'none'", c.get('/').headers['content-security-policy'])

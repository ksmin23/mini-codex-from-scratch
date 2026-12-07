"""Shared main/Lab HTTP boundary tests on an ephemeral loopback listener."""
import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from uuid import uuid4
from mini_codex_backend.server import Handler

try:
    from mini_codex_backend.service import Service
    from mini_codex_backend.config import Settings
except ModuleNotFoundError:
    Service = None


class HttpContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.server.daemon_threads = True
        if Service:
            cls.server.service = Service(Settings())
            cls.server.config_error = None
            cls.server.mode = 'fixture'
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def call(self, method, path, body=b'', **overrides):
        headers = {'Host': '127.0.0.1:8765', 'Origin': 'http://127.0.0.1:1420',
                   'Content-Type': 'application/json'}
        headers.update(overrides)
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        try:
            c.request(method, path, body=body, headers=headers)
            r = c.getresponse()
            data = r.read()
            return r.status, dict(r.getheaders()), data
        finally:
            c.close()

    def endpoint(self):
        if not Service:
            return '/api/chat'
        status, _, data = self.call('POST', '/api/conversations', b'{}')
        self.assertEqual(status, 201)
        return '/api/conversations/' + json.loads(data)['id'] + '/runs'

    def test_origin_host_and_preflight(self):
        for origin in ['http://127.0.0.1:1420', 'tauri://localhost', 'http://tauri.localhost', 'https://tauri.localhost']:
            status, headers, _ = self.call('OPTIONS', '/api/chat', Origin=origin)
            self.assertEqual(status, 204)
            self.assertEqual(headers['Access-Control-Allow-Origin'], origin)
        for headers in [{'Origin': 'https://example.com'}, {'Host': 'example.com'}]:
            status, result, _ = self.call('POST', self.endpoint(), b'{}', **headers)
            self.assertEqual(status, 403)
            if 'Origin' in headers:
                self.assertNotIn('Access-Control-Allow-Origin', result)

    def test_malformed_json_type_and_request_size(self):
        path = self.endpoint()
        for body, headers, expected in [
            (b'{', {}, 400), (b'[]', {}, 400), (b'\xff', {}, 400),
            (b'{}', {'Content-Type': 'text/plain'}, 415),
            (b'', {}, 413), (b'x' * 32001, {}, 413),
        ]:
            with self.subTest(expected=expected, headers=headers):
                self.assertEqual(self.call('POST', path, body, **headers)[0], expected)
        # A rejected request must not prevent the next valid request.
        body = json.dumps({'prompt': 'valid', 'request_id': str(uuid4())}).encode()
        status, _, _ = self.call('POST', path, body)
        self.assertEqual(status, 202 if Service else 200)
        if Service:
            for run in self.server.service.runs.values():
                self.server.service.cancel(run.id)

    def test_steering_http_boundary(self):
        from unittest.mock import patch
        s=self.server.service
        cid=s.create()['id']
        with patch('mini_codex_backend.service.Thread'):
            run=s.get_run(s.start(cid,'/steering',str(uuid4()))['id'])
        s.update(run,status='running',session_id='s1',turn_id='t1')
        path='/api/conversations/'+cid+'/steering'
        body={'run_id':run.id,'text':'Only a table','submission_key':str(uuid4()),'session_id':'s1','turn_id':'t1'}
        self.assertEqual(self.call('POST',path,json.dumps(body).encode(),Origin='https://example.com')[0],403)
        self.assertEqual(self.call('POST',path,json.dumps({**body,'run_id':{}}).encode())[0],400)
        self.assertEqual(self.call('POST',path,json.dumps({**body,'submission_key':'invalid'}).encode())[0],400)
        with patch('mini_codex_backend.steering.Thread'):
            status,_,data=self.call('POST',path,json.dumps(body).encode());self.assertEqual(status,202)
            status,_,again=self.call('POST',path,json.dumps(body).encode());self.assertEqual(json.loads(data)['id'],json.loads(again)['id'])
        self.assertEqual(len(s.snapshot(cid)['messages']),2)
        s.cancel(run.id)

    def test_prompt_limits(self):
        path = self.endpoint()
        for prompt in ['', ' ', 'x' * 4001, None, 42]:
            with self.subTest(prompt_type=type(prompt).__name__):
                body = json.dumps({'prompt': prompt, 'request_id': str(uuid4())}).encode()
                self.assertEqual(self.call('POST', path, body)[0], 400)
        body = json.dumps({'prompt': 'x' * 4000, 'request_id': str(uuid4())}).encode()
        status, _, data = self.call('POST', path, body)
        self.assertEqual(status, 202 if Service else 200)
        if Service:
            self.server.service.cancel(json.loads(data)['id'])


if __name__ == '__main__':
    unittest.main()

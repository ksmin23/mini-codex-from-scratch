import http.client,json,unittest
from http.server import ThreadingHTTPServer
from threading import Thread
from uuid import uuid4
from unittest.mock import patch
from mini_codex_backend.server import Handler
from mini_codex_backend.service import Service
from test_goals import SETTINGS
class GoalsHTTP(unittest.TestCase):
 def setUp(self):
  self.s=Service(SETTINGS);self.cid=self.s.create()['id'];self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.server.service=self.s;self.server.mode='fixture';self.server.config_error=None;self.server.daemon_threads=True;self.thread=Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join();self.s.store.close()
 def call(self,path,body=None,origin='tauri://localhost'):
  c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=3);c.request('GET' if body is None else 'POST','/api'+path,None if body is None else json.dumps(body),{'Host':'127.0.0.1:8765','Content-Type':'application/json','Origin':origin});r=c.getresponse();out=r.status,json.loads(r.read());c.close();return out
 def goal(self):
  code,g=self.call('/conversations/'+self.cid+'/goals',{'request_id':str(uuid4()),'objective':'Read docs','completion_criteria':'Source-linked comparison','constraints':'Read only'});self.assertEqual(code,201);return g
 def test_PG01_creation_origin_and_G2(self):
  p='/conversations/'+self.cid+'/goals';self.assertEqual(self.call(p,origin='https://evil.invalid')[0],403);g=self.goal();self.assertEqual(self.call(p)[1]['goals'][0]['id'],g['id']);self.assertFalse(self.s.runs)
 def test_PG05_direct_general_routes_cannot_bypass(self):
  g=self.goal()
  with patch('mini_codex_backend.goals.Thread'):
   code,g=self.call('/goals/'+g['id']+'/actions',{'request_id':'start','expected_revision':0,'action':'start'});self.assertEqual(code,200)
  self.assertEqual(self.call('/conversations/'+self.cid+'/runs',{'prompt':'q','request_id':str(uuid4())})[0],409)
  self.assertIn(self.call('/conversations/'+self.cid+'/runs',{'prompt':'q','request_id':str(uuid4()),'goal_id':g['id'],'source':'user_continue'})[0],(400,409))
  self.assertEqual(len(self.s.runs),1)
 def test_PG02_fixture_cannot_touch_g1(self):
  g=self.goal();self.assertEqual(self.call('/conversations/'+self.cid+'/foundation',{'action':'ready','goal_id':g['id'],'revision':0,'request_id':'fake'})[0],409)
 def test_auto_controls_require_explicit_fixture_mode(self):
  g=self.goal()
  path='/goals/'+g['id']+'/actions'
  for action in ('fixture_auto_allow','fixture_auto_revoke'):
   code, body=self.call(path, {'action':action,'request_id':str(uuid4()),
                               'expected_revision':g['revision'],'user_opt_in':True})
   self.assertEqual((code,body['error']),(409,'goalAutoDisabled'))
  snapshot=self.call('/conversations/'+self.cid+'/goals')[1]
  self.assertFalse(snapshot['automatic_dispatch'])
  self.assertFalse(snapshot['fixture_auto_followup'])
  self.assertFalse(snapshot['validation_auto_followup'])
  self.assertEqual(snapshot['goals'][0]['reserved']['inputs'],0)

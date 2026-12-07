import http.client
from http.server import ThreadingHTTPServer
import json
from threading import Thread
import unittest
from uuid import uuid4
from mini_codex_backend.server import Handler
from mini_codex_backend.service import Service
from mini_codex_backend.foundation import FakeAdapter
from mini_codex_backend.config import Settings

class FoundationHTTP(unittest.TestCase):
 def setUp(self):
  self.s=Service(Settings());self.s.foundation_adapter=FakeAdapter();self.cid=self.s.create()['id']
  self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.server.service=self.s;self.server.mode='fixture';self.server.config_error=None;self.server.daemon_threads=True
  self.thread=Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join();self.s.store.close()
 def call(self,body=None,origin='tauri://localhost'):
  c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=3)
  c.request('GET' if body is None else 'POST','/api/conversations/'+self.cid+'/foundation',None if body is None else json.dumps(body),{'Host':'127.0.0.1:8765','Content-Type':'application/json','Origin':origin})
  response=c.getresponse();out=response.status,json.loads(response.read());c.close();return out
 def test_live_mode_denies_read_and_write(self):
  self.server.mode='agents'
  self.assertEqual(self.call()[0],403);self.assertEqual(self.call({'action':'create','request_id':str(uuid4())})[0],403)
  self.assertEqual(self.s.foundation.snapshot(self.cid)['goals'],[])
 def test_fixture_idempotency_conflicts_origin_and_readonly_reconnect(self):
  body={'action':'create','request_id':str(uuid4())};code,snap=self.call(body);self.assertEqual(code,200)
  self.assertEqual(self.call(body)[1]['goals'],snap['goals'])
  self.assertEqual(self.call(origin='https://evil.invalid')[0],403)
  before=self.call()[1];after=self.call()[1];self.assertEqual(before['records'],after['records']);self.assertEqual(self.s.foundation_adapter.calls,[])
  g=snap['goals'][0]
  self.assertEqual(self.call({'action':'start','goal_id':g['id'],'revision':99,'request_id':str(uuid4())})[0],409)
 def test_invalid_id_and_cross_conversation_are_rejected_without_500(self):
  self.assertEqual(self.call({'action':'pause','goal_id':[],'request_id':str(uuid4())})[0],409)
  self.assertEqual(self.call({'action':[],'request_id':str(uuid4())})[0],409)
  self.assertEqual(self.call({'action':'create','request_id':None})[0],409)

 def test_cancel_settle_returns_success_without_post_terminal_mutation(self):
  _,snap=self.call({'action':'create','request_id':str(uuid4())});g=snap['goals'][0]
  for action in ('ready','start','dispatch','missing','cancel','settle'):
   g=self.s.foundation.read(g['id'])
   code,snap=self.call({'action':action,'goal_id':g['id'],'revision':g['revision'],'request_id':str(uuid4())})
   self.assertEqual(code,200,(action,snap))
   if action=='missing':self.assertTrue(any(r.get('state')=='unknown' for r in snap['records']))
  self.assertEqual(snap['goals'][0]['state'],'cancelled')

 def test_replayed_fixture_events_have_no_duplicate_effects_or_terminal_edits(self):
  _,snap=self.call({'action':'create','request_id':str(uuid4())});g=snap['goals'][0]
  for action in ('ready','start','dispatch','cancel','settle'):
   g=self.s.foundation.read(g['id']);body={'action':action,'goal_id':g['id'],'revision':g['revision'],'request_id':str(uuid4())}
   code,first=self.call(body);self.assertEqual(code,200)
   calls=list(self.s.foundation_adapter.calls);code,again=self.call(body)
   self.assertEqual(code,200);self.assertEqual(first['records'],again['records']);self.assertEqual(first['revision'],again['revision']);self.assertEqual(self.s.foundation_adapter.calls,calls)
  current=self.s.foundation.read(g['id']);before=self.s.foundation.snapshot(self.cid)
  for action in ('expire','missing','settle'):
   self.assertEqual(self.call({'action':action,'goal_id':g['id'],'revision':current['revision'],'request_id':str(uuid4())})[0],409)
  self.assertEqual(before['records'],self.s.foundation.snapshot(self.cid)['records'])

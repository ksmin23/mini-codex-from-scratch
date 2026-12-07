import http.client,json,threading,unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from mini_codex_backend.server import Handler
from mini_codex_backend.service import Service
from mini_codex_backend.config import Settings
from mini_codex_backend.skills import inspect,NAME
from mini_codex_backend.mcp import registration,URL,SEARCH

class SkillsHTTP(unittest.TestCase):
 def setUp(self):
  row={'path':str(Path(__file__).resolve().parents[2]/'examples/skills/docs-research/SKILL.md'),'enabled':True};self.bundle=inspect(row)
  self.s=Service(Settings(skills_config=(row,),mcp_servers=registration({'openai_docs':{'url':URL,'enabled_tools':[SEARCH]}})))
  self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.server.daemon_threads=True;self.server.service=self.s;self.server.config_error=None;self.server.mode='fixture'
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.cid=self.s.create()['id']
 def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join();self.s.store.close()
 def call(self,path,data=None):
  c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=3)
  c.request('GET' if data is None else 'POST','/api'+path,None if data is None else json.dumps(data),{'Host':'127.0.0.1:8765','Content-Type':'application/json','Origin':'tauri://localhost'})
  response=c.getresponse();result=(response.status,json.loads(response.read()));c.close();return result
 def test_selection_health_and_immutable_http_binding(self):
  code,data=self.call('/health');self.assertEqual(code,200);self.assertNotIn('skills_config',data['settings']);self.assertTrue(data['skills'][0]['available'])
  path='/conversations/'+self.cid
  code,c=self.call(path+'/skills',{'skill_id':NAME,'bundle_hash':self.bundle['bundle_hash'],'revision':0});self.assertEqual(code,200)
  self.assertEqual(self.call(path+'/skills',{'skill_id':None,'revision':0})[0],409)
  request={'prompt':'public docs','request_id':str(uuid4()),'mcp_ids':['openai_docs'],'skill':{'id':NAME,'bundle_hash':self.bundle['bundle_hash'],'revision':c['revision']}}
  with patch('mini_codex_backend.service.Thread'):
   code,r=self.call(path+'/runs',request);self.assertEqual(code,202);self.assertEqual(self.call(path+'/runs',request)[1]['id'],r['id'])
  run=self.s.get_run(r['id']);self.s.update(run,status='completed',session_id='s',skill_state='installed')
  self.assertEqual(self.call(path+'/mcp',{'ids':[]})[0],409)
  self.assertEqual(self.call(path+'/runs',{'prompt':'bypass','request_id':str(uuid4()),'mcp_ids':['openai_docs']})[0],409)
  self.assertEqual(self.call('/runs/'+r['id']+'/skills/resume',{})[0],409)
 def test_wrong_skill_type_and_resume_missing(self):
  path='/conversations/'+self.cid
  self.assertEqual(self.call(path+'/skills',{'skill_id':NAME,'bundle_hash':'wrong','revision':0})[0],409)
  self.assertEqual(self.call(path+'/runs',{'prompt':'x','request_id':str(uuid4()),'mcp_ids':['openai_docs'],'skill':[]})[0],409)
  self.assertEqual(self.call('/runs/missing/skills/resume',{})[0],404)

import json,sqlite3,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
from uuid import uuid4
from mini_codex_backend.mcp import registration,URL,SEARCH,tools,confirm,McpSettingsError
from mini_codex_backend.config import Settings,load_settings,ConfigError
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.local_tools import local_agent_options

CONFIG={'openai_docs':{'url':URL,'enabled_tools':[SEARCH]}}
class MCPTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.home=Path(self.tmp.name);self.settings=Settings(mcp_servers=registration(CONFIG))
  self.s=Service(self.settings,store=Store(self.home/'db'));self.addCleanup(self.s.store.close)
  self.cid=self.s.create()['id']
 def start(self,**kw):
  with patch('mini_codex_backend.service.Thread'):
   return self.s.get_run(self.s.start(self.cid,'question',str(uuid4()),**kw)['id'])
 def test_config_subset_and_defaults(self):
  p=self.home/'config.toml';p.write_text('[mcp_servers.openai_docs]\nurl="'+URL+'"\nenabled_tools=["'+SEARCH+'"]\n')
  x=load_settings(p,env={});self.assertEqual(x.mcp_servers,registration(CONFIG));self.assertEqual(load_settings(self.home/'absent',env={}).mcp_servers,())
 def test_config_rejects_unsupported_and_untrusted_without_values(self):
  for text in ('url="http://127.0.0.1/mcp"\nenabled_tools=["x"]','url="'+URL+'"\nenabled_tools=[]','url="'+URL+'"\nenabled_tools=["'+SEARCH+'"]\nheaders={Authorization="secret-sentinel"}'):
   with self.subTest(text=text):
    p=self.home/'bad.toml';p.write_text('[mcp_servers.openai_docs]\n'+text)
    with self.assertRaises(ConfigError)as cm:load_settings(p,env={})
    self.assertNotIn('secret-sentinel',str(cm.exception))
 def test_selection_persists_and_is_conversation_scoped(self):
  self.s.mcp_selection(self.cid,['openai_docs']);other=self.s.create()['id']
  self.assertEqual(self.s.snapshot(other).get('mcp_selection',[]),[])
  store=Store(self.home/'db');self.addCleanup(store.close);s=Service(self.settings,store=store)
  self.assertEqual(s.snapshot(self.cid)['mcp_selection'],['openai_docs'])
 def test_selection_active_and_invalid_rejected(self):
  for ids in (['x'],['openai_docs','openai_docs'],'openai_docs'):
   with self.assertRaises(RequestError):self.s.mcp_selection(self.cid,ids)
  self.start(mcp_ids=['openai_docs'])
  with self.assertRaises(RequestError):self.s.mcp_selection(self.cid,[])
 def test_conflicts_preserve_no_run(self):
  for kw in ({'snapshot_id':'x'},{'coding_task':True}):
   with self.assertRaises(RequestError):self.start(mcp_ids=['openai_docs'],**kw)
  self.assertEqual(self.s.snapshot(self.cid)['runs'],[])
 def test_binding_is_frozen_and_not_global_settings(self):
  r=self.start(mcp_ids=['openai_docs']);self.assertEqual(r.mcp['servers'][0]['hash'],registration(CONFIG)[0]['hash'])
  self.assertNotIn('mcp_servers',r.settings);self.assertEqual(tools(r)[0]['allowed_tools'],[SEARCH])
 def test_request_id_conflict(self):
  key=str(uuid4())
  with patch('mini_codex_backend.service.Thread'):
   a=self.s.start(self.cid,'x',key,mcp_ids=['openai_docs'])
   self.assertEqual(self.s.start(self.cid,'x',key,mcp_ids=['openai_docs'])['id'],a['id'])
   with self.assertRaises(RequestError):self.s.start(self.cid,'x',key,mcp_ids=[])
 def test_storage_failure_never_dispatches(self):
  with patch.object(self.s.store,'save',side_effect=sqlite3.OperationalError()),patch('mini_codex_backend.service.Thread')as thread:
   with self.assertRaises(sqlite3.Error):self.start(mcp_ids=['openai_docs'])
   thread.assert_not_called()
 def test_explicit_removal_and_confirmation(self):
  r=self.start(mcp_ids=['openai_docs']);confirm(self.s,r,{'agent':{'tools':tools(r)}})
  self.assertEqual(r.mcp['status'],'confirmed');self.s.update(r,status='completed')
  other=self.start(mcp_ids=[]);self.assertEqual(local_agent_options(other)['tools'],[])
  with self.assertRaises(McpSettingsError):confirm(self.s,other,{'agent':{'tools':tools(r)}})
  confirm(self.s,other,{'agent':{'tools':[]}});self.assertEqual(other.mcp['status'],'confirmed')
 def test_no_confirmation_from_missing_fields(self):
  r=self.start(mcp_ids=['openai_docs'])
  for data in ({},{'agent':{'tools':[]}}):
   with self.assertRaises(McpSettingsError):confirm(self.s,r,data)
  self.assertEqual(r.mcp['status'],'unconfirmed')
 def test_duplicate_history_structured_output_sources_and_secret_redaction(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.update(r,session_id='s',turn_id='t')
  item={'id':'i','turn_id':'t','type':'mcp_call','status':'completed','name':SEARCH,'server_label':'openai_docs','output':{'text':'Bearer secret-sentinel '+URL+' https://untrusted.example/path'}}
  for _ in range(2):self.s.record_item(r,item,'history')
  self.assertEqual(len(r.events),1);self.assertEqual(r.events[0]['sources'],[URL]);self.assertNotIn('secret-sentinel',r.events[0]['output'])
 def test_output_utf8_cap_and_error_visible(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.update(r,session_id='s',turn_id='t')
  self.s.record_item(r,{'id':'i','turn_id':'t','type':'mcp_call','status':'failed','error':{'code':'auth'},'output':{'text':'가'*70000}},'history')
  row=r.events[0];self.assertTrue(row['output_truncated']);self.assertIn('auth',row['error']);self.assertLessEqual(len(row['output'].encode()),65540)
 def test_observed_call_threshold_cancels_without_replay(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.update(r,session_id='s',turn_id='t')
  with patch.object(self.s,'cancel')as cancel:
   for i in range(5):self.s.record_item(r,{'id':str(i),'turn_id':'t','type':'mcp_call','status':'in_progress'},'history')
   cancel.assert_called_once_with(r.id,reason='mcp_call_limit')
 def test_fixture_success_and_failure(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.fixture_mcp(r)
  self.assertEqual(r.status,'completed');self.assertEqual(len(r.events),1);self.assertTrue(r.events[0]['sources'])
  r=self.start(mcp_ids=['openai_docs']);r.prompt='/mcp-error';self.s.fixture_mcp(r);self.assertEqual(r.status,'failed')
 def test_sdk_serializes_direct_mcp_and_no_credentials(self):
  import httpx2
  from openai import OpenAI
  requests=[]
  def respond(req):requests.append(json.loads(req.content));return httpx2.Response(200,json={'id':'s','status':'idle'})
  r=self.start(mcp_ids=['openai_docs'])
  with OpenAI(api_key='synthetic-not-a-key',http_client=httpx2.Client(transport=httpx2.MockTransport(respond)))as client:
   client.beta.agents.sessions.update('s',agent=local_agent_options(r))
  self.assertEqual(requests[0]['agent']['tools'],tools(r));self.assertNotIn('authorization',json.dumps(requests[0]))

 def test_fixture_restart_does_not_replay_tool_or_input(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.update(r,session_id='fixture-s',turn_id='fixture-t',status='running',submission_state='fixture')
  store=Store(self.home/'db');self.addCleanup(store.close);other=Service(self.settings,store=store)
  with patch.object(other,'fixture_mcp')as fixture:other.restore();fixture.assert_not_called()
  self.assertEqual(other.get_run(r.id).status,'failed');self.assertEqual(len(other.snapshot(self.cid)['runs']),1)
 def test_removed_registration_preserves_old_run_but_rejects_new_selection(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.update(r,status='completed')
  store=Store(self.home/'db');self.addCleanup(store.close);other=Service(Settings(),store=store)
  self.assertEqual(other.get_run(r.id).mcp['servers'][0]['url'],URL)
  with self.assertRaises(RequestError):other.start(self.cid,'next',str(uuid4()),mcp_ids=['openai_docs'])

 def test_late_in_progress_cannot_replace_completed_result(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.update(r,session_id='s',turn_id='t')
  item={'id':'i','turn_id':'t','type':'mcp_call','status':'completed','output':{'text':'final '+URL}}
  self.s.record_item(r,item,'history');self.s.record_item(r,{**item,'status':'in_progress','output':{'text':'stale'}},'stream')
  self.assertEqual(r.events[0]['status'],'completed');self.assertIn('final',r.events[0]['output'])

 def test_explicit_error_classification_never_guesses_from_message(self):
  from mini_codex_backend.mcp import failure_code
  self.assertEqual(failure_code({'status_code':401}),'mcpAuthNeeded');self.assertEqual(failure_code({'status_code':403}),'mcpAuthNeeded')
  self.assertEqual(failure_code({'code':'timeout'}),'mcpTimedOut');self.assertEqual(failure_code({'code':'connection_error'}),'mcpConnectionFailed')
  self.assertEqual(failure_code({'message':'probably 401 timeout'}),'mcpFailureUnknown')
 def test_empty_results_differ_from_unknown_shape(self):
  from mini_codex_backend.mcp import empty_result
  self.assertTrue(empty_result({'hits':[]}));self.assertFalse(empty_result({'content':[{'text':'{"hits":[1]}'}]}));self.assertIsNone(empty_result({'text':'unknown'}))

 def test_confirmation_lookup_failure_cancels_created_work_without_resubmit(self):
  from mini_codex_backend.agents import Agents
  runner=object.__new__(Agents)
  for outcome in (TimeoutError(),ValueError(),False):
   with self.subTest(outcome=type(outcome).__name__):
    r=self.start(mcp_ids=['openai_docs']);self.s.update(r,session_id='session-'+r.id,turn_id='turn-'+r.id,status='running')
    with patch.object(runner,'confirm_settings',side_effect=outcome if isinstance(outcome,Exception)else None,return_value=outcome):runner.confirm_created_settings(self.s,r)
    self.assertTrue(r.cancel_requested);self.assertTrue(r.stop.is_set());self.assertEqual(r.status,'cancelling');self.assertEqual(r.mcp['status'],'unconfirmed')
    self.assertEqual(r.error,'mcpUnconfirmed');self.assertEqual(r.session_id,'session-'+r.id)
    self.s.update(r,status='cancelled')
 def test_malformed_confirmation_is_durable_unconfirmed(self):
  r=self.start(mcp_ids=['openai_docs'])
  for data in (None,[],{'agent':[]},{'agent':{'tools':[{'type':'mcp','transport':'invalid'}]}}):
   with self.assertRaises(McpSettingsError):confirm(self.s,r,data)
   self.assertEqual(r.mcp['status'],'unconfirmed')
 def test_unhashable_error_code_stays_unknown(self):
  from mini_codex_backend.mcp import failure_code
  for code in ([],{},None,401):self.assertEqual(failure_code({'code':code}),'mcpFailureUnknown')
 def test_malformed_and_credentialed_sources_do_not_drop_result(self):
  r=self.start(mcp_ids=['openai_docs']);self.s.update(r,session_id='s',turn_id='t')
  self.s.record_item(r,{'id':'i','turn_id':'t','type':'mcp_call','status':'completed','output':{'text':'https://[invalid https://user:password@developers.openai.com/mcp '+URL}},'history')
  self.assertEqual(r.events[0]['sources'],[URL]);self.assertIn('[invalid',r.events[0]['output'])

import base64,json,os,sqlite3,tempfile,time,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch,Mock
from mini_codex_backend.config import Settings
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.local_tools import policy,PROFILE,POLICY,local_agent_options,digest,LIMIT

PASS='import unittest\nclass Demo(unittest.TestCase):\n def test_sum(self): self.assertEqual(2+3,5)\n'
class LocalToolsTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)/'source';(self.root/'tests').mkdir(parents=True)
  (self.root/'tests/test_demo.py').write_text(PASS)
  self.s=Service(Settings(),store=Store(Path(self.tmp.name)/'db'));self.addCleanup(self.s.store.close)
  self.p=self.s.project('Local demo',str(self.root));self.cid=self.s.create(self.p['id'])['id'];review=self.s.folder_review(self.p['id'])
  self.snap=self.s.confirm_snapshot(self.p['id'],review['id'],['tests/test_demo.py'],str(uuid4()))
  with patch('mini_codex_backend.service.Thread'):
   row=self.s.start(self.cid,'test',str(uuid4()),snapshot_id=self.snap['id'],local_tools=True)
  self.r=self.s.get_run(row['id']);self.s.update(self.r,session_id='session-test',turn_id='turn-test',status='running')
 def action(self,**kw):return {'type':'function_call','name':'run_project_tests','arguments':{'snapshot_id':self.snap['id'],'profile_id':PROFILE},'turn_id':'turn-test','call_id':'call-test',**kw}
 def capture(self,**kw):self.s.capture_actions(self.r,[self.action(**kw)]);return self.r.local_actions[-1]
 def data(self):return self.s.local_snapshot(self.r)
 def test_policy_three_ways_deny_precedence(self):
  self.assertEqual(policy('file_read',within=True),'allow');self.assertEqual(policy('network'),'ask')
  for kw in ({'supported':False},{'forbidden':True},{'valid':False}):self.assertEqual(policy('file_read',within=True,**kw),'deny')
  self.assertEqual(policy('process',within=True),'ask')
 def test_registration_and_explicit_optout(self):
  opts=local_agent_options(self.r);self.assertEqual(opts['tools'][0]['parameters']['properties']['snapshot_id']['enum'],[self.snap['id']])
  self.r.local_tools=False;self.assertEqual(local_agent_options(self.r)['tools'],[])
 def test_sdk_sends_synchronous_function_setting(self):
  import httpx2
  from openai import OpenAI
  requests=[]
  def respond(request):
   requests.append(json.loads(request.content))
   return httpx2.Response(200,json={'id':'session-test','status':'idle'})
  with OpenAI(api_key='synthetic-not-a-key',base_url='https://example.invalid',http_client=httpx2.Client(transport=httpx2.MockTransport(respond))) as client:
   client.beta.agents.sessions.update('session-test',agent=local_agent_options(self.r))
  self.assertIs(requests[0]['agent']['tools'][0]['async'],False)
 def test_repeated_pending_observation_never_submits_model_input(self):
  from types import SimpleNamespace
  from mini_codex_backend.agents import Agents
  runner=Agents('synthetic-not-a-key',Settings());self.addCleanup(runner.client.close)
  runner.api=Mock();self.s.runner=runner
  runner.api.retrieve.return_value.to_dict.return_value={'status':'requires_action','required_actions':[self.action()]}
  runner.api.turns.list.return_value=[SimpleNamespace(id=self.r.turn_id,subagent_id=None,status='in_progress')]
  runner.api.items.list.return_value=[]
  with patch.object(self.s,'watch_local'),patch.object(runner,'reconcile_steering'),patch.object(runner,'collect_progress'):
   for _ in range(5):runner.reconcile(self.s,self.r)
  self.assertEqual(len(self.r.local_actions),1);self.assertEqual(self.r.local_actions[0]['execution_count'],0)
  runner.api.events.create.assert_not_called();runner.api.stream.assert_not_called();runner.api.create.assert_not_called();runner.api.update.assert_not_called()
 def test_invalid_start_and_submission_conflict(self):
  for kwargs in ({'local_tools':'true'},{'local_tools':True},{'local_tools':True,'snapshot_id':self.snap['id'],'coding_task':True}):
   with self.assertRaises(RequestError):self.s.start(self.cid,'x',str(uuid4()),**kwargs)
  with self.assertRaises(RequestError):self.s.start(self.cid,self.r.prompt,self.r.request_id,snapshot_id=self.snap['id'],local_tools=False)
 def test_pending_has_frozen_policy_target_and_unknown_origin(self):
  a=self.capture();self.assertEqual(a['state'],'pending');self.assertEqual(a['policy'],'ask');self.assertEqual(a['origin'],{'kind':'unknown'})
  self.assertEqual(a['policy_version'],POLICY);self.assertEqual(a['execution_count'],0);self.assertEqual(a['target_hash'],digest(self.data()['entries']))
 def test_duplicate_and_changed_args(self):
  a=self.capture();self.capture();self.assertEqual(len(self.r.local_actions),1)
  self.capture(arguments={'snapshot_id':'other','profile_id':PROFILE});self.assertEqual(self.r.local_actions[0]['state'],'blocked')
 def test_invalid_function_and_model_approval_flag_blocked(self):
  self.capture(name='shell');self.assertEqual(self.r.local_actions[0]['policy'],'deny')
  self.s.capture_actions(self.r,[self.action(call_id='another',arguments={'approved':True})]);self.assertEqual(self.r.local_actions[-1]['state'],'blocked')
 def test_cross_turn_ignored(self):self.capture_actions_wrong_turn()
 def capture_actions_wrong_turn(self):
  self.s.capture_actions(self.r,[self.action(turn_id='other')]);self.assertEqual(self.r.local_actions,[])
 def test_three_calls_then_blocked(self):
  for n in range(4):self.capture(call_id=f'call-{n}')
  self.assertEqual([a['state'] for a in self.r.local_actions],['pending']*3+['blocked'])
 def test_storage_failure_has_no_action_or_execution(self):
  with patch.object(self.s.store,'save',side_effect=sqlite3.OperationalError('test')):
   with self.assertRaises(sqlite3.Error):self.capture()
  self.assertEqual(self.r.local_actions,[]);self.assertEqual(self.r.budget['approval_deadlines'],{})
 def test_denial_does_not_execute_and_duplicate_decision_is_idempotent(self):
  a=self.capture()
  with patch('mini_codex_backend.local_tools.Thread') as thread:
   self.s.decide_local(self.r.id,a['id'],'deny',1);self.s.decide_local(self.r.id,a['id'],'deny',1)
   self.assertEqual(thread.call_count,1)
  self.assertEqual(self.r.local_actions[0]['execution_count'],0)
  with self.assertRaises(RequestError):self.s.decide_local(self.r.id,a['id'],'approve',1)
 def test_multiple_calls_require_ordered_decisions(self):
  self.capture();a=self.capture(call_id='second')
  with self.assertRaises(RequestError):self.s.decide_local(self.r.id,a['id'],'approve',1)
  self.assertEqual(self.r.local_actions[1]['execution_count'],0)
 def test_busy_and_wrong_revision(self):
  a=self.capture();self.s.local_busy='other'
  for revision in (1,2):
   with self.assertRaises(RequestError):self.s.decide_local(self.r.id,a['id'],'approve',revision)
  self.assertEqual(self.r.local_actions[0]['state'],'pending')
 def test_expiry_and_late_approval(self):
  a=self.capture();self.s.put_action(self.r,a['id'],expires_at=time.time()-1)
  with self.assertRaises(RequestError):self.s.decide_local(self.r.id,a['id'],'approve',1)
  self.assertEqual(self.r.local_actions[0]['state'],'expired')
 def approve_without_thread(self):
  a=self.capture()
  with patch('mini_codex_backend.local_tools.Thread'):self.s.decide_local(self.r.id,a['id'],'approve',1)
  return a
 def test_source_changed_after_approval_no_process(self):
  a=self.approve_without_thread();(self.root/'tests/test_demo.py').write_text('changed')
  with patch.object(self.s,'run_local_process') as proc:self.s.execute_local(self.r,a['id']);proc.assert_not_called()
  self.assertEqual(self.r.local_actions[0]['state'],'blocked')
 def test_missing_remote_and_lookup_failure_do_not_execute(self):
  a=self.approve_without_thread()
  with patch.object(self.s,'matching_pending',return_value=False),patch.object(self.s,'run_local_process') as proc:self.s.execute_local(self.r,a['id']);proc.assert_not_called()
  self.assertEqual(self.r.local_actions[0]['state'],'blocked')
 def test_lookup_failure_requires_fresh_decision(self):
  a=self.approve_without_thread()
  with patch.object(self.s,'matching_pending',side_effect=RuntimeError()):self.s.execute_local(self.r,a['id'])
  row=self.r.local_actions[0];self.assertEqual(row['state'],'pending');self.assertEqual(row['revision'],2);self.assertIsNone(row['decision'])
 def test_policy_version_change_blocks(self):
  a=self.approve_without_thread();self.s.put_action(self.r,a['id'],policy_version='old')
  with patch.object(self.s,'run_local_process') as proc:self.s.execute_local(self.r,a['id']);proc.assert_not_called()
 def test_cancel_blocks_late_approval(self):
  a=self.capture();self.s.update(self.r,cancel_requested=True);self.r.stop.set()
  with self.assertRaises(RequestError):self.s.decide_local(self.r.id,a['id'],'approve',1)
  self.assertEqual(self.r.local_actions[0]['state'],'cancelled')
 def test_real_subprocess_and_source_preserved(self):
  data=self.data();before=(self.root/'tests/test_demo.py').read_bytes();result=self.s.run_local_process(self.r,data)
  self.assertEqual(result['tests'],'passed');self.assertEqual(result['counts']['tests_run'],1);self.assertEqual((self.root/'tests/test_demo.py').read_bytes(),before)
 def run_text(self,text,**kwargs):
  data=self.data();data['bodies']['tests/test_demo.py']=base64.b64encode(text.encode()).decode();return self.s.run_local_process(self.r,data,**kwargs)
 def test_start_failure_does_not_count_as_process_start(self):
  a=self.approve_without_thread()
  with patch('mini_codex_backend.local_tools.subprocess.Popen',side_effect=OSError('synthetic')):self.s.execute_local(self.r,a['id'])
  row=self.r.local_actions[0];self.assertEqual(row['state'],'failed');self.assertEqual(row['execution_count'],0);self.assertEqual(row['result']['error'],'localStartFailed')
 def test_result_conflict_during_execution_remains_unknown(self):
  a=self.approve_without_thread()
  def proc(*args,**kwargs):
   self.s.put_action(self.r,a['id'],state='blocked',error='localConflict')
   return {'execution_state':'completed','tests':'passed'}
  with patch.object(self.s,'run_local_process',side_effect=proc):self.s.execute_local(self.r,a['id'])
  self.assertEqual(self.r.local_actions[0]['state'],'execution_unknown');self.assertEqual(self.r.local_actions[0]['delivery'],'not_sent')
 def test_failed_tests_are_actual_completed_execution(self):
  result=self.run_text(PASS.replace('2+3,5','2+3,6'));self.assertEqual(result['execution_state'],'completed');self.assertEqual(result['tests'],'failed');self.assertEqual(result['exit_code'],1)
 def test_zero_and_skipped_are_not_passed(self):
  self.assertEqual(self.run_text('')['tests'],'not_run')
  self.assertEqual(self.run_text(PASS.replace(' def test_sum',' @unittest.skip("demo")\n def test_sum'))['tests'],'not_run')
 def test_credentials_not_inherited(self):
  with patch.dict(os.environ,{'OPENAI_API_KEY':'synthetic-not-a-key','CUSTOM_SECRET':'synthetic'}):
   result=self.run_text('import unittest,os\nclass Demo(unittest.TestCase):\n def test_env(self): self.assertNotIn("OPENAI_API_KEY",os.environ);self.assertNotIn("CUSTOM_SECRET",os.environ)\n')
  self.assertEqual(result['tests'],'passed')
 def test_timeout_and_output_limit(self):
  result=self.run_text('import time\ntime.sleep(5)\n',timeout=.2);self.assertEqual(result['execution_state'],'failed');self.assertEqual(result['tests'],'unknown')
  result=self.run_text('print("x"*300000)\n'+PASS);self.assertEqual(len(result['output'].encode()),LIMIT);self.assertTrue(result['truncated']);self.assertEqual(result['tests'],'passed')
 def test_cancelled_before_spawn_never_starts_process(self):
  self.r.stop.set()
  with patch('mini_codex_backend.local_tools.subprocess.Popen',side_effect=AssertionError('cancelled process must not spawn')) as proc:
   result=self.s.run_local_process(self.r,self.data());proc.assert_not_called()
  self.assertEqual(result['execution_state'],'cancelled');self.assertEqual(result['tests'],'unknown')
 def test_expiry_during_copy_never_spawns(self):
  from contextlib import ExitStack
  a=self.approve_without_thread();self.s.update(self.r,budget=None);deadline=time.time()+1000;self.s.put_action(self.r,a['id'],expires_at=deadline)
  real_write=Path.write_bytes
  with ExitStack() as stack:
   def write_and_expire(path,content):
    result=real_write(path,content)
    stack.enter_context(patch('mini_codex_backend.local_tools.time.time',return_value=deadline+1))
    return result
   stack.enter_context(patch.object(Path,'write_bytes',write_and_expire))
   proc=stack.enter_context(patch('mini_codex_backend.local_tools.subprocess.Popen',side_effect=AssertionError('expired approval must not spawn')))
   self.s.execute_local(self.r,a['id']);proc.assert_not_called()
  row=self.r.local_actions[0];self.assertEqual(row['state'],'expired');self.assertEqual(row['error'],'localExpired');self.assertEqual(row['execution_count'],0)
 def test_closed_output_still_obeys_timeout(self):
  started=time.monotonic()
  result=self.run_text('import os,time\nos.close(1);os.close(2);time.sleep(1)\n',timeout=.2)
  self.assertEqual(result['execution_state'],'failed');self.assertLess(time.monotonic()-started,.9)
 def test_closed_output_can_finish_within_deadline(self):
  result=self.run_text('import os,time\nos.close(1);os.close(2);time.sleep(.15)\n'+PASS,timeout=2)
  self.assertEqual(result['execution_state'],'completed');self.assertNotEqual(result['tests'],'passed')
 def test_foreign_session_binding_does_not_match_pending(self):
  a=self.capture();self.s.update(self.r,session_id='another-session')
  self.assertFalse(self.s.matching_pending(self.r,a))
 def test_timeout_signals_group_once(self):
  import signal
  real=os.killpg
  with patch('mini_codex_backend.local_tools.os.killpg',wraps=real) as kill:
   result=self.run_text('import time\ntime.sleep(5)\n',timeout=.2)
  self.assertEqual(result['execution_state'],'failed');self.assertEqual(kill.call_count,1)
  self.assertEqual(kill.call_args.args[1],signal.SIGKILL)
 def test_stop_kills_process(self):
  self.r.stop.set();result=self.run_text('import time\ntime.sleep(5)\n');self.assertEqual(result['execution_state'],'cancelled')
 def test_full_approve_and_result_delivery_fixture(self):
  a=self.approve_without_thread();self.s.execute_local(self.r,a['id']);a=self.r.local_actions[0]
  self.assertEqual(a['execution_count'],1);self.assertEqual(a['delivery'],'confirmed');self.assertEqual(a['result']['tests'],'passed')
  self.s.deliver_local(self.r,a['id']);self.assertEqual(self.r.local_actions[0]['execution_count'],1)
 def test_result_delivery_lost_response_does_not_rerun(self):
  a=self.capture();self.s.put_action(self.r,a['id'],state='denied',decision='deny')
  self.s.runner=Mock();self.s.runner.api.events.create.side_effect=RuntimeError('lost')
  with patch.object(self.s,'matching_pending',return_value=True),patch.object(self.s,'run_local_process') as proc:self.s.deliver_local(self.r,a['id']);proc.assert_not_called()
  self.assertEqual(self.r.local_actions[0]['delivery'],'unknown')
  with patch.object(self.s,'matching_pending',return_value=False):self.s.deliver_local(self.r,a['id'])
  self.assertEqual(self.r.local_actions[0]['delivery'],'unknown')
 def test_restart_never_replays_execution(self):
  a=self.capture();self.s.put_action(self.r,a['id'],state='executing',execution_count=1,delivery='sending')
  other=Service(Settings(),store=Store(Path(self.tmp.name)/'db'));self.addCleanup(other.store.close)
  row=other.get_run(self.r.id).local_actions[0];self.assertEqual(row['state'],'execution_unknown');self.assertEqual(row['delivery'],'unknown');self.assertEqual(row['execution_count'],1)
 def test_restart_approved_requires_reapproval(self):
  a=self.approve_without_thread();other=Service(Settings(),store=Store(Path(self.tmp.name)/'db'));self.addCleanup(other.store.close)
  row=other.get_run(self.r.id).local_actions[0];self.assertEqual(row['state'],'pending');self.assertEqual(row['revision'],2)

if __name__=='__main__':unittest.main()

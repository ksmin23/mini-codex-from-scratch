import json,tempfile,time,unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock,patch
from uuid import uuid4
from mini_codex_backend.config import Settings,load_settings,ConfigError
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store

class BudgetTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.settings=Settings();self.s=Service(self.settings,store=Store(self.tmp.name));self.addCleanup(self.s.store.close)
  self.cid=self.s.create()['id']
 def run_row(self,service=None,cid=None):
  service=service or self.s
  with patch('mini_codex_backend.service.Thread'):
   data=service.start(cid or self.cid,'test',str(uuid4()))
  return service.get_run(data['id'])
 def test_defaults_and_policy_snapshot(self):
  r=self.run_row();self.assertEqual(r.budget['limits']['approval_wait_timeout_seconds'],120)
  self.s.settings=replace(self.settings,budget_run_timeout_seconds=5)
  self.assertEqual(r.budget['limits']['run_timeout_seconds'],600)
 def test_config_validation(self):
  path=Path(self.tmp.name)/'config.toml'
  for text in ['enabled="yes"','run_timeout_seconds=true','run_token_limit=0','secret=1','session_spend_limit_cents=-1']:
   path.write_text('[mini_codex.budget]\n'+text)
   with self.assertRaises(ConfigError):load_settings(path,env={})
  path.write_text('[mini_codex.budget]\nenabled=false\nrun_timeout_seconds=5\n')
  cfg=load_settings(path,env={});self.assertFalse(cfg.budget_enabled);self.assertEqual(cfg.budget_run_timeout_seconds,5)
 def test_expired_run_stops_without_remote_lookup(self):
  r=self.run_row();self.s.set_budget(r,deadline_at=time.time()-1)
  self.s.enforce_budget(r);self.assertTrue(r.cancel_requested);self.assertTrue(r.stop.is_set());self.assertEqual(r.budget['reason'],'budgetRunTime')
 def test_restart_retains_deadline_and_blocks_expired_run(self):
  r=self.run_row();self.s.set_budget(r,deadline_at=time.time()-1)
  other=Service(self.settings,store=Store(self.tmp.name));self.addCleanup(other.store.close)
  other.restore();row=other.get_run(r.id);self.assertTrue(row.cancel_requested);self.assertEqual(row.budget['reason'],'budgetRunTime')
 def test_unknown_usage_is_not_zero(self):
  r=self.run_row();self.s.observe_budget(r,{'spend_control':{'limit':100,'consumed':None},'usage':None},None)
  self.assertIsNone(r.budget['run_tokens']);self.assertIsNone(r.budget['session_tokens']);self.assertIsNone(r.budget['consumed_cents'])
 def test_cached_tokens_not_double_counted(self):
  r=self.run_row();self.s.observe_budget(r,{'usage':{'total_tokens':50,'input_tokens_details':{'cached_tokens':40}}},{'total_tokens':50})
  self.assertEqual(r.budget['run_tokens'],50);self.assertEqual(r.budget['session_tokens'],50)
 def test_observed_token_limit_stops_run(self):
  r=self.run_row();self.s.observe_budget(r,{}, {'total_tokens':160000});self.assertEqual(r.budget['reason'],'budgetRunTokens');self.assertTrue(r.cancel_requested)
 def test_observed_spend_and_remote_budget_pause_stop(self):
  for data in [{'spend_control':{'limit':100,'consumed':100}},{'status':'budget_reached'}]:
   service=Service(self.settings);self.addCleanup(service.store.close);cid=service.create()['id'];r=self.run_row(service,cid)
   service.observe_budget(r,data,None);self.assertEqual(r.budget['reason'],'budgetSessionSpend')
 def test_input_reservation_is_idempotent_and_persisted(self):
  r=self.run_row();self.s.update(r,session_id='s');self.s.reserve_budget_input(r,'key');self.s.reserve_budget_input(r,'key')
  other=Service(self.settings,store=Store(self.tmp.name));self.addCleanup(other.store.close)
  self.assertEqual(other.get_run(r.id).budget['input_keys'],['key'])
 def test_session_input_cap_does_not_create_replacement_session(self):
  r=self.run_row();self.s.update(r,session_id='s');self.s.set_budget(r,session_policy={'spend_limit_cents':100,'token_limit':240000,'max_inputs':1})
  self.s.reserve_budget_input(r,'first')
  with self.assertRaises(RequestError):self.s.reserve_budget_input(r,'second')
  self.assertEqual(r.budget['input_keys'],['first']);self.assertEqual(r.session_id,'s');self.assertTrue(r.cancel_requested)
 def test_storage_failure_prevents_input_reservation(self):
  import sqlite3
  r=self.run_row()
  with patch.object(self.s.store,'save',side_effect=sqlite3.OperationalError('synthetic')):
   with self.assertRaises(sqlite3.Error):self.s.reserve_budget_input(r,'key')
  self.assertEqual(r.budget['input_keys'],[])
 def test_legacy_run_is_not_claimed_protected(self):
  r=self.run_row();self.s.update(r,budget=None);self.assertIsNone(self.s.snapshot(self.cid)['runs'][0]['budget'])
 def test_deadline_survives_remote_observation_failure(self):
  r=self.run_row();self.s.set_budget(r,deadline_at=time.time()-1);self.s.runner=Mock();self.s.runner.api.retrieve.side_effect=TimeoutError()
  self.s.enforce_budget(r);self.assertTrue(r.cancel_requested);self.assertEqual(r.budget['reason'],'budgetRunTime')
 def test_stop_reason_is_not_erased_by_remote_status(self):
  r=self.run_row();self.s.set_budget(r,deadline_at=time.time()-1);self.s.enforce_budget(r)
  self.s.update(r,status='completed',error=None);self.assertEqual(r.budget['reason'],'budgetRunTime')

 def pending(self,r):
  from datetime import datetime,timezone
  action={'id':'approval','state':'pending','created_at':datetime.now(timezone.utc).isoformat(),'expires_at':time.time()+600,'revision':1,'decision':None,'policy':'ask','delivery':'not_sent','execution_count':0}
  self.s.update(r,local_actions=[action],status='waiting_action');self.s.budget_waiting(r,action);return action
 def test_wait_expiry_blocks_late_approval_without_process(self):
  r=self.run_row();self.pending(r);self.s.set_budget(r,approval_deadlines={'approval':time.time()-1})
  with patch('mini_codex_backend.local_tools.Thread')as thread:
   with self.assertRaises(RequestError):self.s.decide_local(r.id,'approval','approve',1)
   thread.assert_not_called()
  self.assertEqual(r.budget['reason'],'budgetApprovalTime');self.assertEqual(r.local_actions[0]['execution_count'],0)
 def test_wait_monotonic_deadline_survives_wall_clock_reversal(self):
  r=self.run_row();self.pending(r);deadline=self.s.budget_approval_clocks[(r.id,'approval')]
  with patch('mini_codex_backend.budgets.time.time',return_value=r.budget['started_at']-9999),patch('mini_codex_backend.budgets.time.monotonic',return_value=deadline+1):self.s.enforce_budget(r)
  self.assertEqual(r.budget['reason'],'budgetApprovalTime')
 def test_timer_still_stops_when_read_worker_is_stuck(self):
  r=self.run_row();self.s.update(r,session_id='s');self.s.runner=Mock();self.s.budget_workers.add(r.id);self.s.set_budget(r,deadline_at=time.time()-1)
  self.s.budget_tick();self.assertTrue(r.cancel_requested);self.assertEqual(r.budget['reason'],'budgetRunTime')
 def test_pending_restart_does_not_extend_wait_deadline(self):
  r=self.run_row();self.pending(r);before=r.budget['approval_deadlines']['approval']
  other=Service(self.settings,store=Store(self.tmp.name));self.addCleanup(other.store.close)
  self.assertEqual(other.get_run(r.id).budget['approval_deadlines']['approval'],before)
 def test_storage_failure_still_requests_best_effort_remote_stop(self):
  import sqlite3
  r=self.run_row();self.s.update(r,session_id='s',turn_id='t');self.s.runner=Mock();self.s.runner.api.retrieve.side_effect=TimeoutError();self.s.runner.send_cancel.return_value=True
  with patch.object(self.s.store,'save',side_effect=sqlite3.OperationalError('synthetic')):
   with self.assertRaises(sqlite3.Error):self.s.request_budget_stop(r,'budgetRunTime')
   self.assertTrue(r.stop.is_set());self.s.poll_budget(r)
  self.s.runner.send_cancel.assert_called_once_with(r);self.s.runner.api.create.assert_not_called();self.s.runner.api.stream.assert_not_called()
 def test_confirmed_cancel_receipt_survives_later_missing_active_turn(self):
  r=self.run_row();self.s.update(r,session_id='s',turn_id='t');self.s.runner=Mock()
  self.s.runner.api.retrieve.side_effect=TimeoutError();self.s.request_budget_stop(r,'budgetRunTime')
  self.s.runner.send_cancel.return_value=True;self.s.poll_budget(r)
  self.assertEqual(r.budget['cancel_state'],'request_accepted')
  self.s.runner.send_cancel.return_value=False;self.s.poll_budget(r)
  self.assertEqual(r.budget['cancel_state'],'request_accepted')
  self.assertNotIn(r.status,{'completed','cancelled'})
 def test_confirmed_cancel_receipt_survives_reconciliation_failure(self):
  r=self.run_row();self.s.update(r,session_id='s',turn_id='t');self.s.runner=Mock()
  self.s.runner.api.retrieve.side_effect=TimeoutError();self.s.request_budget_stop(r,'budgetRunTime')
  self.s.runner.send_cancel.return_value=True;self.s.runner.reconcile.side_effect=TimeoutError()
  self.s.poll_budget(r)
  self.assertEqual(r.budget['cancel_state'],'request_accepted')
  self.s.runner.send_cancel.side_effect=TimeoutError();self.s.poll_budget(r)
  self.assertEqual(r.budget['cancel_state'],'request_accepted')
 def test_unconfirmed_cancel_is_not_promoted_to_receipt(self):
  r=self.run_row();self.s.update(r,session_id='s',turn_id='t');self.s.runner=Mock()
  self.s.runner.api.retrieve.side_effect=TimeoutError();self.s.request_budget_stop(r,'budgetRunTime')
  self.s.runner.send_cancel.return_value=False;self.s.poll_budget(r)
  self.assertEqual(r.budget['cancel_state'],'unknown')
 def test_request_cannot_override_protection_policy(self):
  with self.assertRaises(RequestError):self.s.start(self.cid,'x',str(uuid4()),options={'budget_enabled':False})
 def test_observation_is_idempotent_and_never_reduces_high_water(self):
  r=self.run_row();self.s.observe_budget(r,{}, {'total_tokens':20});before=r.public()
  self.s.observe_budget(r,{}, {'total_tokens':20});self.assertEqual(before,r.public())
  self.s.observe_budget(r,{}, {'total_tokens':10});self.assertEqual(r.budget['run_tokens'],20)
 def test_session_stop_propagates_to_related_run(self):
  r=self.run_row();self.s.update(r,session_id='s',status='completed');self.s.set_budget(r,reason='budgetSessionSpend')
  another=self.run_row();self.s.update(another,session_id='s');self.s.enforce_budget(another)
  self.assertEqual(another.budget['reason'],'budgetSessionSpend');self.assertTrue(another.cancel_requested)
 def test_run_monotonic_deadline_survives_wall_clock_reversal(self):
  r=self.run_row();deadline=self.s.budget_clocks[r.id]
  with patch('mini_codex_backend.budgets.time.time',return_value=r.budget['started_at']-9999),patch('mini_codex_backend.budgets.time.monotonic',return_value=deadline+1):self.s.enforce_budget(r)
  self.assertEqual(r.budget['reason'],'budgetRunTime')
 def test_failed_observer_thread_start_does_not_disable_timer(self):
  r=self.run_row();self.s.update(r,session_id='s');self.s.runner=Mock()
  with patch('mini_codex_backend.budgets.Thread')as thread:
   thread.return_value.start.side_effect=RuntimeError('synthetic resource limit');self.s.budget_tick()
  self.assertNotIn(r.id,self.s.budget_workers)
  self.s.set_budget(r,deadline_at=time.time()-1);self.s.budget_tick();self.assertEqual(r.budget['reason'],'budgetRunTime')
 def test_raced_steering_turn_inherits_original_monotonic_deadline(self):
  r=self.run_row();self.s.update(r,session_id='s',turn_id='t',status='running')
  with patch('mini_codex_backend.steering.Thread'):m=self.s.steer(self.cid,r.id,'more',str(uuid4()),'s','t')
  self.s.update(r,status='completed')
  with patch.object(self.s,'recheck'):self.s.link_steering(r,m,{'id':'item','turn_id':'new-turn'})
  derived=self.s.get_run(m['actual_run_id']);self.assertNotEqual(derived.id,r.id)
  self.assertLessEqual(self.s.budget_clocks[derived.id],self.s.budget_clocks[r.id]);self.assertEqual(derived.budget['deadline_at'],r.budget['deadline_at'])

class BudgetAdapterTests(unittest.TestCase):
 def setUp(self):
  from mini_codex_backend.agents import Agents
  from unittest.mock import MagicMock
  self.a=object.__new__(Agents);self.a.settings=Settings();self.a.api=MagicMock()
  self.s=Service(Settings(),runner=self.a);self.addCleanup(self.s.store.close);self.cid=self.s.create()['id']
  self.remote={'id':'s','status':'idle','agent':{'model':'gpt-6-astra','reasoning':{'effort':None},'service_tier':'auto','compaction':{'async':True}},'spend_control':{'limit':100,'consumed':None}}
  self.a.api.retrieve.return_value.to_dict.side_effect=lambda:self.remote
  def events(tid):
   event=Mock();event.to_dict.return_value={'session_id':'s','turn_id':tid,'event_id':tid,'type':'agent.session.turn.completed'};return [event]
  self.a.api.create.return_value.__enter__.return_value=events('t1');self.a.api.stream.return_value.__enter__.return_value=events('t2');self.a.api.turns.list.return_value=[]
  self.a.recover=lambda *args:'completed';self.a.collect_progress=lambda *args:None;self.a.reconcile_steering=lambda *args:None
 def start(self):
  with patch('mini_codex_backend.service.Thread'):r=self.s.start(self.cid,'test',str(uuid4()))
  run=self.s.get_run(r['id']);self.a.run(self.s,run);return run
 def test_new_create_carries_limit_and_followup_reuses_confirmed_session(self):
  r1=self.start();self.assertEqual(r1.status,'completed');self.assertEqual(self.a.api.create.call_args.kwargs['spend_control'],{'limit':100});self.assertEqual(r1.budget['confirmation'],'confirmed')
  r2=self.start();self.assertEqual(r2.status,'completed');self.assertEqual(self.a.api.create.call_count,1);self.assertEqual(self.a.api.stream.call_count,1)
  self.assertEqual(r2.budget['input_keys'],[r2.id])
 def test_legacy_session_blocks_new_input_before_api_writes(self):
  r1=self.start();self.s.update(r1,budget=None);self.a.api.reset_mock()
  r2=self.start();self.assertEqual(r2.budget['reason'],'budgetNewSession');self.assertEqual(r2.status,'failed');self.a.api.create.assert_not_called();self.a.api.stream.assert_not_called();self.a.api.update.assert_not_called()
 def test_changed_remote_limit_never_sends_followup(self):
  self.start();self.remote['spend_control']['limit']=None;self.a.api.reset_mock()
  r=self.start();self.assertEqual(r.budget['reason'],'budgetUnconfirmed');self.a.api.stream.assert_not_called();self.assertEqual(r.budget['input_keys'],[])
 def test_initial_stream_mismatch_requests_stop_and_does_not_retry(self):
  self.remote['spend_control']['limit']=None;r=self.start();self.assertTrue(r.cancel_requested);self.assertEqual(r.budget['reason'],'budgetUnconfirmed');self.assertEqual(self.a.api.create.call_count,1);self.a.api.stream.assert_not_called()
 def test_disabled_budget_does_not_remove_existing_remote_limit(self):
  self.s.settings=replace(Settings(),budget_enabled=False);r=self.start();self.assertIsNone(r.budget);self.assertNotIn('spend_control',self.a.api.create.call_args.kwargs)

 def test_policy_change_requires_new_chat_before_writes(self):
  self.start();self.s.settings=replace(Settings(),budget_session_spend_limit_cents=200);self.a.api.reset_mock()
  r=self.start();self.assertEqual(r.budget['reason'],'budgetPolicyChanged');self.a.api.create.assert_not_called();self.a.api.stream.assert_not_called()
 def test_input_cap_cannot_be_bypassed_by_automatic_new_session(self):
  self.s.settings=replace(Settings(),budget_max_session_inputs=1);self.start();self.a.api.reset_mock()
  r=self.start();self.assertEqual(r.budget['reason'],'budgetInputs');self.a.api.create.assert_not_called();self.a.api.stream.assert_not_called()
 def test_poll_confirms_after_initial_session_lookup_failure(self):
  r=self.start();self.s.update(r,status='running');self.s.set_budget(r,confirmation='unconfirmed');self.a.api.turns.retrieve.return_value.to_dict.return_value={'usage':None}
  self.s.poll_budget(r);self.assertEqual(r.budget['confirmation'],'confirmed');self.assertFalse(r.cancel_requested)
 def test_rejected_spend_setting_is_reported_without_raw_body(self):
  import httpx2
  from openai import BadRequestError
  response=httpx2.Response(400,request=httpx2.Request('POST','https://example.invalid'))
  self.a.api.create.side_effect=BadRequestError('do not expose raw value',response=response,body={'param':'spend_control.limit'})
  r=self.start();self.assertEqual(r.error,'budgetUnconfirmed');self.assertEqual(r.budget['input_keys'],[r.id]);self.assertNotIn('raw value',str(r.public()))

class HostedBudgetTests(unittest.TestCase):
 def test_idle_hosted_creation_confirms_limit_before_any_input(self):
  from test_snapshot_hosted import SnapshotTests
  example=SnapshotTests();example.setUp();self.addCleanup(example.doCleanups)
  a,_,_=example.agent();example.s.runner=a;run=example.start()
  a.snapshot_input(example.s,run,[])
  self.assertEqual(a.api.create.call_args.kwargs['spend_control'],{'limit':100});self.assertEqual(run.budget['confirmation'],'confirmed');self.assertEqual(run.budget['input_keys'],[]);a.api.stream.assert_not_called()
 def test_idle_hosted_mismatch_stops_before_input(self):
  from test_snapshot_hosted import SnapshotTests,Row
  from mini_codex_backend.budgets import BudgetError
  example=SnapshotTests();example.setUp();self.addCleanup(example.doCleanups)
  a,_,_=example.agent();example.s.runner=a;run=example.start();a.api.create.return_value=Row(id='sess-new',environment={'id':'env-new'},spend_control={'limit':None})
  with self.assertRaises(BudgetError):a.snapshot_input(example.s,run,[])
  self.assertEqual(run.budget['input_keys'],[]);a.api.stream.assert_not_called()

if __name__=='__main__':unittest.main()

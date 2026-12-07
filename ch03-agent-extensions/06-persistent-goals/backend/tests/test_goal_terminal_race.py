"""Regression for live G1 deadline/worker finality racing a late cancel lookup."""
import unittest
from types import SimpleNamespace
from threading import RLock,Event
from unittest.mock import Mock
from mini_codex_backend.agents import Agents
class GoalTerminalRace(unittest.TestCase):
 def setUp(self):
  self.r=SimpleNamespace(goal_id='goal',delegation=None,session_id='session',turn_id='turn',status='running',last_confirmed_status='running',error=None,local_tools=False,coding_task=None,skill=None,snapshot_id=None,stop=Event(),environment_type='none')
  self.s=SimpleNamespace(changed=RLock(),record_budget_cancel=Mock(),update=lambda run,**kw:[setattr(run,k,v)for k,v in kw.items()])
  self.a=object.__new__(Agents);self.a.send_cancel=Mock(return_value=True)
 def complete(self):self.s.update(self.r,status='completed',last_confirmed_status='completed',error=None)
 def test_cancel_late_unknown_does_not_replace_confirmed_goal_terminal(self):
  def recover(*a):self.complete();return 'unknown'
  self.a.recover=recover;self.a.cancel(self.s,self.r)
  self.assertEqual((self.r.status,self.r.last_confirmed_status,self.r.error),('completed','completed',None))
 def test_cancel_late_lookup_error_does_not_mark_completed_goal_unconfirmed(self):
  def recover(*a):self.complete();raise TimeoutError()
  self.a.recover=recover;self.a.cancel(self.s,self.r)
  self.assertEqual((self.r.status,self.r.error),('completed',None))
 def test_recovery_of_confirmed_goal_does_not_repeat_remote_cancel_or_lookup(self):
  self.complete();self.assertEqual(self.a.recover(self.s,self.r,set()),'completed');self.a.send_cancel.assert_not_called()

 def test_stale_reconcile_running_does_not_replace_concurrent_goal_completion(self):
  self.r.coding_task=None;self.r.skill=None;self.r.snapshot_id=None;self.r.submission_state='submitted';self.r.baseline_turn_ids=[];self.r.last_checked_at=None;self.r.text='final';self.r.mcp={};self.r.events=[]
  self.a.reconcile_steering=Mock();self.s.observe_budget=Mock();self.a.collect_progress=Mock()
  def retrieve(*a,**kw):self.complete();return SimpleNamespace(to_dict=lambda:{'status':'idle'})
  self.a.run_api=Mock(return_value=SimpleNamespace(retrieve=retrieve,turns=SimpleNamespace(list=lambda *a:[SimpleNamespace(id='turn',status='running',subagent_id=None)]),items=SimpleNamespace(list=lambda *a,**kw:[])))
  self.a.reconcile(self.s,self.r)
  self.assertEqual((self.r.status,self.r.last_confirmed_status),('completed','completed'))

 def test_pending_stop_precedes_creation_configuration_lookup(self):
  from threading import Event
  self.r.stop=Event();self.r.stop.set();self.a.confirm_created_settings=Mock()
  self.a.observe_created_session(self.s,self.r,{'id':'session'})
  self.a.send_cancel.assert_called_once_with(self.r);self.a.confirm_created_settings.assert_not_called()
 def test_unstopped_creation_still_requires_settings_confirmation(self):
  from threading import Event
  self.r.stop=Event();self.a.confirm_created_settings=Mock()
  self.a.observe_created_session(self.s,self.r,{'id':'session'})
  self.a.confirm_created_settings.assert_called_once_with(self.s,self.r,data={'id':'session'});self.a.send_cancel.assert_not_called()

 def test_confirmed_goal_can_still_collect_late_usage_on_recheck(self):
  from threading import Event
  self.complete();self.r.coding_task=None;self.r.skill=None;self.r.snapshot_id=None;self.r.submission_state='submitted';self.r.baseline_turn_ids=[];self.r.last_checked_at=None;self.r.text='final';self.r.mcp={};self.r.events=[];self.r.stop=Event();self.r.environment_type='none'
  self.a.reconcile_steering=Mock();self.s.observe_budget=Mock();self.a.collect_progress=Mock()
  api=SimpleNamespace(retrieve=lambda *a,**kw:SimpleNamespace(to_dict=lambda:{'status':'idle'}),turns=SimpleNamespace(list=lambda *a,**kw:[SimpleNamespace(id='turn',subagent_id=None,status='completed')]),items=SimpleNamespace(list=lambda *a,**kw:[]))
  self.a.run_api=Mock(return_value=api);self.a.reconcile(self.s,self.r)
  self.a.collect_progress.assert_called_once_with(self.s,self.r,[]);self.assertEqual(self.r.status,'completed')

 def stream_race(self,during_settings,event_kind='agent.session.turn.output_text.delta',epilogue=False):
  from unittest.mock import MagicMock
  from mini_codex_backend.service import Run
  r=Run('run','conversation','request','question',{'model':'test','model_reasoning_effort':None,'service_tier':'auto'},goal_id='goal')
  svc=SimpleNamespace(changed=RLock(),snapshot=Mock(return_value={'runs':[r.public()]}),check_budget_history=Mock(),goal_input=Mock(return_value=(None,[],{'type':'none'})),authorize_budget_input=Mock(),budget_create_options=Mock(return_value={}),observe_progress=Mock(),update=lambda run,**kw:[setattr(run,k,v)for k,v in kw.items()])
  def confirm():svc.update(r,status='completed',last_confirmed_status='completed',text='confirmed final',session_id='session',turn_id='turn')
  event={'type':event_kind,'event_id':'delta','session_id':'session','session':{'id':'session'},'turn_id':'turn','output_index':0,'content_index':0,'delta':'stale'}
  def stream():
   if epilogue:return
   if not during_settings:confirm()
   yield SimpleNamespace(to_dict=lambda:event)
  api=MagicMock();api.create.return_value.__enter__.return_value=stream();self.a.run_api=Mock(return_value=api)
  self.a.observe_created_session=Mock(side_effect=lambda *a,**kw:confirm() if during_settings else None)
  self.a.recover=Mock(return_value='unknown');self.a.reconcile_steering=Mock();self.a.collect_progress=Mock()
  if epilogue:self.a.collect_progress.side_effect=lambda *a:confirm()
  self.a.execute(svc,r)
  self.assertEqual((r.status,r.last_confirmed_status,r.text),('completed','completed','confirmed final'))
  if epilogue:self.a.recover.assert_called_once()
  else:self.a.recover.assert_not_called()
 def test_buffered_stream_delta_preserves_confirmed_goal_terminal(self):self.stream_race(False)
 def test_finality_rechecked_after_blocking_creation_settings_callback(self):self.stream_race(True)

 def test_requires_action_after_settings_cannot_demote_confirmed_goal(self):self.stream_race(True,event_kind='agent.session.requires_action')
 def test_late_progress_completion_wins_over_stale_unknown_epilogue(self):self.stream_race(False,epilogue=True)

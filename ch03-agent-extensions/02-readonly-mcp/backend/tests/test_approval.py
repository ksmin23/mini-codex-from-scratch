import unittest,tempfile
from pathlib import Path
from unittest.mock import Mock,patch
from mini_codex_backend.approval import ApprovalAgent,review_parameter_error
from mini_codex_backend.service import Run,Service
from mini_codex_backend.config import Settings
from mini_codex_backend.storage import Store

class ApprovalTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.store=Store(Path(self.tmp.name)/'db');self.addCleanup(self.store.close)
  # Isolate legacy hosted-review fixtures; enabled protection is tested in test_budgets.
  self.s=Service(Settings(budget_enabled=False),store=self.store);self.c=self.s.create()
  with patch('mini_codex_backend.service.Thread'):row=self.s.start(self.c['id'],'hello','request')
  self.r=self.s.get_run(row['id']);self.s.update(self.r,coding_task=True,approval_requested='auto_review',session_id='sess')
 def test_pending_confirmed_and_nonapplicable(self):
  self.assertEqual(self.r.public()['approval_state'],'pending');t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,review='auto_review',preflight=True)
  self.assertEqual(self.r.public()['approval_state'],'confirmed');self.assertEqual(self.r.approval_evidence['session_id'],'sess')
  other=Run('other','c','r','x',{});self.assertEqual(other.public()['approval_state'],'not_applicable')
 def test_confirmed_evidence_cannot_cross_session(self):
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,review='auto_review',preflight=True)
  self.s.update(self.r,session_id='different-session')
  self.assertEqual(self.r.public()['approval_state'],'unknown')
 def test_terminal_before_confirmation_and_legacy_missing(self):
  self.s.update(self.r,status='cancelled');self.assertEqual(self.r.public()['approval_state'],'unknown');self.assertEqual(self.r.public()['approval_reason'],'approvalEnded')
  old=Run('old','c','r','x',{},coding_task=None);self.assertEqual(old.public()['approval_state'],'unknown')
 def test_old_confirmed_value_is_preserved_without_inventing_timestamp(self):
  self.s.update(self.r,approval_confirmed='auto_review',status='completed');self.assertEqual(self.r.public()['approval_state'],'confirmed');self.assertIsNone(self.r.approval_evidence)
 def test_rejection_mismatch_and_lookup_failure_are_distinct(self):
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,reason='approvalRejected',failed=True);self.assertEqual(self.r.public()['approval_state'],'failed')
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,reason='approvalLookupFailed');self.assertEqual(self.r.public()['approval_state'],'unknown')
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,review='none',preflight=True);self.assertEqual(self.r.public()['approval_reason'],'approvalMismatch')
 def test_failed_lookup_never_erases_execution_evidence(self):
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,review='auto_review',preflight=True);saved=dict(self.r.approval_evidence)
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,reason='approvalLookupFailed');self.s.update(self.r,status='failed',error='snapshotExpired')
  self.assertEqual(self.r.public()['approval_state'],'confirmed');self.assertEqual(self.r.approval_evidence,saved);self.assertEqual(self.r.approval_check['state'],'unknown')
 def test_out_of_order_and_other_session_observations_are_ignored(self):
  old=self.s.begin_approval(self.r);new=self.s.begin_approval(self.r);self.s.finish_approval(self.r,new,review='auto_review',preflight=True)
  self.assertFalse(self.s.finish_approval(self.r,old,review='none',preflight=True));self.assertEqual(self.r.approval_confirmed,'auto_review')
  t=self.s.begin_approval(self.r);self.s.update(self.r,session_id='other');self.assertFalse(self.s.finish_approval(self.r,t,review='none'))
 def test_query_only_and_restart_persistence(self):
  a=ApprovalAgent();a.api=Mock();a.api.retrieve.return_value.to_dict.return_value={'review':'auto_review'};a.observe_approval(self.s,self.r)
  a.api.create.assert_not_called();a.api.update.assert_not_called();a.api.stream.assert_not_called()
  restored=Service(Settings(),store=self.store);r=restored.get_run(self.r.id);self.assertEqual(r.approval_check,self.r.approval_check);self.assertIsNone(r.approval_evidence)
 def test_restart_settles_interrupted_lookup_without_erasing_history(self):
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,review='auto_review',preflight=True);saved=dict(self.r.approval_evidence)
  self.s.begin_approval(self.r)
  restored=Service(Settings(),store=self.store);r=restored.get_run(self.r.id)
  self.assertEqual(r.approval_check['generation'],r.approval_generation);self.assertEqual(r.approval_check['state'],'unknown');self.assertEqual(r.approval_evidence,saved);self.assertEqual(r.public()['approval_state'],'confirmed')
 def test_lookup_errors_are_safe_and_read_only(self):
  a=ApprovalAgent();a.api=Mock();a.api.retrieve.side_effect=RuntimeError('secret-provider-body');a.observe_approval(self.s,self.r)
  self.assertNotIn('secret',str(self.r.public()));self.assertEqual(self.r.public()['approval_state'],'unknown');a.api.update.assert_not_called()
 def test_only_parameter_specific_definitive_rejection(self):
  from types import SimpleNamespace as N
  self.assertTrue(review_parameter_error(N(status_code=400,body={'param':'review'})))
  for code,body in [(503,{'param':'review'}),(409,{'param':'review'}),(400,{'param':'model'}),(403,{})]:self.assertFalse(review_parameter_error(N(status_code=code,body=body)))
 def test_other_run_token_cannot_be_reused(self):
  from mini_codex_backend.approval import ApprovalToken
  t=self.s.begin_approval(self.r)
  self.assertFalse(self.s.finish_approval(self.r,ApprovalToken('other',t.generation,t.session_id),review='auto_review',preflight=True))
  self.assertIsNone(self.r.approval_evidence)
 def test_turn_binding_preserves_confirmation_time(self):
  t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,review='auto_review',preflight=True);when=self.r.approval_evidence['checked_at']
  self.s.update(self.r,turn_id='turn');self.assertEqual(self.r.approval_evidence['turn_id'],'turn');self.assertEqual(self.r.approval_evidence['checked_at'],when)
 def test_policy_rejection_does_not_submit_or_leak_raw_body(self):
  from mini_codex_backend.agents import Agents
  from types import SimpleNamespace as N
  class Rejected(Exception):status_code=400;body={'param':'review','message':'sensitive provider error'}
  a=Agents.__new__(Agents);a.api=Mock();a.snapshot_input=Mock(return_value=('sess',[],{}));self.r.snapshot_id='snapshot';a.api.update.side_effect=Rejected()
  a.run(self.s,self.r)
  self.assertEqual(self.r.public()['approval_state'],'failed');self.assertEqual(self.r.error,'approvalRejected');self.assertEqual(self.r.submission_state,'prepared');a.api.stream.assert_not_called();self.assertNotIn('sensitive',str(self.r.public()))
 def test_model_error_is_not_policy_rejection(self):
  from mini_codex_backend.agents import Agents
  class Rejected(Exception):status_code=400;body={'param':'model'}
  a=Agents.__new__(Agents);a.api=Mock();a.snapshot_input=Mock(return_value=('sess',[],{}));self.r.snapshot_id='snapshot';a.api.update.side_effect=Rejected();a.run(self.s,self.r)
  self.assertEqual(self.r.error,'settingsFailed');self.assertNotEqual(self.r.public()['approval_state'],'failed');a.api.stream.assert_not_called()
 def test_current_mismatch_does_not_invent_execution_time_failure(self):
  self.s.update(self.r,status='completed');t=self.s.begin_approval(self.r);self.s.finish_approval(self.r,t,review='none')
  self.assertEqual(self.r.public()['approval_state'],'unknown');self.assertIsNone(self.r.approval_confirmed)

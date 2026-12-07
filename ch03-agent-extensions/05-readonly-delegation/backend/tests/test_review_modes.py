import json,tempfile,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import Mock,patch
from mini_codex_backend.config import Settings
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.agents import Agents

class ReviewModeTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);source=self.home/'source';source.mkdir();(source/'app.py').write_text('print("example")\n')
  # Isolate legacy hosted-review fixtures; enabled protection is tested in test_budgets.
  self.s=Service(Settings(budget_enabled=False),store=Store(self.home/'db'));self.addCleanup(self.s.store.close)
  p=self.s.project('Modes',str(source));rev=self.s.folder_review(p['id']);self.snap=self.s.confirm_snapshot(p['id'],rev['id'],['app.py'],str(uuid4()));self.cid=self.s.create(p['id'])['id']
 def start(self,mode,**kw):
  with patch('mini_codex_backend.service.Thread'):return self.s.get_run(self.s.start(self.cid,'test',kw.pop('key',str(uuid4())),snapshot_id=self.snap['id'],coding_task=True,review=mode,**kw)['id'])
 def test_each_mode_is_confirmed_only_when_matching(self):
  for mode in ('auto_review','none'):
   r=self.start(mode);self.s.update(r,session_id='sess-'+mode);t=self.s.begin_approval(r);self.s.finish_approval(r,t,review=mode,preflight=True)
   self.assertEqual(r.public()['approval_state'],'confirmed');self.assertEqual(r.approval_confirmed,mode)
   saved=dict(r.approval_evidence);self.s.update(r,status='completed');t=self.s.begin_approval(r);self.s.finish_approval(r,t,reason='approvalLookupFailed')
   self.assertEqual(r.approval_evidence,saved);self.assertEqual(r.public()['approval_state'],'confirmed')
  restored=Service(Settings(),store=self.s.store);self.assertEqual(restored.get_run(r.id).approval_requested,'none');self.assertEqual(restored.get_run(r.id).public()['approval_state'],'confirmed')
 def test_mismatches_block_input_in_both_directions(self):
  for mode,actual in [('auto_review','none'),('none','auto_review')]:
   r=self.start(mode);a=Agents.__new__(Agents);a.api=Mock();a.snapshot_input=Mock(return_value=('sess',[],{}));a.api.retrieve.return_value.to_dict.return_value={'status':'idle','review':actual};a.run(self.s,r)
   self.assertEqual(r.error,'approvalMismatch');self.assertEqual(r.public()['approval_state'],'failed');a.api.stream.assert_not_called();self.assertEqual(a.api.update.call_args.kwargs['review'],mode)
 def test_retry_pins_mode_and_changed_mode_conflicts(self):
  key=str(uuid4());r=self.start('none',key=key);self.assertIs(self.start('none',key=key),r)
  with self.assertRaises(RequestError) as e:self.start('auto_review',key=key)
  self.assertEqual(e.exception.status,409);self.assertEqual(len(self.s.runs),1)
 def test_invalid_mode_and_default_backward_compatibility(self):
  for mode in ('user','full_access','',False,{},[]):
   with self.assertRaises(RequestError):self.start(mode)
  r=self.start(None);self.assertEqual(r.approval_requested,'auto_review');self.assertIsNone(r.request_review)
 def test_noncoding_none_is_not_policy_confirmation(self):
  with patch('mini_codex_backend.service.Thread'):r=self.s.start(self.cid,'chat',str(uuid4()),review='none')
  self.assertEqual(r['approval_state'],'not_applicable');self.assertIsNone(r['approval_requested'])
 def test_none_query_uses_documented_missing_field_default(self):
  r=self.start('none');self.s.update(r,session_id='sess');a=Agents.__new__(Agents);a.api=Mock();a.api.retrieve.return_value.to_dict.return_value={'status':'idle'}
  self.assertEqual(a.observe_approval(self.s,r,preflight=True),'none');self.assertEqual(r.public()['approval_state'],'confirmed');a.api.create.assert_not_called();a.api.stream.assert_not_called()
 def test_harness_does_not_demand_a_different_review_mode(self):
  r=self.start('none');a=Agents.__new__(Agents);text=a.coding_input(r,'measurement')
  self.assertNotIn('Automatic review must remain enabled',text);self.assertIn('Do not change the session review mode',text)

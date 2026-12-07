"""Offline boundaries for the independent G1 verification envelope."""
import importlib.util,json,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location('g1_revalidation_guard',Path(__file__).resolve().parent/'support/goals/revalidate_live.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
class RevalidationGuard(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);old=v.LEDGER;v.LEDGER=Path(self.tmp.name)/'ledger.json';self.addCleanup(lambda:setattr(v,'LEDGER',old));v.current=None;self.calls=[]
  self.api=v.Guard(SimpleNamespace(create=lambda **kw:self.calls.append(kw),retrieve=lambda *a,**kw:self.calls.append(kw)))
 def rejects(self,fn):
  n=len(self.calls)
  with self.assertRaises(RuntimeError):fn()
  self.assertEqual(len(self.calls),n)
 def test_closed_envelope_never_replays(self):
  v.change(lambda d:d.update(closed=True));self.rejects(lambda:self.api.create(input=['q']))
 def test_session_attempts_reserved_before_io(self):
  for _ in range(3):self.api.create(input=['q'])
  self.rejects(lambda:self.api.create(input=['q']));self.assertEqual(json.loads(v.LEDGER.read_text())['sessions'],3)
 def test_observed_usage_blocks_input(self):
  v.change(lambda d:d['usage'].update({'run':300000}));self.rejects(lambda:self.api.create(input=['q']))
 def test_hard_deadline_blocks_reads(self):
  v.change(lambda d:d.update(started_at=time.time()-901));self.rejects(lambda:self.api.retrieve('session'))
 def test_normal_read_ceiling_and_cleanup_ceiling(self):
  v.change(lambda d:d.update(reads=90));self.rejects(lambda:self.api.retrieve('session'))
  v.change(lambda d:d.update(inputs_closed=True));self.api.retrieve('session')
  v.change(lambda d:d.update(reads=120));self.rejects(lambda:self.api.retrieve('session'))

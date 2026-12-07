"""No network: the verification envelope must reject replay and excess input."""
import importlib.util,json,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location('goal_live_guard',Path(__file__).resolve().parent/'support/goals/serve_live.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
class GoalGuard(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.old=v.LEDGER;v.LEDGER=Path(self.tmp.name)/'ledger.json';self.addCleanup(lambda:setattr(v,'LEDGER',self.old));v.current=None;self.calls=[]
  self.api=v.Guard(SimpleNamespace(create=lambda **kw:self.calls.append(kw),retrieve=lambda *a,**kw:None))
 def test_closed_ledger_never_replays(self):
  v.change(lambda d:d.update(closed=True))
  with self.assertRaises(RuntimeError):self.api.create(input=['q'])
  self.assertFalse(self.calls)
 def test_input_attempts_reserved_even_on_failure(self):
  for _ in range(2):self.api.create(input=['q'])
  with self.assertRaises(RuntimeError):self.api.create(input=['q'])
  d=json.loads(v.LEDGER.read_text());self.assertEqual(d['sessions'],2);self.assertEqual(d['inputs'],2)
 def test_late_usage_blocks_paid_input(self):
  v.change(lambda d:d['usage'].update({'one':50488,'two':186904}))
  with self.assertRaises(RuntimeError):self.api.create(input=['q'])
  self.assertFalse(self.calls)
 def test_hard_deadline_blocks_reads(self):
  v.change(lambda d:d.update(started_at=time.time()-601))
  with self.assertRaises(RuntimeError):self.api.retrieve('s')

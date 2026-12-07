"""Concurrent server/cleanup reservations cannot overwrite counts or closed state."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('phase_ledger_test',ROOT/'backend/tests/support/goals/phase_ledger.py')
ledger=importlib.util.module_from_spec(spec);spec.loader.exec_module(ledger)
@unittest.skipUnless(os.name=='posix','macOS/POSIX validation tools')
class LedgerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'ledger.json';self.cap={'seconds':600}
 def test_separate_process_writers_preserve_every_count_and_closed_state(self):
  ledger.change(self.path,self.cap,lambda d:d.update(closed=True))
  script="""import sys
sys.path.insert(0,sys.argv[1])
from phase_ledger import change
for n in range(25):
 def add(d):
  d['reads']+=1;d['calls'].append({'worker':sys.argv[3],'n':n})
 change(sys.argv[2],{'seconds':600},add)
"""
  children=[subprocess.Popen([sys.executable,'-c',script,str(ROOT/'backend/tests/support/goals'),str(self.path),str(i)],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for i in range(4)]
  for child in children:
   _,err=child.communicate(timeout=20);self.assertEqual(child.returncode,0,err.decode())
  d=json.loads(self.path.read_text());self.assertEqual(d['reads'],100);self.assertEqual(len(d['calls']),100);self.assertTrue(d['closed'])
 def test_callback_failure_does_not_overwrite_or_leave_temporary_file(self):
  ledger.change(self.path,self.cap,lambda d:None);before=self.path.read_bytes()
  def fail(d):d.update(closed=True);raise ValueError()
  with self.assertRaises(ValueError):ledger.change(self.path,self.cap,fail)
  self.assertEqual(self.path.read_bytes(),before);self.assertEqual(list(self.path.parent.glob('.ledger-*.tmp')),[])
 def test_cleanup_is_claimed_once_before_remote_io(self):
  ledger.change(self.path,self.cap,lambda d:d.update(started_at=100))
  ledger.claim_cleanup(self.path,self.cap,101)
  with self.assertRaises(RuntimeError):ledger.claim_cleanup(self.path,self.cap,102)
  d=json.loads(self.path.read_text());self.assertTrue(d['inputs_closed']);self.assertEqual(d['cleanup_probe_claimed_at'],101)
 def test_deadline_and_closed_claims_refused(self):
  ledger.change(self.path,self.cap,lambda d:d.update(started_at=100))
  with self.assertRaises(RuntimeError):ledger.claim_cleanup(self.path,self.cap,680)
  ledger.change(self.path,self.cap,lambda d:d.update(closed=True))
  with self.assertRaises(RuntimeError):ledger.claim_cleanup(self.path,self.cap,101)

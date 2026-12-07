"""A shorter retry envelope must close by its own deadline, not the first run's."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('phase_envelope',Path(__file__).resolve().parent/'support/goals/revalidate_phase.py')
phase=importlib.util.module_from_spec(spec);spec.loader.exec_module(phase)
class EnvelopeTests(unittest.TestCase):
 def test_retry_deadline_cleanup_and_tokens(self):
  cap={**phase.v.LIMITS,'seconds':600,'cleanup_seconds':120,'tokens':240000}
  with patch.object(phase.v,'LIMITS',cap):
   d={'started_at':100,'usage':{}}
   self.assertEqual(phase.envelope_state(d,579),'active')
   self.assertEqual(phase.envelope_state(d,580),'cleanup')
   self.assertEqual(phase.envelope_state(d,700),'closed')
   d['usage']={'r':240000};self.assertEqual(phase.envelope_state(d,101),'cleanup')
   d['started_at']=None;self.assertEqual(phase.envelope_state(d,1000),'idle')

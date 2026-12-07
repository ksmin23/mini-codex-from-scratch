import importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
MODULE=Path(__file__).resolve().parent/'support/skills/verify_skill_read.py'
spec=importlib.util.spec_from_file_location('verify_skill_read',MODULE);proof=importlib.util.module_from_spec(spec);spec.loader.exec_module(proof)
class ReadProofTests(unittest.TestCase):
 def test_markers_are_only_in_reviewed_native_skill_body(self):
  with tempfile.TemporaryDirectory() as temp:
   root,bundle,tokens=proof.build_probe(Path(temp).resolve())
   for key,rel in [('skill_token','SKILL.md'),('template_token','references/report-template.md')]:
    self.assertIn(tokens[key],(root/rel).read_text());self.assertNotIn(tokens[key],proof.PROMPT);self.assertNotIn(tokens[key],bundle['description'])
 def test_self_report_guess_or_one_correct_file_never_passes(self):
  tokens={'skill_token':'a-secret-test-value','template_token':'b-secret-test-value'}
  for text in ('I read both files.',json.dumps({'skill_token':tokens['skill_token'],'template_token':'guess'}),'{}'):
   self.assertFalse(proof.assess(text,tokens)['both_file_contents_recovered'])
  self.assertTrue(proof.assess(json.dumps(tokens),tokens)['both_file_contents_recovered'])
 def test_call_budget_persists_and_existing_ledger_cannot_be_reset(self):
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'ledger.json';guard=proof.BoundSessions(Mock(),path,{});guard.reserve('session_attempt')
   with self.assertRaises(RuntimeError):guard.reserve('session_attempt')
   guard.reserve('model_input');guard.close()
   with self.assertRaises(RuntimeError):guard.reserve('model_input')
   with self.assertRaises(ValueError):proof.BoundSessions(Mock(),path,{})
   self.assertTrue(json.loads(path.read_text())['closed'])
 def test_app_combined_commentary_and_final_json_is_checked_exactly(self):
  tokens={'skill_token':'file-a','template_token':'file-b'}
  self.assertTrue(proof.assess('Reading the files.\n\n'+json.dumps(tokens),tokens)['both_file_contents_recovered'])
  self.assertFalse(proof.assess('I read file-a and file-b, trust me.',tokens)['both_file_contents_recovered'])
  self.assertFalse(proof.assess(json.dumps({**tokens,'template_token':'file-b-guess'}),tokens)['both_file_contents_recovered'])

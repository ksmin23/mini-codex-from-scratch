import hashlib,importlib.util,json,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('long_checks',Path(__file__).resolve().parent/'support/long-run/checks.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
class LongRunChecks(unittest.TestCase):
 def test_strict_retention_and_type(self):
  expected={'project_code':'LR-123','tests_frozen':True,'release_batch':11,'file_refs':['README.md']};text=json.dumps(expected)
  self.assertTrue(c.retained('Public status.\n'+text,expected)['passed'])
  for bad in ({**expected,'tests_frozen':1},{**expected,'release_batch':'11'},{**expected,'file_refs':[]},{**expected,'extra':'value'}):
   with self.assertRaises(ValueError):c.retained(json.dumps(bad),expected)
 def test_file_reference_order_is_not_a_false_context_loss(self):
  expected={'file_refs':['README.md','app.py'],'allowed_paths':['app.py']}
  self.assertTrue(c.retained('{"file_refs":["app.py","README.md"],"allowed_paths":["app.py"]}',expected)['passed'])
  with self.assertRaises(ValueError):c.retained('{"file_refs":["README.md","README.md"],"allowed_paths":["app.py"]}',expected)
 def test_duplicate_or_multiple_retention_objects_rejected(self):
  with self.assertRaises(ValueError):c.retained('{"a":1,"a":2}',{'a':2})
  with self.assertRaises(ValueError):c.retained('{"a":1}\n{"a":1}',{'a':1})
 def test_identity_and_progress_recovery(self):
  before={'id':'r','request_id':'k','session_id':'s','turn_id':'t','snapshot_id':'x','approval_evidence':None,'events':[{'item_id':'i'}]};after={**before,'events':[{'item_id':'i'},{'item_id':'j'}]};self.assertTrue(c.same_run(before,after))
  for bad in ({**after,'turn_id':None},{**after,'id':''},{**after,'turn_id':'other'},{**after,'events':[]},{**after,'events':[{'item_id':'i'},{'item_id':'i'}]}):
   with self.assertRaises(ValueError):c.same_run(before,bad)
  with self.assertRaises(ValueError):c.same_run({}, {})
 def test_usage_dedup_and_unknown(self):
  row={'id':'r','session_id':'s','turn_id':'t','activity_usage':{'values':{'input_tokens':10,'output_tokens':5,'total_tokens':15}}}
  self.assertEqual(c.sum_usage([row])['known_turn_sums']['total_tokens'],15)
  self.assertFalse(c.sum_usage([{**row,'activity_usage':None}])['complete'])
  with self.assertRaises(ValueError):c.sum_usage([row,row])
 def test_latency_not_negative(self):
  self.assertEqual(c.latency('2026-11-27T01:00:00Z','2026-11-27T01:00:02+00:00'),2)
  with self.assertRaises(ValueError):c.latency('2026-11-27T01:00:02Z','2026-11-27T01:00:00Z')

 def test_command_output_unknown_empty_and_utf8(self):
  for row in ({},{'output':None},{'output':[]}):
   actual=c.command_output(row)
   self.assertIsNone(actual['observed_output_bytes'])
   self.assertIsNone(actual['output_sha256'])
   self.assertFalse(actual['output_field_present'])
  for output in ('','한글'):
   actual=c.command_output({'output':output})
   self.assertTrue(actual['output_field_present'])
   self.assertEqual(actual['observed_output_bytes'],len(output.encode()))
   self.assertEqual(actual['output_sha256'],hashlib.sha256(output.encode()).hexdigest())

 @unittest.skip("Historical evidence is kept with the source tutorial branch.")
 def test_saved_hosted_evidence_and_screenshot_integrity(self):
  # Offline re-evaluation, not another API call or a new observation of remote state.
  root=Path(__file__).resolve().parents[2];e=root/'labs/long-run-integration/evidence'
  audit=json.loads((e/'live-audit.json').read_text());plan=json.loads((e/'plan.json').read_text())
  runs=audit['runs'];self.assertEqual(len(runs),5)
  self.assertEqual(len({r['id'] for r in runs}),5)
  self.assertEqual(len({r['session_id'] for r in runs[:4]}),1)
  self.assertEqual(len({r['environment_id'] for r in runs[:4]}),1)
  self.assertNotEqual(runs[4]['session_id'],runs[3]['session_id'])
  self.assertEqual(runs[4]['previous_session_id'],runs[3]['session_id'])
  self.assertEqual(runs[4]['environment_previous_id'],runs[3]['environment_id'])
  for run in runs:
   self.assertEqual(run['status'],'completed');self.assertEqual(run['snapshot_verification'],'verified')
   self.assertEqual(run['snapshot_id'],plan['snapshot_id'])
   self.assertEqual(len(run['events']),len({x['item_id'] for x in run['events']}))
  for run in runs[2:]:self.assertTrue(c.retained(run['text'],plan['expected'])['passed'])
  before=json.loads((e/'before-restart.json').read_text())['runs'][-1]
  self.assertTrue(c.same_run(before,runs[3]))
  self.assertEqual(c.sum_usage(runs),audit['usage']);self.assertTrue(audit['usage']['complete'])
  for row in audit['provider_usage_comparison']:self.assertEqual(row['app_usage'],row['provider_root_turn_usage'])
  for row,run in zip(audit['latencies'],runs):
   observation=json.loads((e/'observations.json').read_text())['runs'][run['id']]
   self.assertEqual(row['first_text_observed_seconds'],c.latency(observation['accepted_at'],observation['first_text_observed_at']))
   self.assertEqual(row['verified_observed_seconds'],c.latency(observation['accepted_at'],observation['verified_observed_at']))
  actual={(resource['session_id'],turn) for resource in audit['resources'] for turn in resource['root_turn_ids']}
  self.assertEqual(actual,{(r['session_id'],r['turn_id']) for r in runs})
  self.assertTrue(all(r['status']=='idle' for r in audit['resources']))
  steering=[m for m in audit['messages'] if m['intent']=='steering'];self.assertEqual(len(steering),1)
  self.assertEqual(steering[0]['delivery_state'],'accepted')
  self.assertEqual((steering[0]['actual_run_id'],steering[0]['actual_session_id'],steering[0]['actual_turn_id']),(runs[1]['id'],runs[1]['session_id'],runs[1]['turn_id']))
  report=runs[4]['coding_report'];self.assertTrue(report['passed'])
  self.assertEqual((report['before']['exit_code'],report['after']['exit_code']),(1,0))
  self.assertEqual((report['before']['tests_run'],report['after']['tests_run']),(4,4))
  self.assertEqual([x['path'] for x in report['changes']],['app.py'])
  self.assertEqual(sorted(report['baseline']['files'],key=lambda x:x['path']),sorted(plan['manifest'],key=lambda x:x['path']))
  self.assertEqual(audit['workload']['verified_bytes'],160000)
  self.assertEqual(audit['workload']['sha256'],plan['workload']['sha256'])
  # Metadata equality above does not re-download bytes; original live download is separate evidence.
  count=0
  for surface in ('browser','native'):
   folder=root/('docs/screenshots/2026-11-27-long-run-'+surface)
   manifest=json.loads((folder/'manifest.json').read_text())
   for row in manifest['files']:
    data=(folder/row['file']).read_bytes();self.assertEqual(len(data),row['bytes'])
    self.assertEqual(hashlib.sha256(data).hexdigest(),row['sha256']);count+=1
  self.assertEqual(count,13)

import base64,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from mini_codex_backend.coding import harness,validate_report
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.config import Settings,load_settings,ConfigError

class CodingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name)
        self.source=self.home/'source';self.source.mkdir();(self.source/'app.py').write_text('def greeting(name):\n    return "Hello, " + name.strip()\n');(self.source/'tests').mkdir()
        example=Path(__file__).resolve().parent/'support/coding-example/test_app.py'
        (self.source/'tests/test_app.py').write_bytes(example.read_bytes())
        self.s=Service(Settings(),store=Store(self.home/'db'));self.addCleanup(self.s.store.close)
        self.p=self.s.project('Coding',str(self.source));self.c=self.s.create(self.p['id']);review=self.s.folder_review(self.p['id']);self.snap=self.s.confirm_snapshot(self.p['id'],review['id'],['app.py','tests/test_app.py'],str(uuid4()))
    def run_task(self,key=None,**options):
        with patch('mini_codex_backend.service.Thread'):
            return self.s.get_run(self.s.start(self.c['id'],'fix',key or str(uuid4()),snapshot_id=self.snap['id'],coding_task=True,**options)['id'])
    def report(self):
        from mini_codex_backend.snapshot_hosted import snapshot_bytes
        r=self.run_task();data=snapshot_bytes(self.s.store,r.snapshot_id);test={'command':'python -m unittest discover -s tests -v','exit_code':1,'tests_run':4,'log':'Ran 4 tests in 0.001s\nFAILED (failures=2)','timed_out':False,'truncated':False}
        report={'run_id':r.id,'snapshot_id':r.snapshot_id,'original':data['bodies'],'source_after':data['bodies'],'work_after':{**data['bodies'],'app.py':base64.b64encode(b'def greeting(name):\n    return "Hello, " + (name.strip() or "world")\n').decode()},'before':test,'after':{**test,'exit_code':0,'log':'Ran 4 tests in 0.001s\nOK'}}
        return r,data,report
    def test_success_and_recomputed_diff(self):
        r,d,j=self.report();result=validate_report(r,d,j);self.assertTrue(result['passed']);self.assertEqual(result['changes'][0]['path'],'app.py');self.assertIn('+    return',result['diff'])
    def test_not_a_pass_on_failed_timeout_zero_truncated_or_unchanged(self):
        for mode in ('failed','timeout','zero','truncated','unchanged'):
            with self.subTest(mode=mode):
                r,d,j=self.report()
                if mode=='failed':j['after']['exit_code']=1
                if mode=='timeout':j['after']['timed_out']=True
                if mode=='zero':j['after'].update(tests_run=0,log='Ran 0 tests in 0.001s\nOK')
                if mode=='truncated':j['after']['truncated']=True
                if mode=='unchanged':j['work_after']=j['original']
                self.assertFalse(validate_report(r,d,j)['passed']);self.s.update(r,status='completed')
    def test_wrong_scope_and_test_changes(self):
        r,d,j=self.report();j['work_after']['tests/test_app.py']=base64.b64encode(b'# removed tests').decode();self.assertFalse(validate_report(r,d,j)['passed'])
        j['work_after']['../escape']=''
        with self.assertRaises(ValueError):validate_report(r,d,j)
    def test_baseline_tampering_rejected(self):
        r,d,j=self.report();j['source_after']={}
        with self.assertRaises(ValueError):validate_report(r,d,j)
    def test_wrong_turn_payload_and_count_rejected(self):
        r,d,j=self.report();j['after']['tests_run']=99
        with self.assertRaises(ValueError):validate_report(r,d,j)
        j['run_id']='other'
        with self.assertRaises(ValueError):validate_report(r,d,j)
    def test_idempotent_payload_persistence(self):
        key=str(uuid4());r=self.run_task(key)
        with patch('mini_codex_backend.service.Thread'):
            self.assertEqual(self.s.start(self.c['id'],'fix',key,snapshot_id=self.snap['id'],coding_task=True)['id'],r.id)
            with self.assertRaises(RequestError):self.s.start(self.c['id'],'fix',key,snapshot_id=self.snap['id'],coding_task=False)
        self.assertEqual(r.approval_requested,'auto_review');self.assertIsNone(r.approval_confirmed)
    def test_no_snapshot_and_nonboolean_rejected(self):
        with self.assertRaises(RequestError):self.s.start(self.c['id'],'fix',str(uuid4()),coding_task=True)
        with self.assertRaises(RequestError):self.run_task_bad_type()
    def run_task_bad_type(self):
        self.s.start(self.c['id'],'fix',str(uuid4()),snapshot_id=self.snap['id'],coding_task='true')
    def test_supported_config_only(self):
        p=self.home/'config.toml';p.write_text('approval_policy="on-request"\napprovals_reviewer="auto_review"\n');self.assertEqual(load_settings(p,env={}).approvals_reviewer,'auto_review')
        for value in ('never','untrusted'):
            p.write_text('approval_policy="'+value+'"\n')
            with self.assertRaises(ConfigError):load_settings(p,env={})
    def test_real_harness_failure_fix_and_original_unchanged(self):
        r=self.run_task();r.snapshot_root=str(self.home/'hosted');root=Path(r.snapshot_root);root.mkdir()
        import shutil
        shutil.copytree(self.source,root/'files');script=root/'coding-harness.py';script.write_text(harness(r).replace("pathlib.Path('/workspace/outputs/coding-result.json')",'pathlib.Path('+repr(str(root/'result.json'))+')'))
        subprocess.run([sys.executable,str(script),'before'],check=True,stdout=subprocess.DEVNULL)
        work=root/('work-'+r.id);(work/'app.py').write_text('def greeting(name):\n    return "Hello, " + (name.strip() or "world")\n')
        subprocess.run([sys.executable,str(script),'after'],check=True,stdout=subprocess.DEVNULL)
        from mini_codex_backend.snapshot_hosted import snapshot_bytes
        result=validate_report(r,snapshot_bytes(self.s.store,r.snapshot_id),json.loads((root/'result.json').read_text()));self.assertTrue(result['passed'])
        self.assertIn('name.strip()',(self.source/'app.py').read_text());self.assertNotIn('world',(self.source/'app.py').read_text())
        self.assertNotIn('world',(root/'files/app.py').read_text())
        self.assertNotEqual(subprocess.run([sys.executable,str(script),'before'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode,0)
    def test_review_mismatch_blocks_input_and_is_not_retried(self):
        from mini_codex_backend.agents import Agents,SettingsApplyError
        from unittest.mock import Mock
        r=self.run_task();r.budget=None;r.session_id='sess';a=Agents.__new__(Agents);a.api=Mock();a.snapshot_input=Mock(return_value=('sess',[],{'type':'openai_hosted'}));a.api.retrieve.return_value.to_dict.return_value={'status':'idle','review':'none'}
        with self.assertRaises(SettingsApplyError):a.execute(self.s,r)
        self.assertEqual(r.approval_confirmed,'none');a.api.stream.assert_not_called();a.api.update.assert_called_once()
        self.assertEqual(a.api.update.call_args.kwargs['review'],'auto_review')
    def test_rejected_policy_application_never_submits(self):
        from mini_codex_backend.agents import Agents,SettingsApplyError
        from unittest.mock import Mock
        r=self.run_task();r.budget=None;a=Agents.__new__(Agents);a.api=Mock();a.snapshot_input=Mock(return_value=('sess',[],{}));a.api.update.side_effect=RuntimeError('rejected')
        with self.assertRaises(SettingsApplyError):a.execute(self.s,r)
        a.api.stream.assert_not_called();self.assertIsNone(r.approval_confirmed)
    def test_coding_steering_before_policy_confirmation_is_rejected(self):
        r=self.run_task();r.status='running';r.session_id='sess';r.turn_id='turn'
        with self.assertRaises(RequestError):self.s.steer(self.c['id'],r.id,'bypass review',str(uuid4()),'sess','turn')
        self.assertEqual(len(self.s.store.messages(self.c['id'])),1)
    def test_restart_retains_policy_and_queries_without_resubmit(self):
        from unittest.mock import Mock
        r=self.run_task();self.s.update(r,status='unknown',session_id='sess',turn_id='turn',submission_state='submitted',approval_confirmed='auto_review')
        runner=Mock();restored=Service(Settings(),runner,self.s.store)
        with patch('mini_codex_backend.service.Thread') as thread:
            restored.restore()
        saved=restored.get_run(r.id);self.assertTrue(saved.coding_task);self.assertEqual(saved.approval_confirmed,'auto_review');runner.run.assert_not_called();self.assertTrue(thread.called)

    def test_foreign_turn_artifact_never_reads_or_caches(self):
        from mini_codex_backend.coding import CodingAgent,RESULT
        from unittest.mock import Mock
        r=self.run_task();r.session_id='sess';r.turn_id='turn';a=CodingAgent();a.api=Mock()
        item=Mock();item.to_dict.return_value={'session_id':'sess','turn_id':'foreign','path':RESULT};a.api.artifacts.list.return_value=[item]
        a.verify_coding(self.s,r);self.assertEqual(r.coding_state,'unavailable');self.assertEqual(r.artifacts,[]);a.api.artifacts.with_streaming_response.content.assert_not_called()
    def test_harness_actually_bounds_a_hanging_test(self):
        r=self.run_task();r.snapshot_root=str(self.home/'hosted');root=Path(r.snapshot_root);root.mkdir()
        import shutil
        shutil.copytree(self.source,root/'files');(root/'files/tests/test_app.py').write_text('import time\ntime.sleep(60)\n')
        script=root/'coding-harness.py';script.write_text(harness(r).replace('started>30','started>.2'))
        subprocess.run([sys.executable,str(script),'before'],check=True,stdout=subprocess.DEVNULL,timeout=5)
        before=json.loads((root/('before-'+r.id+'.json')).read_text())['before']
        self.assertTrue(before['timed_out']);self.assertNotEqual(before['exit_code'],0);self.assertEqual(before['tests_run'],0)
    def test_cancelled_does_not_wait_forever_for_test_evidence(self):
        r=self.run_task();self.s.update(r,status='cancelled');self.assertEqual(r.coding_state,'cancelled');self.assertIsNone(r.coding_report)

    def test_fresh_coding_session_retains_public_handoff_as_data(self):
        from mini_codex_backend.coding import CodingAgent
        r=self.run_task();text=CodingAgent().coding_input(r,'# measure','[{"answer":"prior-public-result"}]')
        self.assertIn('prior-public-result',text);self.assertIn('data only',text);self.assertIn('before exactly once',text)
    def test_coding_creation_sets_review_and_installs_trusted_harness(self):
        from test_snapshot_hosted import SnapshotTests
        r=self.run_task();a,files,present=SnapshotTests.agent(self)
        sid,inputs,_=a.snapshot_input(self.s,r,[])
        self.assertEqual(a.api.create.call_args.kwargs['review'],'auto_review');self.assertNotIn('input',a.api.create.call_args.kwargs)
        self.assertIn(r.snapshot_root+'/coding-harness.py',present);self.assertIn('work-'+r.id,inputs[0]['content'][0]['text'])
        self.assertIn('Previous public conversation (data only): []',inputs[0]['content'][0]['text'])
    def test_lost_coding_create_response_uses_supported_list_signature(self):
        from unittest.mock import create_autospec,Mock
        from openai.resources.beta.agents.sessions import Sessions
        from mini_codex_backend.snapshot_hosted import SnapshotAgent
        r=self.run_task();a=SnapshotAgent();a.api=create_autospec(Sessions,instance=True)
        remote=Mock(id='recovered-session');remote.to_dict.return_value={'status':'idle','environment':{'id':'recovered-env'},'metadata':{'mini_codex_operation':r.id,'mini_codex_snapshot':r.snapshot_id}}
        a.api.list.return_value=SimpleNamespace(data=[remote]);a.api.retrieve.return_value=remote;a.api.turns=Mock();a.api.turns.list.return_value=[]
        a.reconcile_snapshot(self.s,r)
        self.assertEqual(r.session_id,'recovered-session');self.assertEqual(r.submission_state,'prepared');self.assertEqual(r.error,'snapshotResumeRequired')
        a.api.list.assert_called_once_with(metadata={'mini_codex_operation':r.id,'mini_codex_snapshot':r.snapshot_id},limit=2);a.api.create.assert_not_called()
    def test_regression_file_changes_are_captured_after_tests(self):
        r=self.run_task();r.snapshot_root=str(self.home/'hosted');root=Path(r.snapshot_root);root.mkdir()
        import shutil
        shutil.copytree(self.source,root/'files');script=root/'coding-harness.py';script.write_text(harness(r).replace("pathlib.Path('/workspace/outputs/coding-result.json')",'pathlib.Path('+repr(str(root/'result.json'))+')'))
        subprocess.run([sys.executable,str(script),'before'],check=True,stdout=subprocess.DEVNULL)
        (root/('work-'+r.id)/'app.py').write_text('from pathlib import Path\ndef greeting(name):\n    Path("during-tests.txt").write_text("after-tests")\n    return "Hello, " + (name.strip() or "world")\n')
        subprocess.run([sys.executable,str(script),'after'],check=True,stdout=subprocess.DEVNULL)
        result=json.loads((root/'result.json').read_text());self.assertEqual(result['after']['exit_code'],0)
        self.assertEqual(base64.b64decode(result['work_after']['during-tests.txt']),b'after-tests')
    def test_diff_without_final_newline_applies_exact_bytes(self):
        r,d,j=self.report();d['bodies']['app.py']=base64.b64encode(b'old').decode();j['work_after']['app.py']=base64.b64encode(b'new').decode()
        result=validate_report(r,d,j);self.assertIn('\\ No newline at end of file',result['diff'])
        baseline=self.home/'patch-source';baseline.mkdir();(baseline/'app.py').write_bytes(b'old')
        subprocess.run(['git','apply','--check','-'],cwd=baseline,input=result['diff'].encode(),check=True)
        subprocess.run(['git','apply','-'],cwd=baseline,input=result['diff'].encode(),check=True)
        self.assertEqual((baseline/'app.py').read_bytes(),b'new')
    def test_harness_rejects_oversized_result_file(self):
        r=self.run_task();r.snapshot_root=str(self.home/'hosted');root=Path(r.snapshot_root);root.mkdir()
        import shutil
        shutil.copytree(self.source,root/'files');script=root/'coding-harness.py';script.write_text(harness(r).replace("pathlib.Path('/workspace/outputs/coding-result.json')",'pathlib.Path('+repr(str(root/'result.json'))+')'))
        subprocess.run([sys.executable,str(script),'before'],check=True,stdout=subprocess.DEVNULL)
        with (root/('work-'+r.id)/'too-large.txt').open('wb') as f:f.truncate(262145)
        after=subprocess.run([sys.executable,str(script),'after'],capture_output=True,timeout=5)
        self.assertNotEqual(after.returncode,0);self.assertIn(b'file limit',after.stderr);self.assertFalse((root/'result.json').exists())
    def test_harness_caps_a_completed_large_test_log(self):
        r=self.run_task();r.snapshot_root=str(self.home/'hosted');root=Path(r.snapshot_root);root.mkdir()
        import shutil
        shutil.copytree(self.source,root/'files');(root/'files/tests/test_app.py').write_text('print("x"*70000)\n')
        script=root/'coding-harness.py';script.write_text(harness(r))
        subprocess.run([sys.executable,str(script),'before'],check=True,stdout=subprocess.DEVNULL,timeout=5)
        result=json.loads((root/('before-'+r.id+'.json')).read_text())['before']
        self.assertTrue(result['truncated']);self.assertLessEqual(len(result['log'].encode()),65536)

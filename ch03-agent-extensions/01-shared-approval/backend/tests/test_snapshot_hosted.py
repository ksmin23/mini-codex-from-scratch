import base64,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch,Mock
from uuid import uuid4
from mini_codex_backend.service import Service,RequestError,Run
from mini_codex_backend.storage import Store
from mini_codex_backend.config import Settings,load_settings,ConfigError
from mini_codex_backend.snapshot_hosted import SnapshotAgent,SnapshotPending,snapshot_bytes,manifest

class Row(N):
 def to_dict(self):return vars(self)
class SnapshotTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);self.root=self.home/'source';self.root.mkdir();(self.root/'app.py').write_text('original\n')
  self.s=Service(Settings(),store=Store(self.home/'db'));self.addCleanup(self.s.store.close);self.p=self.s.project('A',str(self.root));self.c=self.s.create(self.p['id'])
  rev=self.s.folder_review(self.p['id']);self.snap=self.s.confirm_snapshot(self.p['id'],rev['id'],['app.py'],str(uuid4()))
 def start(self,**kw):
  with patch('mini_codex_backend.service.Thread'):
   return self.s.get_run(self.s.start(self.c['id'],'inspect',kw.pop('request_id',str(uuid4())),snapshot_id=self.snap['id'],**kw)['id'])
 def agent(self,existing=None):
  a=SnapshotAgent();a.api=Mock();a.client=N(beta=N(agents=N(environments=N(files=Mock()))));files=a.client.beta.agents.environments.files
  present=existing if existing is not None else {}
  files.list.side_effect=lambda *args,**kw:[Row(path=p,size_bytes=n) for p,n in present.items()]
  def create(env,**kw):present[kw['path']]=len(base64.b64decode(kw['data']));return Row(path=kw['path'],size_bytes=present[kw['path']])
  files.create.side_effect=create
  a.api.create.return_value=Row(id='sess-new',environment={'id':'env-new'},spend_control={'limit':100,'consumed':None})
  a.api.retrieve.return_value=Row(status='idle',environment={'id':'env-new'})
  return a,files,present
 def test_pinned_bytes_and_duplicate_request_survive_folder_changes(self):
  key=str(uuid4());r=self.start(request_id=key);(self.root/'app.py').write_text('changed');self.s.folder_change(self.p['id'],None,1)
  with patch('mini_codex_backend.service.Thread'):
   again=self.s.start(self.c['id'],'inspect',key,snapshot_id=self.snap['id'])
  self.assertEqual(again['id'],r.id);self.assertEqual(base64.b64decode(snapshot_bytes(self.s.store,r.snapshot_id)['bodies']['app.py']),b'original\n')
  with self.assertRaises(RequestError):self.s.start(self.c['id'],'different',key,snapshot_id=self.snap['id'])
 def test_cross_project_stale_binding_and_attachment_mix_rejected(self):
  b=self.s.project('B');c=self.s.create(b['id'])
  with self.assertRaises(RequestError):self.s.start(c['id'],'x',str(uuid4()),snapshot_id=self.snap['id'])
  with self.assertRaises(RequestError):self.start(attachment_ids=[str(uuid4())])
  self.s.folder_change(self.p['id'],str(self.root),1)
  with self.assertRaises(RequestError):self.start()
 def test_config_only_supported_environment_and_project_persistence(self):
  f=self.home/'config.toml';f.write_text('[mini_codex.execution]\nenvironment="openai_hosted"\n');self.assertEqual(load_settings(f,env={}).execution_environment,'openai_hosted')
  f.write_text('[mini_codex.execution]\nenvironment="local"\n')
  with self.assertRaises(ConfigError):load_settings(f,env={})
  self.s.choose_execution(self.p['id'],'openai_hosted');self.assertEqual(self.s.workspace()['projects'][0]['execution_environment'],'openai_hosted')
  with self.assertRaises(RequestError):self.s.choose_execution(self.p['id'],'local')
 def test_installs_stored_bytes_not_mutable_source_and_lists_before_input(self):
  r=self.start();(self.root/'app.py').write_text('changed');a,f,p=self.agent();sid,msg,env=a.snapshot_input(self.s,r,[])
  self.assertEqual(sid,'sess-new');self.assertEqual(r.snapshot_transfer,'installed');self.assertNotIn('input',a.api.create.call_args.kwargs)
  self.assertEqual(base64.b64decode(f.create.call_args_list[0].kwargs['data']),b'original\n');self.assertIn('hashlib',msg[0]['content'][0]['text']);self.assertEqual(r.snapshot_uploaded,1)
 def test_more_than_50_files_uses_files_api_not_create_files(self):
  for n in range(55):(self.root/f'f{n}.py').write_text(str(n))
  rev=self.s.folder_review(self.p['id']);self.snap=self.s.confirm_snapshot(self.p['id'],rev['id'],[e['path'] for e in rev['entries'] if not e['reason']],str(uuid4()));r=self.start();a,f,_=self.agent();a.snapshot_input(self.s,r,[])
  self.assertEqual(f.create.call_count,57);self.assertEqual(a.api.create.call_args.kwargs['environment'],{'type':'openai_hosted'})
 def test_upload_lost_response_reconcile_then_explicit_resume_no_overwrite(self):
  r=self.start();a,f,p=self.agent();original=f.create.side_effect
  def lost(*args,**kw):original(*args,**kw);raise TimeoutError()
  f.create.side_effect=lost
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[])
  self.assertEqual(f.create.call_count,1);f.create.side_effect=original;a.snapshot_input(self.s,r,[])
  self.assertEqual(a.api.create.call_count,1);self.assertEqual(f.create.call_count,2);self.assertEqual(r.snapshot_transfer,'installed')
 def test_conflicting_existing_file_not_overwritten(self):
  r=self.start();a,f,p=self.agent({r.snapshot_root+'/files/app.py':100})
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[])
  f.create.assert_not_called();self.assertEqual(r.snapshot_transfer,'conflict')
 def test_unknown_create_not_retried_by_readonly_reconciliation(self):
  r=self.start();a,_,_=self.agent();a.api.create.side_effect=TimeoutError()
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[])
  a.api.list.return_value=N(data=[]);a.reconcile_snapshot(self.s,r);self.assertEqual(r.status,'unknown');self.assertIsNone(r.session_id);self.assertEqual(a.api.create.call_count,1)
  a.api.list.return_value=N(data=[Row(id='adopt',environment={'id':'env'},metadata={'mini_codex_operation':r.id,'mini_codex_snapshot':r.snapshot_id})]);a.api.turns.list.return_value=[];a.reconcile_snapshot(self.s,r)
  self.assertEqual(r.session_id,'adopt');self.assertEqual(r.submission_state,'prepared');self.assertEqual(a.api.create.call_count,1)
 def test_preparation_stop_has_no_input_and_preserves_references(self):
  r=self.start();a,f,_=self.agent();r.stop.set()
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[])
  f.create.assert_not_called();self.assertIsNone(r.session_id)
 def test_restart_never_submits_remote_input(self):
  r=self.start();self.s.update(r,snapshot_transfer='creating',submission_state='prepared');runner=Mock();other=Service(Settings(),runner,Store(self.home/'db'));self.addCleanup(other.store.close)
  with patch('mini_codex_backend.service.Thread'):other.restore()
  runner.run.assert_not_called();self.assertEqual(other.get_run(r.id).status,'unknown')
 def test_parallel_in_conversation_rejected_and_folders_pin_old_run(self):
  r=self.start()
  with self.assertRaises(RequestError):self.start()
  old=dict(r.snapshot_binding);self.s.folder_change(self.p['id'],None,1);self.assertEqual(old,r.snapshot_binding)
 def test_report_matches_exact_turn_hashes_and_limits(self):
  r=self.start();self.s.update(r,session_id='s',turn_id='t');a,_,_=self.agent();data=manifest(snapshot_bytes(self.s.store,r.snapshot_id));raw=json.dumps(data).encode()
  artifact=Row(id='artifact',session_id='s',turn_id='t',path='/workspace/outputs/snapshot-verification.json',size_bytes=len(raw))
  a.api.artifacts.list.return_value=[artifact];response=Mock();response.iter_bytes.return_value=[raw];ctx=a.api.artifacts.with_streaming_response.content.return_value;ctx.__enter__=Mock(return_value=response);ctx.__exit__=Mock(return_value=False)
  a.verify_snapshot(self.s,r);self.assertEqual(r.snapshot_verification,'verified')
  data['files'][0]['sha256']='0'*64;raw=json.dumps(data).encode();artifact.size_bytes=len(raw);response.iter_bytes.return_value=[raw];a.verify_snapshot(self.s,r);self.assertEqual(r.snapshot_verification,'mismatch')
  artifact.turn_id='another';a.verify_snapshot(self.s,r);self.assertEqual(r.snapshot_verification,'unavailable')
 def test_expired_preparation_preserves_old_references(self):
  r=self.start();self.s.update(r,session_id='s',environment_id='expired');a,_,_=self.agent();err=Exception();err.status_code=404;a.api.retrieve.side_effect=err
  a.reconcile_snapshot(self.s,r);self.assertEqual(r.snapshot_transfer,'expired');self.assertEqual(r.status,'failed');self.assertEqual(r.environment_id,'expired')
 def test_same_verified_binding_reuses_idle_session_without_create_or_upload(self):
  r=self.start();a,f,p=self.agent();data=snapshot_bytes(self.s.store,r.snapshot_id)
  for e in data['entries']:p[r.snapshot_root+'/files/'+e['path']]=e['size']
  p[r.snapshot_root+'/manifest.json']=len(json.dumps(manifest(data),ensure_ascii=False).encode())
  old={**r.public(),'session_id':'sess-existing','environment_id':'env-new','snapshot_verification':'verified'};a.api.turns.list.return_value=[Row(id='old-turn')]
  a.snapshot_input(self.s,r,[old]);a.api.create.assert_not_called();f.create.assert_not_called();self.assertEqual(r.session_id,'sess-existing');self.assertEqual(r.baseline_turn_ids,['old-turn'])
 def test_changed_snapshot_or_expired_session_creates_fresh_environment(self):
  r=self.start();a,f,_=self.agent();old={**r.public(),'session_id':'old','environment_id':'old-env','snapshot_id':'different','snapshot_verification':'verified'}
  a.snapshot_input(self.s,r,[old]);self.assertEqual(r.previous_session_id,'old');self.assertEqual(r.environment_previous_id,'old-env');self.assertEqual(r.session_id,'sess-new');a.api.create.assert_called_once()
 def test_known_session_preparation_recheck_has_no_upload_or_input(self):
  r=self.start();self.s.update(r,session_id='s',snapshot_transfer='installing');a,f,_=self.agent();a.api.turns.list.return_value=[]
  a.reconcile_snapshot(self.s,r);f.create.assert_not_called();a.api.create.assert_not_called();self.assertEqual(r.status,'unknown');self.assertEqual(r.submission_state,'prepared')
 def test_resume_same_run_is_serialized_and_submission_uncertainty_is_blocked(self):
  r=self.start();self.s.runner=Mock();self.s.update(r,status='unknown',session_id='s',snapshot_transfer='installing')
  with patch('mini_codex_backend.snapshot_hosted.Thread') as thread:
   self.s.resume_snapshot(r.id)
   with self.assertRaises(RequestError):self.s.resume_snapshot(r.id)
   thread.assert_called_once()
  self.s.update(r,status='unknown',submission_state='submitting')
  with self.assertRaises(RequestError):self.s.resume_snapshot(r.id)
 def test_corrupted_snapshot_rejected_before_remote_effect(self):
  row=snapshot_bytes(self.s.store,self.snap['id']);row['bodies']['app.py']=base64.b64encode(b'corrupt').decode()
  with self.s.store.db:self.s.store.db.execute('UPDATE code_snapshots SET data=? WHERE id=?',(json.dumps(row),self.snap['id']))
  with self.assertRaises(RequestError):self.start()
 def test_http_snapshot_id_dedup_execution_and_origin_guards(self):
  import http.client
  from http.server import ThreadingHTTPServer
  from threading import Thread
  from mini_codex_backend.server import Handler
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.service=self.s;server.config_error=None;server.mode='fixture'
  thread=Thread(target=server.serve_forever,daemon=True);thread.start()
  def call(path,data,origin='http://127.0.0.1:1420'):
   conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=3)
   conn.request('POST','/api'+path,json.dumps(data),{'Host':'127.0.0.1:8765','Origin':origin,'Content-Type':'application/json'})
   reply=conn.getresponse();status=reply.status;body=json.loads(reply.read());conn.close();return status,body
  try:
   body={'prompt':'inspect','request_id':str(uuid4()),'snapshot_id':self.snap['id']}
   with patch('mini_codex_backend.service.Thread'):
    status,run=call('/conversations/'+self.c['id']+'/runs',body);self.assertEqual(status,202);self.assertEqual(run['snapshot_id'],self.snap['id'])
    self.assertEqual(call('/conversations/'+self.c['id']+'/runs',body)[1]['id'],run['id'])
    self.assertEqual(call('/conversations/'+self.c['id']+'/runs',{**body,'snapshot_id':None})[0],409)
   self.assertEqual(call('/projects/'+self.p['id']+'/execution',{'environment':'openai_hosted'})[0],200)
   self.assertEqual(call('/projects/'+self.p['id']+'/execution',{'environment':'local'})[0],400)
   self.assertEqual(call('/projects/'+self.p['id']+'/execution',{'environment':'openai_hosted'},'https://untrusted.example')[0],403)
   self.assertEqual(call('/runs/'+run['id']+'/snapshot/resume',{})[0],409)
  finally:server.shutdown();server.server_close();thread.join(3)
 def test_cancel_unknown_preparation_without_turn_finishes_locally(self):
  r=self.start();self.s.update(r,status='unknown',snapshot_transfer='creating');out=self.s.cancel(r.id)
  self.assertEqual(out['status'],'cancelled');self.assertTrue(out['cancel_requested']);self.assertIsNone(out['turn_id'])
  self.assertNotEqual(self.start().id,r.id)
 def test_expired_verified_session_on_explicit_new_run_prepares_new_session(self):
  r=self.start();a,f,_=self.agent();expired=Exception();expired.status_code=404
  a.api.retrieve.side_effect=[expired,Row(status='idle',environment={'id':'env-new'})]
  old={**r.public(),'session_id':'expired','environment_id':'expired-env','snapshot_verification':'verified'}
  a.snapshot_input(self.s,r,[old]);a.api.create.assert_called_once();self.assertEqual(r.previous_session_id,'expired');self.assertEqual(r.session_id,'sess-new')
 def test_snapshot_report_does_not_enter_legacy_document_pipeline(self):
  from mini_codex_backend.snapshot_hosted import REPORT
  r=self.start();self.assertEqual(r.expected_artifact_path,REPORT);self.assertEqual(r.artifact_state,'not_requested');self.s.update(r,status='completed')
  with self.assertRaises(RequestError):self.s.refresh_artifacts(r.id)
  plain=None
  with patch('mini_codex_backend.service.Thread'):plain=self.s.start(self.c['id'],'plain',str(uuid4()))
  self.assertIsNone(plain['snapshot_id']);self.assertEqual(plain['environment_type'],'none');self.assertEqual(plain['expected_artifact_path'],'/workspace/outputs/team-email.md')
 def test_restart_normalizes_earlier_snapshot_document_pending_state(self):
  r=self.start();self.s.update(r,status='completed',artifact_state='pending');self.s.restore_documents();self.assertEqual(r.artifact_state,'not_requested')
 def test_resume_preflight_expiry_has_explicit_state_and_keeps_references(self):
  r=self.start();self.s.update(r,session_id='saved-session',environment_id='saved-env',snapshot_transfer='installing');a,files,_=self.agent();expired=Exception();expired.status_code=404;a.api.retrieve.side_effect=expired
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[])
  self.assertEqual(r.snapshot_transfer,'expired');self.assertEqual((r.session_id,r.environment_id),('saved-session','saved-env'));files.create.assert_not_called();a.api.create.assert_not_called()
 def test_expiry_during_upload_has_explicit_state_and_no_input(self):
  r=self.start();a,files,_=self.agent();expired=Exception();expired.status_code=404;files.create.side_effect=expired
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[])
  self.assertEqual(r.snapshot_transfer,'expired');self.assertEqual(r.session_id,'sess-new');self.assertIsNone(r.turn_id)
 def test_oversized_handoff_fails_before_remote_mutations(self):
  from mini_codex_backend.snapshot_hosted import SnapshotHandoffLimit
  from mini_codex_backend.agents import Agents
  r=self.start();a,files,_=self.agent();old={**r.public(),'id':'history','session_id':'old-session','snapshot_id':'other-snapshot','text':'x'*524288}
  with self.assertRaises(SnapshotHandoffLimit):a.snapshot_input(self.s,r,[old])
  a.api.create.assert_not_called();files.create.assert_not_called();self.assertIsNone(r.session_id)
  a.execute=Mock(side_effect=SnapshotHandoffLimit());Agents.run(a,self.s,r)
  self.assertEqual((r.status,r.error,r.snapshot_transfer),('failed','snapshotHandoffTooLarge','failed'))
 def test_large_history_does_not_block_verified_same_session_reuse(self):
  r=self.start();a,files,present=self.agent();data=snapshot_bytes(self.s.store,r.snapshot_id)
  for e in data['entries']:present[r.snapshot_root+'/files/'+e['path']]=e['size']
  present[r.snapshot_root+'/manifest.json']=len(json.dumps(manifest(data),ensure_ascii=False).encode())
  a.api.turns.list.return_value=[];old={**r.public(),'session_id':'saved-session','environment_id':'env-new','snapshot_verification':'verified','text':'x'*524288}
  a.snapshot_input(self.s,r,[old]);a.api.create.assert_not_called();files.create.assert_not_called();self.assertEqual(r.session_id,'saved-session')
 def test_live_probe_refuses_existing_home_before_modifying_proof(self):
  import subprocess,sys
  script=Path(__file__).resolve().parent/'support/hosted/probe.py'
  saved=self.root/'app.py';original=saved.read_bytes()
  reply=subprocess.run([sys.executable,str(script),'--home',str(self.home)],capture_output=True,text=True,timeout=10)
  self.assertNotEqual(reply.returncode,0);self.assertIn('fresh directory',reply.stderr);self.assertEqual(saved.read_bytes(),original);self.assertFalse((self.home/'refs.json').exists())
  output=self.home/'proof.json';output.write_text('original evidence')
  script=script.with_name('verify_resources.py')
  reply=subprocess.run([sys.executable,str(script),'--home',str(self.home),'--output',str(output)],capture_output=True,text=True,timeout=10)
  self.assertNotEqual(reply.returncode,0);self.assertIn('new file',reply.stderr);self.assertEqual(output.read_text(),'original evidence')
 def test_session_expiry_while_waiting_for_environment_id_is_explicit(self):
  r=self.start();a,files,_=self.agent();a.api.create.return_value=Row(id='new-session',environment={},spend_control={'limit':100,'consumed':None});expired=Exception();expired.status_code=404
  a.api.retrieve.side_effect=[Row(status='idle',environment={}),expired]
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[])
  self.assertEqual(r.snapshot_transfer,'expired');self.assertEqual(r.session_id,'new-session');self.assertIsNone(r.environment_id);files.create.assert_not_called()
 def test_disconnected_idle_reuse_candidate_gets_fresh_environment(self):
  for status in (404,409):
   with self.subTest(status=status):
    r=self.start();a,files,_=self.agent();old={**r.public(),'session_id':'old-session','environment_id':'old-env','snapshot_verification':'verified','text':'previous-answer-unique'}
    a.api.retrieve.side_effect=[Row(status='idle',environment={'id':'old-env'}),Row(status='idle',environment={'id':'env-new'})]
    listing=files.list.side_effect
    def disconnected(env,**kwargs):
     if env=='old-env':
      error=Exception();error.status_code=status;raise error
     return listing(env,**kwargs)
    files.list.side_effect=disconnected
    _,messages,_=a.snapshot_input(self.s,r,[old]);self.assertEqual(r.session_id,'sess-new');self.assertEqual(r.previous_session_id,'old-session');self.assertEqual(r.environment_previous_id,'old-env');self.assertEqual(r.snapshot_transfer,'installed');a.api.create.assert_called_once();self.assertIn('previous-answer-unique',messages[0]['content'][0]['text']);self.s.update(r,status='completed')
 def test_uncertain_container_lookup_does_not_create_replacement(self):
  r=self.start();a,files,_=self.agent();old={**r.public(),'session_id':'old-session','environment_id':'env-new','snapshot_verification':'verified'};failure=Exception();failure.status_code=500;files.list.side_effect=failure
  with self.assertRaises(SnapshotPending):a.snapshot_input(self.s,r,[old])
  a.api.create.assert_not_called();files.create.assert_not_called();self.assertIsNone(r.session_id)
 def test_new_environment_startup_409_waits_without_another_create(self):
  r=self.start();a,files,_=self.agent();listing=files.list.side_effect;calls=0
  def startup(env,**kwargs):
   nonlocal calls
   calls+=1
   if calls==1:
    error=Exception();error.status_code=409;raise error
   return listing(env,**kwargs)
  files.list.side_effect=startup
  with patch.object(r.stop,'wait',return_value=False):a.snapshot_input(self.s,r,[])
  a.api.create.assert_called_once();self.assertEqual(r.snapshot_transfer,'installed');self.assertEqual(r.snapshot_uploaded,1)

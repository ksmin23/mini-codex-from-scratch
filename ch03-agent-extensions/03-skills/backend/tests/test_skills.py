import base64,io,json,shutil,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch,Mock
from uuid import uuid4
from dataclasses import replace
from mini_codex_backend.skills import inspect,registration,available,NAME,SkillError
from mini_codex_backend.config import Settings,ConfigError,load_settings
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.mcp import registration as mcp_registration,URL,SEARCH
from mini_codex_backend.agents import Agents

class SkillsTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name).resolve()
  self.path=self.root/'docs-research';shutil.copytree(Path(__file__).resolve().parents[2]/'examples/skills/docs-research',self.path)
  self.row={'path':str(self.path/'SKILL.md'),'enabled':True};self.bundle=inspect(self.row)
  self.settings=Settings(skills_config=(self.row,),mcp_servers=mcp_registration({'openai_docs':{'url':URL,'enabled_tools':[SEARCH]}}))
  self.s=Service(self.settings,store=Store(self.root/'db'));self.addCleanup(self.s.store.close);self.cid=self.s.create()['id']
 def request(self):return {'id':NAME,'bundle_hash':self.bundle['bundle_hash'],'revision':self.s.snapshot(self.cid)['revision']}
 def start(self,key=None,**kw):
  with patch('mini_codex_backend.service.Thread'):
   return self.s.get_run(self.s.start(self.cid,'Use docs-research',key or str(uuid4()),mcp_ids=['openai_docs'],skill=kw.pop('skill',self.request()),**kw)['id'])
 def agent(self):
  a=object.__new__(Agents);a.api=Mock();a.settings=self.settings;return a
 def data(self,r,**kw):
  from mini_codex_backend.local_tools import local_agent_options
  return {'id':r.session_id or 'session-1','status':'idle','environment':{'type':'openai_hosted','id':'env-1','skills':[{'type':'inline','name':NAME,'description':self.bundle['description']}]},'review':r.approval_requested,'spend_control':{'limit':100},'agent':local_agent_options(r,creating=True),**kw}
 def test_config_subset_and_private_path(self):
  p=self.root/'config.toml';p.write_text('[[skills.config]]\npath='+json.dumps(self.row['path'])+'\nenabled=true\n')
  s=load_settings(p,env={});self.assertEqual(s.skills_config,(self.row,));self.assertNotIn('skills_config',s.public());self.assertNotIn(self.row['path'],json.dumps(available(s)))
  for value in ({'config':[{'path':'relative/SKILL.md'}]},{'config':[{'path':str(self.path)}]},{'config':[self.row,self.row]},{'config':[dict(self.row,unknown='secret')]}):
   with self.assertRaises(ValueError):registration(value)
  self.assertEqual(registration({}),())
 def test_disabled_never_reads_and_missing_does_not_block_chat(self):
  with patch('mini_codex_backend.skills.inspect') as read:
   self.assertFalse(available(replace(self.settings,skills_config=())));read.assert_not_called()
  self.assertFalse(available(replace(self.settings,skills_config=({'path':'/missing/SKILL.md','enabled':False},)))[0]['available'])
  self.assertFalse(available(replace(self.settings,skills_config=({'path':'/missing/SKILL.md','enabled':True},)))[0]['available'])
 def test_deterministic_zip_layout_and_manifest(self):
  again=inspect(self.row);self.assertEqual(self.bundle,again)
  with zipfile.ZipFile(io.BytesIO(again['bytes']))as z:self.assertEqual(z.namelist(),['docs-research/SKILL.md','docs-research/references/report-template.md'])
 def test_files_and_yaml_rejected(self):
  original=(self.path/'SKILL.md').read_bytes()
  for bad in (b'not yaml',b'---\nname: docs-research\ndescription: !!python/object:bad {}\n---\n',b'---\nname: docs-research\nname: docs-research\ndescription: x\n---\n',b'---\nname: docs-research\ndescription: x\nextra: true\n---\n',b'\xff',b'x'*32769):
   (self.path/'SKILL.md').write_bytes(bad)
   with self.assertRaises(Exception):inspect(self.row)
  (self.path/'SKILL.md').write_bytes(original)
  for name in ('.env','script.py','MCP.json'):
   p=self.path/name;p.write_text('secret')
   with self.assertRaises(ValueError):inspect(self.row)
   p.unlink()
  (self.path/'references/report-template.md').unlink()
  (self.path/'references/report-template.md').symlink_to(self.path/'SKILL.md')
  with self.assertRaises(ValueError):inspect(self.row)
 def test_selection_revision_dependency_and_no_api(self):
  with self.assertRaises(RequestError):self.s.skill_selection(self.cid,NAME,self.bundle['bundle_hash'],99)
  self.s.mcp_selection(self.cid,['openai_docs']);c=self.s.skill_selection(self.cid,NAME,self.bundle['bundle_hash'],self.s.snapshot(self.cid)['revision']);self.assertEqual(c['skill_selection']['id'],NAME)
  with self.assertRaises(RequestError):self.s.mcp_selection(self.cid,[])
  self.s.skill_selection(self.cid,None,None,c['revision']);self.assertIsNone(self.s.snapshot(self.cid)['skill_selection'])
 def test_atomic_bundle_binding_dedup_conflict(self):
  request=self.request();key=str(uuid4());r=self.start(key,skill=request)
  self.assertEqual(self.s.store.skill_bundle(r.skill['bundle_hash'])['bytes'],self.bundle['bytes']);self.assertFalse(r.coding_task);self.assertEqual(r.approval_requested,'auto_review');self.assertEqual(r.artifact_state,'not_requested')
  with patch('mini_codex_backend.service.Thread'):
   self.assertEqual(self.s.start(self.cid,r.prompt,key,mcp_ids=['openai_docs'],skill=request)['id'],r.id)
   with self.assertRaises(RequestError):self.s.start(self.cid,r.prompt,key,mcp_ids=['openai_docs'],skill=None)
 def test_db_error_rolls_back_bundle_and_dispatch(self):
  with patch.object(self.s.store,'_save',side_effect=sqlite3.OperationalError()),patch('mini_codex_backend.service.Thread')as thread:
   with self.assertRaises(sqlite3.Error):self.start()
   thread.assert_not_called()
  self.assertEqual(self.s.store.db.execute('SELECT count(*) FROM skill_bundles').fetchone()[0],0)
  self.assertEqual(self.s.snapshot(self.cid)['runs'],[])
 def test_native_prepare_does_not_input_before_confirmation(self):
  a=self.agent();r=self.start(review='none');data=self.data(r)
  a.api.create.return_value.to_dict.return_value=data;a.api.retrieve.return_value.to_dict.return_value=data
  sid,messages,env=a.skill_input(self.s,r,[]);self.assertEqual(sid,'session-1');self.assertEqual(messages[0]['content'][0]['text'],r.prompt)
  kwargs=a.api.create.call_args.kwargs;self.assertNotIn('input',kwargs);self.assertEqual(kwargs['review'],'none');self.assertEqual(kwargs['metadata']['mini_codex_skill_operation'],r.id)
  packed=base64.b64decode(kwargs['environment']['skills'][0]['source']['data']);self.assertEqual(packed,self.bundle['bytes']);self.assertEqual(r.budget['input_keys'],[])
  a.api.stream.assert_not_called();self.assertEqual(r.skill_state,'installed')
 def test_install_mismatch_blocks(self):
  a=self.agent();r=self.start();data=self.data(r);data['environment']['skills']=[];a.api.create.return_value.to_dict.return_value=data;a.api.retrieve.return_value.to_dict.return_value=data
  with self.assertRaises(SkillError):a.skill_input(self.s,r,[])
  a.api.stream.assert_not_called();self.assertEqual(r.budget['input_keys'],[])
 def test_ambiguous_create_never_recreates(self):
  a=self.agent();r=self.start();a.api.create.side_effect=TimeoutError()
  with self.assertRaises(TimeoutError):a.skill_input(self.s,r,[])
  with self.assertRaises(SkillError):a.skill_input(self.s,r,[])
  self.assertEqual(a.api.create.call_count,1)
 def test_bound_followup_frozen_bytes_and_direct_bypass_rejected(self):
  r=self.start();self.s.update(r,session_id='s',skill_state='installed',status='completed')
  for action in (lambda:self.s.mcp_selection(self.cid,[]),lambda:self.s.skill_selection(self.cid,None,None,self.s.snapshot(self.cid)['revision']),lambda:self.start(skill=None)):
   with self.assertRaises(RequestError):action()
  (self.path/'references/report-template.md').write_text('new template')
  follow=self.start();self.assertEqual(follow.skill['bundle_hash'],r.skill['bundle_hash']);self.assertEqual(self.s.store.skill_bundle(follow.skill['bundle_hash'])['bytes'],self.bundle['bytes'])
 def test_prepared_recovery_queries_only_then_explicit_continue(self):
  r=self.start();self.s.update(r,session_id='session-1',skill_state='installed',status='unknown')
  a=self.agent();a.api.retrieve.return_value.to_dict.return_value=self.data(r);a.api.turns.list.return_value=[]
  a.reconcile(self.s,r);self.assertEqual(r.skill_state,'ready_to_resume');a.api.create.assert_not_called();a.api.stream.assert_not_called()
  self.s.runner=a
  with patch('mini_codex_backend.skills.Thread') as thread:self.s.resume_skill(r.id);thread.assert_called_once()
  self.assertEqual(r.status,'queued')
  with self.assertRaises(RequestError):self.s.resume_skill(r.id)
 def test_cancel_prepared_is_not_remote_turn_cancellation(self):
  r=self.start();self.s.update(r,session_id='s',skill_state='installed',status='unknown');self.s.runner=Mock()
  self.s.cancel(r.id);self.assertEqual(r.skill_state,'preparation_cancelled');self.assertEqual(r.submission_state,'prepared');self.s.runner.cancel.assert_not_called()
 def test_skill_read_redacts_content_and_fixture_label(self):
  r=self.start();self.s.fixture_skill(r);self.assertTrue(r.skill_read['fixture']);self.assertNotIn('fixture-private-content',json.dumps(r.public()));self.assertEqual(r.status,'completed')
 def test_legacy_migration_version_and_json_unchanged(self):
  before=self.s.snapshot(self.cid);self.s.store.db.executescript('DROP TABLE skill_bundles; PRAGMA user_version=3;')
  store=Store(self.root/'db');self.addCleanup(store.close);self.assertEqual(store.db.execute('PRAGMA user_version').fetchone()[0],4);self.assertEqual(Service(self.settings,store=store).snapshot(self.cid),before)
 def test_review_shared_predicate_and_legacy_state(self):
  from mini_codex_backend.approval import state
  r=self.start();self.s.update(r,session_id='s');a=self.agent();data=self.data(r);a.api.retrieve.return_value.to_dict.return_value=data
  self.s.set_budget(r,created_by_run=True);self.assertTrue(a.confirm_settings(self.s,r,require_idle=True));self.assertEqual(state(r.public())[0],'confirmed');self.assertFalse(r.coding_task)

 def test_migration_failure_rolls_back_schema_and_version(self):
  original=sqlite3.connect
  self.s.store.db.executescript('DROP TABLE skill_bundles;PRAGMA user_version=3;')
  class Broken(sqlite3.Connection):
   def executescript(self,script):return super().executescript(script.replace('COMMIT;','SELECT * FROM unavailable_migration_table;COMMIT;'))
  def connect(*args,**kw):return original(*args,**kw,factory=Broken)
  with patch('mini_codex_backend.storage.sqlite3.connect',side_effect=connect):
   with self.assertRaises(sqlite3.Error):Store(self.root/'db')
  connection=original(self.root/'db/mini-codex.sqlite3');self.addCleanup(connection.close)
  self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0],3)
  self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='skill_bundles'").fetchone())

 def test_sdk_serializes_native_zip_no_prompt_fallback(self):
  import httpx2
  from openai import OpenAI
  seen=[]
  def respond(request):seen.append(json.loads(request.content));return httpx2.Response(200,json={'id':'session-1','status':'idle'})
  bundle=self.bundle
  with OpenAI(api_key='synthetic',http_client=httpx2.Client(transport=httpx2.MockTransport(respond))) as client:
   client.beta.agents.sessions.create(environment={'type':'openai_hosted','skills':[{'type':'inline','name':NAME,'description':bundle['description'],'source':{'type':'base64','media_type':'application/zip','data':base64.b64encode(bundle['bytes']).decode()}}]},agent={'model':'gpt-6-astra'},review='auto_review')
  self.assertNotIn('input',seen[0]);self.assertEqual(seen[0]['environment']['skills'][0]['name'],NAME)

 def test_false_read_command_does_not_prove_skill_use(self):
  r=self.start();self.s.update(r,session_id='s',turn_id='t')
  self.s.record_item(r,{'id':'i','turn_id':'t','type':'command_execution','command':'echo SKILL.md','exit_code':0,'status':'completed','output':'not a read'},'history')
  # Arbitrary text mentioning a filename is never sufficient evidence.
  self.assertIsNone(r.skill_read)

 def test_unavailable_registration_blocks_followup(self):
  r=self.start();self.s.update(r,session_id='s',status='completed',skill_state='installed');self.s.settings=replace(self.settings,skills_config=())
  with self.assertRaises(RequestError):self.start()
  self.assertEqual(self.s.snapshot(self.cid)['runs'][0]['id'],r.id)

 def test_followup_prepared_recovery_excludes_prior_turn(self):
  r=self.start();self.s.update(r,session_id='session-1',turn_id='turn-old',status='completed',skill_state='installed')
  follow=self.start();self.s.update(follow,session_id='session-1',status='unknown')
  a=self.agent();a.api.retrieve.return_value.to_dict.return_value=self.data(follow)
  a.api.turns.list.return_value=[type('Turn',(),{'id':'turn-old','subagent_id':None})()]
  a.reconcile_skill(self.s,follow);self.assertEqual(follow.skill_state,'ready_to_resume');a.api.stream.assert_not_called()

 def test_real_read_requires_exact_manifest_bytes(self):
  r=self.start();self.s.update(r,session_id='s',turn_id='t')
  raw=(self.path/'SKILL.md').read_text()
  for idx,value in enumerate(('fake',raw)):
   self.s.record_item(r,{'id':str(idx),'turn_id':'t','type':'command_execution','command':'cat /workspace/.managed-agents/skills/docs-research/SKILL.md','exit_code':0,'status':'completed','output':value},'history')
   if idx==0:self.assertIsNone(r.skill_read)
  self.assertEqual(r.skill_read['source'],'history');self.assertNotIn(raw,json.dumps(r.public()))

 def test_corrupt_stored_zip_is_never_used(self):
  r=self.start()
  self.s.store.db.execute('UPDATE skill_bundles SET content=?',(b'corrupt',));self.s.store.db.commit()
  with self.assertRaises(sqlite3.DatabaseError):self.s.store.skill_bundle(r.skill['bundle_hash'])

 def test_resume_requires_still_registered_skill_and_dependency(self):
  r=self.start();self.s.update(r,session_id='s',skill_state='ready_to_resume',status='unknown');self.s.runner=Mock();self.s.settings=replace(self.settings,skills_config=())
  with self.assertRaises(RequestError):self.s.resume_skill(r.id)
  self.assertEqual(r.status,'unknown');self.s.runner.api.stream.assert_not_called()

 def test_named_pipe_is_rejected_without_blocking_inspection(self):
  import os,subprocess,sys
  target=self.path/'references/report-template.md';target.unlink();os.mkfifo(target)
  script="from mini_codex_backend.skills import inspect; import sys;\ntry: inspect({'path':sys.argv[1],'enabled':True})\nexcept ValueError: sys.exit(0)\nelse: sys.exit(1)"
  try:result=subprocess.run([sys.executable,'-c',script,self.row['path']],capture_output=True,timeout=2)
  except subprocess.TimeoutExpired:self.fail('inspection blocked on a non-regular file')
  self.assertEqual(result.returncode,0)

 def test_environment_binding_mismatch_never_overwrites_original(self):
  r=self.start();self.s.update(r,session_id='session-1',environment_id='env-original')
  a=self.agent()
  with self.assertRaises(SkillError):a.confirm_skill(self.s,r,self.data(r))
  self.assertEqual(r.environment_id,'env-original')
  self.s.update(r,environment_id='env-1')
  for invalid in (None,[],[{'type':'inline','name':NAME,'description':self.bundle['description']}]*2):
   data=self.data(r);data['environment']['skills']=invalid
   with self.assertRaises(SkillError):a.confirm_skill(self.s,r,data)

 def test_followup_retains_previous_environment_before_preflight(self):
  old=self.start();self.s.update(old,status='completed',session_id='session-1',environment_id='env-original',skill_state='installed')
  r=self.start();a=self.agent();a.api.retrieve.return_value.to_dict.return_value=self.data(r)
  with self.assertRaises(SkillError):a.skill_input(self.s,r,self.s.snapshot(self.cid)['runs'][:-1])
  self.assertEqual(r.environment_id,'env-original');a.api.stream.assert_not_called();a.api.create.assert_not_called()

 def test_cancelled_preparation_is_not_resurrected_by_late_lookup(self):
  r=self.start();self.s.update(r,session_id='session-1',status='unknown',environment_id='env-1')
  a=self.agent()
  def retrieve(*args,**kw):self.s.cancel(r.id);return type('Response',(),{'to_dict':lambda _:self.data(r)})()
  a.api.retrieve.side_effect=retrieve;a.api.turns.list.return_value=[]
  a.reconcile_skill(self.s,r)
  self.assertEqual(r.status,'cancelled');self.assertEqual(r.skill_state,'preparation_cancelled')

 def test_preparation_and_submission_have_atomic_cancel_boundary(self):
  from threading import Thread
  r=self.start();self.s.update(r,status='running',session_id='session-1',environment_id='env-1')
  a=self.agent();a.skill_input=Mock(return_value=('session-1',[{'role':'user','content':[]}],None));a.confirm_settings=Mock(return_value=True)
  a.api.turns.list.return_value=[];a.api.stream.return_value.__enter__=Mock(return_value=iter([]));a.api.stream.return_value.__exit__=Mock(return_value=False)
  a.recover=Mock(return_value='cancelled');a.reconcile_steering=Mock();a.collect_progress=Mock();self.s.confirm_budget=Mock()
  original=self.s.authorize_budget_input;threads=[];seen=[]
  def cancel():self.s.cancel(r.id);seen.append(r.submission_state)
  def authorize(*args):
   original(*args);thread=Thread(target=cancel);threads.append(thread);thread.start();thread.join(.1)
  with patch.object(self.s,'authorize_budget_input',side_effect=authorize):a.execute(self.s,r)
  for thread in threads:thread.join(2)
  self.assertEqual(seen,['submitting'])

 def test_post_update_confirmation_rechecks_bound_environment(self):
  r=self.start();self.s.update(r,session_id='session-1',environment_id='env-original');self.s.set_budget(r,created_by_run=True)
  a=self.agent();a.api.retrieve.return_value.to_dict.return_value=self.data(r)
  with self.assertRaises(SkillError):a.confirm_settings(self.s,r,require_idle=True)
  self.assertEqual(r.environment_id,'env-original');a.api.stream.assert_not_called()

 def test_confirmation_rejects_foreign_session_identity(self):
  r=self.start();self.s.update(r,session_id='session-1',environment_id='env-1');a=self.agent();data=self.data(r);data['id']='foreign-session'
  with self.assertRaises(SkillError):a.confirm_skill(self.s,r,data)
  self.assertEqual(r.environment_id,'env-1')

 def test_run_keeps_skill_specific_preflight_failure_without_input(self):
  r=self.start();self.s.update(r,session_id='session-1',environment_id='env-original');self.s.set_budget(r,created_by_run=True)
  a=self.agent();a.skill_input=Mock(return_value=('session-1',[{'role':'user','content':[]}],None));a.api.retrieve.return_value.to_dict.return_value=self.data(r)
  a.run(self.s,r)
  self.assertEqual(r.error,'skillUnconfirmed');self.assertEqual(r.status,'unknown');self.assertEqual(r.environment_id,'env-original');self.assertEqual(r.budget['input_keys'],[]);a.api.stream.assert_not_called()

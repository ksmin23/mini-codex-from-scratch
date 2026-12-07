import base64,hashlib,json,os,tempfile,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from mini_codex_backend.config import Settings
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.local_patches import replace_file

b64=lambda raw:base64.b64encode(raw).decode()
sha=lambda raw:None if raw is None else hashlib.sha256(raw).hexdigest()

class LocalPatchTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);self.root=self.home/'source';self.root.mkdir();(self.root/'nested').mkdir()
  for path,raw in [('app.py',b'old\n'),('nested/delete.txt',b'delete\n')]: (self.root/path).write_bytes(raw)
  self.s=Service(Settings(),store=Store(self.home/'db'));self.addCleanup(self.s.store.close);self.p=self.s.project('Patch',str(self.root));self.cid=self.s.create(self.p['id'])['id'];rev=self.s.folder_review(self.p['id']);self.snap=self.s.confirm_snapshot(self.p['id'],rev['id'],['app.py','nested/delete.txt'],str(uuid4()))
  with patch('mini_codex_backend.service.Thread'):self.r=self.s.get_run(self.s.start(self.cid,'fix',str(uuid4()),snapshot_id=self.snap['id'],coding_task=True)['id'])
  self.s.update(self.r,status='completed',coding_state='passed')
  self.bodies={'app.py':b64(b'new\n'),'nested/add.txt':b64(b'add\n')};self.prepare_source()
 def prepare_source(self,changes=None,bodies=None):
  changes=changes or [{'path':'app.py','before_sha256':sha(b'old\n'),'after_sha256':sha(b'new\n')},{'path':'nested/delete.txt','before_sha256':sha(b'delete\n'),'after_sha256':None},{'path':'nested/add.txt','before_sha256':None,'after_sha256':sha(b'add\n')}]
  self.s.save_patch_source(self.r,{'changes':changes,'diff':'synthetic test diff'},bodies or self.bodies)
 def review(self):return self.s.review_patch(self.r.id)
 def apply(self,p,**kw):return self.s.apply_patch(self.r.id,p['token'],True,**kw)
 def test_review_no_writes_and_confirmation_required(self):
  p=self.review();self.assertEqual(p['state'],'reviewed');self.assertEqual((self.root/'app.py').read_bytes(),b'old\n');self.assertNotIn('files',p)
  for confirm in (False,None,'true',1):
   with self.assertRaises(RequestError):self.s.apply_patch(self.r.id,p['token'],confirm)
  self.assertEqual((self.root/'app.py').read_bytes(),b'old\n')
 def test_add_modify_delete_and_idempotent_restore(self):
  p=self.review();self.assertEqual(self.apply(p)['state'],'applied');self.assertEqual((self.root/'app.py').read_bytes(),b'new\n');self.assertFalse((self.root/'nested/delete.txt').exists());self.assertEqual((self.root/'nested/add.txt').read_bytes(),b'add\n')
  self.assertEqual(self.apply(p)['state'],'applied');self.assertEqual(self.apply(p,restore=True)['state'],'rolled_back');self.assertEqual((self.root/'app.py').read_bytes(),b'old\n');self.assertFalse((self.root/'nested/add.txt').exists());self.assertEqual(self.apply(p,restore=True)['state'],'rolled_back')
 def test_conflict_after_review_never_writes(self):
  p=self.review();(self.root/'app.py').write_bytes(b'user\n')
  with self.assertRaises(RequestError):self.apply(p)
  self.assertEqual((self.root/'app.py').read_bytes(),b'user\n');self.assertTrue((self.root/'nested/delete.txt').exists())
 def test_add_collision_and_wrong_token(self):
  p=self.review();(self.root/'nested/add.txt').write_bytes(b'user\n')
  with self.assertRaises(RequestError):self.apply(p)
  with self.assertRaises(RequestError):self.s.apply_patch(self.r.id,'wrong',True)
  self.assertEqual((self.root/'app.py').read_bytes(),b'old\n')
 def test_connection_changed_blocks_review_and_apply(self):
  p=self.review();other=self.home/'other';other.mkdir();self.s.folder_change(self.p['id'],str(other),self.p['folder_revision'])
  with self.assertRaises(RequestError):self.apply(p)
  self.assertEqual((self.root/'app.py').read_bytes(),b'old\n')
 def test_links_and_directory_replacement_are_rejected(self):
  for kind in ('symbolic','hard'):
   with self.subTest(kind=kind):
    p=self.review();(self.root/'app.py').unlink();outside=self.home/('outside-'+kind);outside.write_bytes(b'old\n')
    if kind=='symbolic':(self.root/'app.py').symlink_to(outside)
    else:os.link(outside,self.root/'app.py')
    with self.assertRaises(RequestError):self.apply(p)
    self.assertEqual(outside.read_bytes(),b'old\n');(self.root/'app.py').unlink();(self.root/'app.py').write_bytes(b'old\n')
  p=self.review();(self.root/'nested').rename(self.root/'moved');(self.root/'nested').symlink_to(self.root/'moved',target_is_directory=True)
  with self.assertRaises(RequestError):self.apply(p)
 def test_path_escape_and_secret_files_are_rejected(self):
  for path in ('../escape','/tmp/escape','nested/../escape','.env','nested/.git/config','key.pem','app.py\\escape'):
   with self.subTest(path=path):
    with self.s.store.db:self.s.store.db.execute('DELETE FROM patch_sources WHERE run_id=?',(self.r.id,))
    self.prepare_source([{'path':path,'before_sha256':None,'after_sha256':sha(b'text')}],{path:b64(b'text')})
    self.assertEqual(self.review()['state'],'conflict')
 def test_interrupted_write_restarts_with_explicit_recovery(self):
  p=self.review()
  def crash(*args):replace_file(*args);raise OSError('simulated loss after publication')
  with patch('mini_codex_backend.local_patches.replace_file',side_effect=crash):self.assertEqual(self.apply(p)['state'],'recovery_required')
  self.assertEqual((self.root/'app.py').read_bytes(),b'new\n')
  # Simulate a process dying with a durable applying record, before its last save.
  journal=self.s._load_patch(self.r.id);journal['state']='applying';self.s._save_patch(journal)
  restored=Service(Settings(),store=self.s.store);self.assertEqual(restored.patch_status(self.r.id)['state'],'recovery_required');self.assertEqual((self.root/'app.py').read_bytes(),b'new\n')
  self.assertEqual(restored.apply_patch(self.r.id,p['token'],True,restore=True)['state'],'rolled_back');self.assertEqual((self.root/'app.py').read_bytes(),b'old\n')
 def test_recovery_preserves_unrelated_user_edit(self):
  p=self.review();self.apply(p);(self.root/'app.py').write_bytes(b'user\n')
  with self.assertRaises(RequestError):self.apply(p,restore=True)
  self.assertEqual((self.root/'app.py').read_bytes(),b'user\n')
 def test_stop_between_files_and_restore(self):
  p=self.review()
  def stop(*args):replace_file(*args);self.s.stop_patch(self.r.id)
  with patch('mini_codex_backend.local_patches.replace_file',side_effect=stop):self.assertEqual(self.apply(p)['state'],'recovery_required')
  self.assertEqual(self.apply(p,restore=True)['state'],'rolled_back')
 def test_changed_bytes_at_publish_do_not_truncate(self):
  p=self.review()
  def change(*args):
   (self.root/'app.py').write_bytes(b'late change\n');replace_file(*args)
  with patch('mini_codex_backend.local_patches.replace_file',side_effect=change):self.assertEqual(self.apply(p)['state'],'recovery_required')
  self.assertEqual((self.root/'app.py').read_bytes(),b'late change\n')
 def test_new_target_cannot_be_clobbered_at_publication(self):
  import mini_codex_backend.local_patches as module
  fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
  try:
   real=module.os.link
   def race(src,dst,**kw):
    (self.root/'new.txt').write_bytes(b'user');return real(src,dst,**kw)
   with patch.object(module.os,'link',side_effect=race),self.assertRaises(FileExistsError):replace_file(fd,'new.txt',None,b'new')
   self.assertEqual((self.root/'new.txt').read_bytes(),b'user')
  finally:os.close(fd)
 def test_missing_result_never_applies(self):
  with self.s.store.db:self.s.store.db.execute('DELETE FROM patch_sources')
  with self.assertRaises(RequestError):self.review()
 def test_changed_ignore_rules_and_missing_parent_are_blocked(self):
  p=self.review();(self.root/'.gitignore').write_text('app.py\n')
  with self.assertRaises(RequestError):self.apply(p)
  self.assertEqual((self.root/'app.py').read_bytes(),b'old\n');(self.root/'.gitignore').unlink()
  (self.root/'nested').rename(self.root/'elsewhere')
  self.assertEqual(self.review()['state'],'conflict')
 def test_read_only_file_is_not_replaced(self):
  p=self.review();(self.root/'app.py').chmod(0o444)
  try:
   with self.assertRaises(RequestError):self.apply(p)
   self.assertEqual((self.root/'app.py').read_bytes(),b'old\n')
  finally:(self.root/'app.py').chmod(0o644)
 def test_oversize_and_corrupt_hash_are_rejected_before_reading_target(self):
  for raw,bad in ((b'x'*262145,False),(b'ok',True)):
   with self.s.store.db:self.s.store.db.execute('DELETE FROM patch_sources WHERE run_id=?',(self.r.id,))
   self.prepare_source([{'path':'new.txt','before_sha256':None,'after_sha256':'bad' if bad else sha(raw)}],{'new.txt':b64(raw)})
   with self.assertRaises(RequestError):self.review()
   self.assertFalse((self.root/'new.txt').exists())
 def test_permission_changed_after_preflight_is_checked_at_publication(self):
  import stat
  import mini_codex_backend.local_patches as module
  p=self.review();sync=module.os.fsync;changed=[]
  def change(fd):
   if stat.S_ISREG(os.fstat(fd).st_mode) and not changed:
    (self.root/'app.py').chmod(0o444);changed.append(True)
   return sync(fd)
  try:
   with patch.object(module.os,'fsync',side_effect=change):self.assertEqual(self.apply(p)['state'],'recovery_required')
   self.assertTrue(changed);self.assertEqual((self.root/'app.py').read_bytes(),b'old\n')
  finally:(self.root/'app.py').chmod(0o644)
 def test_gitignore_named_text_file_can_be_reviewed_and_restored(self):
  with self.s.store.db:self.s.store.db.execute('DELETE FROM patch_sources WHERE run_id=?',(self.r.id,))
  self.prepare_source([{'path':'.gitignore','before_sha256':None,'after_sha256':sha(b'# comment\n')}],{'.gitignore':b64(b'# comment\n')})
  p=self.review();self.assertEqual(p['state'],'reviewed');self.assertEqual(self.apply(p)['state'],'applied');self.assertEqual(self.apply(p,restore=True)['state'],'rolled_back');self.assertFalse((self.root/'.gitignore').exists())
 def test_real_process_exit_between_link_and_unlink_is_recoverable(self):
  import subprocess,sys
  script="""
import os,sys
from mini_codex_backend.service import Service
from mini_codex_backend.config import Settings
from mini_codex_backend.storage import Store
import mini_codex_backend.local_patches as module
s=Service(Settings(),store=Store(sys.argv[1]));real=module.os.unlink
def crash(name,**kw):
 if name.startswith('.mini-codex-'):
  try:
   if os.stat(name,follow_symlinks=False,**kw).st_nlink==2:os._exit(77)
  except FileNotFoundError:pass
 return real(name,**kw)
module.os.unlink=crash
s.apply_patch(sys.argv[2],sys.argv[3],True,restore=sys.argv[4]=='restore')
"""
  for mode in ('apply','restore','gitignore'):
   with self.subTest(mode=mode):
    if mode=='gitignore':
     with self.s.store.db:self.s.store.db.execute('DELETE FROM patch_sources WHERE run_id=?',(self.r.id,))
     self.prepare_source([{'path':'.gitignore','before_sha256':None,'after_sha256':sha(b'# comment\n')}],{'.gitignore':b64(b'# comment\n')})
    p=self.review()
    if mode=='restore':self.assertEqual(self.apply(p)['state'],'applied')
    result=subprocess.run([sys.executable,'-c',script,str(self.home/'db'),self.r.id,p['token'],mode],env={**os.environ,'PYTHONPATH':str(Path(__file__).resolve().parents[1]/'src')},capture_output=True,timeout=20)
    self.assertEqual(result.returncode,77,result.stderr.decode())
    target=self.root/('.gitignore' if mode=='gitignore' else 'nested/delete.txt' if mode=='restore' else 'nested/add.txt')
    self.assertEqual(target.stat().st_nlink,2)
    restored=Service(Settings(),store=self.s.store);self.assertEqual(restored.patch_status(self.r.id)['state'],'recovery_required')
    self.assertEqual(restored.apply_patch(self.r.id,p['token'],True,restore=True)['state'],'rolled_back')
    self.assertEqual((self.root/'app.py').read_bytes(),b'old\n');self.assertEqual((self.root/'nested/delete.txt').read_bytes(),b'delete\n');self.assertFalse((self.root/'nested/add.txt').exists());self.assertFalse((self.root/'.gitignore').exists())
    self.assertFalse(list(self.root.rglob('.mini-codex-*')))
 def test_prospective_ignore_rules_cannot_block_their_own_recovery(self):
  for rule in (b'app.py\n',b'*\n'):
   with self.subTest(rule=rule):
    with self.s.store.db:self.s.store.db.execute('DELETE FROM patch_sources WHERE run_id=?',(self.r.id,))
    changes=[{'path':'.gitignore','before_sha256':None,'after_sha256':sha(rule)},{'path':'app.py','before_sha256':sha(b'old\n'),'after_sha256':sha(b'new\n')}]
    self.prepare_source(changes,{'.gitignore':b64(rule),'app.py':b64(b'new\n')});self.assertEqual(self.review()['state'],'conflict')
    self.assertFalse((self.root/'.gitignore').exists());self.assertEqual((self.root/'app.py').read_bytes(),b'old\n')
 def test_unpublished_partial_temp_after_process_exit_is_recoverable(self):
  import subprocess,sys
  script="""
import os,sys
from mini_codex_backend.service import Service
from mini_codex_backend.config import Settings
from mini_codex_backend.storage import Store
import mini_codex_backend.local_patches as module
s=Service(Settings(),store=Store(sys.argv[1]));real=module.os.fdopen
class Partial:
 def __init__(self,stream):self.stream=stream
 def __enter__(self):return self
 def __exit__(self,*args):return self.stream.__exit__(*args)
 def fileno(self):return self.stream.fileno()
 def write(self,data):
  self.stream.write(data[:1]);self.stream.flush();os.fsync(self.stream.fileno());os._exit(78)
module.os.fdopen=lambda *args,**kw:Partial(real(*args,**kw))
s.apply_patch(sys.argv[2],sys.argv[3],True,restore=sys.argv[4]=='restore')
"""
  for mode in ('apply','restore'):
   with self.subTest(mode=mode):
    p=self.review()
    if mode=='restore':self.assertEqual(self.apply(p)['state'],'applied')
    result=subprocess.run([sys.executable,'-c',script,str(self.home/'db'),self.r.id,p['token'],mode],env={**os.environ,'PYTHONPATH':str(Path(__file__).resolve().parents[1]/'src')},capture_output=True,timeout=20)
    self.assertEqual(result.returncode,78,result.stderr.decode());self.assertTrue(list(self.root.rglob('.mini-codex-*')))
    restored=Service(Settings(),store=self.s.store);self.assertEqual(restored.patch_status(self.r.id)['state'],'recovery_required')
    self.assertEqual(restored.apply_patch(self.r.id,p['token'],True,restore=True)['state'],'rolled_back')
    self.assertEqual((self.root/'app.py').read_bytes(),b'old\n');self.assertEqual((self.root/'nested/delete.txt').read_bytes(),b'delete\n');self.assertFalse((self.root/'nested/add.txt').exists());self.assertFalse(list(self.root.rglob('.mini-codex-*')))
 def test_intermediate_ignore_rule_state_is_checked_before_any_write(self):
  with self.s.store.db:self.s.store.db.execute('DELETE FROM patch_sources WHERE run_id=?',(self.r.id,))
  bodies={'.gitignore':b'nested/app.py\n','nested/.gitignore':b'!app.py\n','nested/app.py':b'new\n'}
  self.prepare_source([{'path':name,'before_sha256':None,'after_sha256':sha(raw)}for name,raw in bodies.items()],{name:b64(raw)for name,raw in bodies.items()})
  self.assertEqual(self.review()['state'],'conflict');self.assertFalse((self.root/'.gitignore').exists());self.assertFalse((self.root/'nested/.gitignore').exists())
 def test_recovery_does_not_remove_unrecognized_temp_or_user_change(self):
  for raw,user in ((b'not-prefix',b'old\n'),(b'n',b'user edit\n')):
   p=self.review();journal=self.s._load_patch(self.r.id);f=journal['files'][0];f['apply_temp']='.mini-codex-'+p['token']+'-0-apply';journal['state']='recovery_required';self.s._save_patch(journal)
   temp=self.root/f['apply_temp'];temp.write_bytes(raw);(self.root/'app.py').write_bytes(user)
   try:
    with self.assertRaises(RequestError):self.apply(p,restore=True)
    self.assertEqual(temp.read_bytes(),raw);self.assertEqual((self.root/'app.py').read_bytes(),user)
   finally:temp.unlink();(self.root/'app.py').write_bytes(b'old\n');journal['state']='rolled_back';self.s._save_patch(journal)
 def test_existing_database_adds_patch_tables_without_changing_old_runs(self):
  old=self.r.public()
  with self.s.store.db:
   self.s.store.db.execute('DROP TABLE local_patches');self.s.store.db.execute('DROP TABLE patch_sources')
  store=Store(self.home/'db');self.addCleanup(store.close);restored=Service(Settings(),store=store)
  self.assertEqual(restored.get_run(self.r.id).public(),old);self.assertEqual(restored.patch_status(self.r.id)['state'],'not_reviewed')
  with self.assertRaises(RequestError):restored.review_patch(self.r.id)
  self.assertEqual(store.db.execute('PRAGMA user_version').fetchone()[0],5)
 def test_no_local_shell_execution(self):
  with patch('subprocess.run',side_effect=AssertionError('no local commands')):
   self.assertEqual(self.apply(self.review())['state'],'applied')

class CodingSteeringTests(unittest.TestCase):
 setUp=LocalPatchTests.setUp
 prepare_source=LocalPatchTests.prepare_source
 def ready(self,mode='auto_review'):
  self.s.update(self.r,status='running',session_id='sess',turn_id='turn',snapshot_transfer='installed',approval_requested=mode,approval_confirmed=mode)
 def test_modes_use_same_run_and_key_without_replaying(self):
  for mode in ('auto_review','none'):
   self.ready(mode);key=str(uuid4())
   with patch('mini_codex_backend.steering.Thread'):
    message=self.s.steer(self.cid,self.r.id,'Only app.py; preserve greeting(name)',key,'sess','turn')
   self.s.dispatch_steering(self.r,message)
   self.assertEqual(message['actual_turn_id'],'turn');self.assertEqual(message['incorporation_state'],'unconfirmed')
   self.s.update(self.r,status='completed')
   self.assertEqual(self.s.steer(self.cid,self.r.id,message['text'],key,'sess','turn')['id'],message['id'])
   self.assertEqual(self.r.approval_requested,mode)
  self.assertEqual(len(self.s.steering_messages(self.r)),2)
 def test_nonrunning_policy_pending_or_wrong_target_never_dispatches(self):
  self.ready()
  for values in ({'status':'waiting_action'},{'status':'unknown'},{'status':'cancelling'},{'status':'completed'},{'snapshot_transfer':'installing'},{'approval_confirmed':None}):
   self.ready();self.s.update(self.r,**values)
   with self.assertRaises(RequestError),patch('mini_codex_backend.steering.Thread') as thread:
    self.s.steer(self.cid,self.r.id,'instruction',str(uuid4()),'sess','turn')
   thread.assert_not_called()
  self.ready()
  with self.assertRaises(RequestError):self.s.steer(self.cid,self.r.id,'instruction',str(uuid4()),'sess','wrong')
 def test_remote_policy_mismatch_is_not_a_steering_approval(self):
  from mini_codex_backend.agents import Agents
  from unittest.mock import Mock
  self.ready()
  with patch('mini_codex_backend.steering.Thread'):m=self.s.steer(self.cid,self.r.id,'change policy',str(uuid4()),'sess','turn')
  agent=Agents.__new__(Agents);agent.api=Mock();agent.api.retrieve.return_value.to_dict.return_value={'review':'none'}
  agent.steer(self.s,self.r,m);self.assertEqual(m['delivery_state'],'not_sent');self.assertEqual(m['error'],'approvalMismatch');agent.api.events.create.assert_not_called();agent.api.update.assert_not_called()
 def test_restart_preserves_coding_steering_reference(self):
  self.ready('none')
  with patch('mini_codex_backend.steering.Thread'):m=self.s.steer(self.cid,self.r.id,'Only app.py',str(uuid4()),'sess','turn')
  self.s.dispatch_steering(self.r,m);restored=Service(Settings(),store=self.s.store);saved=restored.steering_messages(restored.get_run(self.r.id))[0]
  self.assertEqual(saved['actual_turn_id'],'turn');self.assertEqual(saved['submission_key'],m['submission_key']);self.assertEqual(saved['incorporation_state'],'unconfirmed')

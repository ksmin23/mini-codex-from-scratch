import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
from mini_codex_backend.config import Settings
from mini_codex_backend.storage import Store
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.workspaces import MAX_FILE,MAX_TOTAL,scan

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);self.root=self.home/'source';self.root.mkdir()
        self.source('app.py','print("hello")\n');self.service=Service(Settings(),store=Store(self.home/'db'));self.addCleanup(lambda:self.service.store.close());self.p=self.service.project('Demo')
    def source(self,name,text):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text);return p
    def link(self):return self.service.folder_change(self.p['id'],str(self.root),0)
    def test_link_change_disconnect_restart_and_project_separation(self):
        p=self.link();cid=self.service.create(p['id'])['id'];other=self.service.project('Other');self.assertIsNone(other['folder'])
        self.service.select(p['id'],cid);self.assertEqual(p['folder_status'],'folderConnected')
        self.service.store.close();self.service=Service(Settings(),store=Store(self.home/'db'));self.assertEqual(self.service.workspace()['projects'][0],p)
        before=self.service.snapshot(cid);q=self.service.folder_change(p['id'],None,1);self.assertIsNone(q['folder']);self.assertEqual(q['folder_revision'],2)
        self.assertTrue((self.root/'app.py').exists());self.assertEqual(before,self.service.snapshot(cid))
        with self.assertRaises(RequestError):self.service.folder_change(p['id'],str(self.root),1)
    def test_create_with_folder_atomic_validation_and_transaction_failure(self):
        with self.assertRaises(RequestError):self.service.project('Bad',str(self.root/'missing'))
        self.assertEqual(len(self.service.store.projects()),1)
        self.service.store.db.execute("CREATE TRIGGER reject_folder BEFORE INSERT ON project_workspaces BEGIN SELECT RAISE(FAIL,'test'); END")
        with self.assertRaises(sqlite3.Error):self.service.project('Not saved',str(self.root))
        self.assertEqual(len(self.service.store.projects()),1)
    def test_unavailable_moved_replaced_or_permission_denied_keeps_record(self):
        p=self.link();self.root.rename(self.home/'moved');self.root.mkdir();self.assertEqual(self.service.workspace()['projects'][0]['folder_status'],'folderUnavailable')
        self.assertEqual(self.service.workspace()['projects'][0]['folder'],p['folder'])
        with self.assertRaises(RequestError):self.service.folder_review(p['id'])
    def test_gitignore_nested_negation_and_secret_link_binary_size_exclusions(self):
        self.source('.gitignore','*.log\n!keep.log\nignored/\n');self.source('a.log','ignore');self.source('keep.log','keep');self.source('ignored/file.py','ignore')
        self.source('sub/.gitignore','*.txt\n!keep.txt\n');self.source('sub/x.txt','ignored');self.source('sub/keep.txt','kept')
        self.source('.env.local','synthetic private value');self.source('.git/config','internal');self.source('api.py','key="sk-'+('a'*25)+'"')
        (self.root/'alias.py').symlink_to(self.root/'app.py');os.link(self.root/'app.py',self.root/'hard.py')
        (self.root/'a.bin').write_bytes(b'\xff\0');self.source('large.txt','x'*(MAX_FILE+1));self.link();review=self.service.folder_review(self.p['id']);rows={e['path']:e for e in review['entries']}
        self.assertEqual(rows['a.log']['reason'],'excludedIgnore');self.assertEqual(rows['keep.log']['reason'],'excludedType');self.assertNotIn('ignored/file.py',rows)
        self.assertEqual(rows['sub/x.txt']['reason'],'excludedIgnore');self.assertIsNone(rows['sub/keep.txt']['reason'])
        for n in ['.env.local','api.py']:self.assertEqual(rows[n]['reason'],'excludedSecret')
        for n in ['alias.py','hard.py','app.py']:self.assertEqual(rows[n]['reason'],'excludedLink')
        self.assertEqual(rows['a.bin']['reason'],'excludedType');self.assertEqual(rows['large.txt']['reason'],'excludedSize')
        saved=json.loads(self.service.store.db.execute('SELECT data FROM code_reviews').fetchone()[0]);self.assertNotIn('synthetic private value',json.dumps(saved));self.assertNotIn('.env.local',saved['bodies'])
    def test_review_bytes_selection_and_immutable_snapshot_restart(self):
        self.source('other.py','other');p=self.link();review=self.service.folder_review(p['id']);key=str(uuid4());result=self.service.confirm_snapshot(p['id'],review['id'],['app.py'],key)
        self.assertEqual(len(result['entries']),1);self.assertEqual(result['entries'][0]['sha256'],hashlib.sha256((self.root/'app.py').read_bytes()).hexdigest())
        self.assertEqual(self.service.confirm_snapshot(p['id'],review['id'],['app.py'],key),result)
        self.source('app.py','changed');self.service.store.close();self.service=Service(Settings(),store=Store(self.home/'db'))
        saved=json.loads(self.service.store.db.execute('SELECT data FROM code_snapshots').fetchone()[0]);self.assertEqual(base64.b64decode(saved['bodies']['app.py']),b'print("hello")\n')
        self.assertEqual(self.service.workspace()['projects'][0]['snapshot'],result)
        self.service.folder_change(p['id'],None,1);self.assertEqual(self.service.workspace()['projects'][0]['snapshot'],result)
    def test_changed_file_ignore_list_or_connection_rejects_confirmation(self):
        p=self.link()
        for name,text in [('app.py','changed'),('.gitignore','*.py\n'),('new.txt','new')]:
            review=self.service.folder_review(p['id']);self.source(name,text)
            with self.assertRaises(RequestError):self.service.confirm_snapshot(p['id'],review['id'],['app.py'],str(uuid4()))
        self.source('.gitignore','');review=self.service.folder_review(p['id']);self.service.folder_change(p['id'],str(self.root),1)
        with self.assertRaises(RequestError):self.service.confirm_snapshot(p['id'],review['id'],['app.py'],str(uuid4()))
        self.assertEqual(self.service.store.db.execute('SELECT count(*) FROM code_snapshots').fetchone()[0],0)
    def test_path_injection_wrong_project_secret_empty_and_duplicate_selection(self):
        self.source('.env','private');self.link();r=self.service.folder_review(self.p['id']);other=self.service.project('Other')
        for paths in [[],['../app.py'],['/etc/passwd'],['.env'],['app.py','app.py'],[True]]:
            with self.assertRaises(RequestError):self.service.confirm_snapshot(self.p['id'],r['id'],paths,str(uuid4()))
        with self.assertRaises(RequestError):self.service.confirm_snapshot(other['id'],r['id'],['app.py'],str(uuid4()))
    def test_confirmation_limits_selection_not_whole_review(self):
        for i in range(9):self.source(f'file{i}.txt','x'*MAX_FILE)
        self.link();r=self.service.folder_review(self.p['id']);names=[e['path']for e in r['entries'] if not e['reason']]
        with self.assertRaises(RequestError):self.service.confirm_snapshot(self.p['id'],r['id'],names,str(uuid4()))
        accepted=self.service.confirm_snapshot(self.p['id'],r['id'],['file0.txt'],str(uuid4()));self.assertEqual(accepted['total_bytes'],MAX_FILE)
    def test_real_git_tracked_secret_still_excluded_and_count_limit(self):
        import subprocess
        subprocess.run(['git','init','-q',str(self.root)],check=True,capture_output=True)
        self.source('.env.local','synthetic test credential')
        subprocess.run(['git','-C',str(self.root),'add','-f','.env.local'],check=True,capture_output=True)
        for i in range(200):self.source(f'empty{i:03}.py','')
        self.link();r=self.service.folder_review(self.p['id']);allowed=[e['path'] for e in r['entries'] if not e['reason']]
        self.assertEqual(len(allowed),201)
        self.assertEqual(next(e for e in r['entries'] if e['path']=='.env.local')['reason'],'excludedSecret')
        with self.assertRaises(RequestError):self.service.confirm_snapshot(self.p['id'],r['id'],allowed,str(uuid4()))
        saved=self.service.confirm_snapshot(self.p['id'],r['id'],allowed[:200],str(uuid4()));self.assertEqual(len(saved['entries']),200)
        import mini_codex_backend.workspaces as work
        with patch.object(work,'MAX_ENTRIES',3):
            with self.assertRaises(RequestError):self.service.folder_review(self.p['id'])

    def test_malformed_ignore_rules_return_stable_error_without_partial_review(self):
        self.link()
        for contents in ['!\n','trailing\\']:
            self.source('.gitignore',contents)
            with self.assertRaises(RequestError) as caught:self.service.folder_review(self.p['id'])
            self.assertEqual(caught.exception.status,422)
            self.assertEqual(caught.exception.code,'ignoreRulesInvalid')
            self.assertNotIn(contents,str(caught.exception))
        self.assertEqual(self.service.store.db.execute('SELECT count(*) FROM code_reviews').fetchone()[0],0)

    def test_file_size_uses_captured_bytes_when_file_changes_before_open(self):
        self.link()
        import mini_codex_backend.workspaces as work
        real=work.read_at;changed=False
        def before_read(fd,path):
            nonlocal changed
            if path=='app.py' and not changed:
                self.source('app.py','new and longer stable captured bytes\n');changed=True
            return real(fd,path)
        with patch.object(work,'read_at',side_effect=before_read):r=self.service.folder_review(self.p['id'])
        row=next(e for e in r['entries']if e['path']=='app.py')
        self.assertEqual(row['size'],len((self.root/'app.py').read_bytes()))
        saved=self.service.confirm_snapshot(self.p['id'],r['id'],['app.py'],str(uuid4()))
        self.assertEqual(saved['total_bytes'],row['size'])

    def test_file_permission_and_mid_read_change_do_not_publish(self):
        self.link();(self.root/'app.py').chmod(0)
        with self.assertRaises(RequestError):self.service.folder_review(self.p['id'])
        (self.root/'app.py').chmod(0o600)
        import mini_codex_backend.workspaces as work
        real=work.read_at;count=0
        def changing(fd,path):
            nonlocal count
            data=real(fd,path);count+=1
            if count==1:self.source('app.py','concurrent')
            return data
        with patch.object(work,'read_at',side_effect=changing):
            with self.assertRaises(RequestError):self.service.folder_review(self.p['id'])
        self.assertEqual(self.service.store.db.execute('SELECT count(*) FROM code_reviews').fetchone()[0],0)
    def test_symlink_gitignore_is_not_read_and_snapshot_key_conflict(self):
        (self.root/'.gitignore').symlink_to(self.home/'private');self.link();r=self.service.folder_review(self.p['id']);key=str(uuid4())
        self.assertEqual(next(e for e in r['entries']if e['path']=='.gitignore')['reason'],'excludedLink')
        self.service.confirm_snapshot(self.p['id'],r['id'],['app.py'],key)
        with self.assertRaises(RequestError):self.service.confirm_snapshot(self.p['id'],'wrong',['app.py'],key)
    def test_old_schema_migrates_without_changing_project_or_chat(self):
        cid=self.service.create(self.p['id'])['id'];self.service.store.db.executescript('DROP TABLE code_snapshots; DROP TABLE code_reviews; DROP TABLE project_workspaces; PRAGMA user_version=2;');before=self.service.snapshot(cid)
        self.service.store.close();self.service=Service(Settings(),store=Store(self.home/'db'));self.assertEqual(self.service.snapshot(cid),before);self.assertIsNone(self.service.workspace()['projects'][0]['folder'])
        self.assertEqual(self.service.store.db.execute('PRAGMA user_version').fetchone()[0],4)


import test_http_contract as http_contract
class WorkspaceHttpTests(unittest.TestCase):
    setUpClass=classmethod(http_contract.HttpContractTests.setUpClass.__func__)
    tearDownClass=classmethod(http_contract.HttpContractTests.tearDownClass.__func__)
    call=http_contract.HttpContractTests.call
    def test_folder_review_snapshot_contract_and_forbidden_origin(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,'app.py').write_text('hello\n')
            status,_,body=self.call('POST','/api/projects',json.dumps({'name':'HTTP folder','folder':folder}).encode());self.assertEqual(status,201);p=json.loads(body)
            base='/api/projects/'+p['id']
            status,_,_=self.call('POST',base+'/review',b'{}',Origin='https://untrusted.example');self.assertEqual(status,403)
            status,_,body=self.call('POST',base+'/review',b'{}');self.assertEqual(status,201);r=json.loads(body);self.assertNotIn('bodies',r)
            payload={'review_id':r['id'],'paths':['app.py'],'request_id':str(uuid4())}
            status,_,body=self.call('POST',base+'/snapshots',json.dumps(payload).encode());self.assertEqual(status,201);saved=json.loads(body);self.assertNotIn('bodies',saved)
            status,_,body=self.call('GET',base+'/snapshots');self.assertEqual(status,200);self.assertEqual(json.loads(body),[saved])
            status,_,_=self.call('GET','/api/workspace/fixture-folder');self.assertEqual(status,409)
            status,_,_=self.call('POST',base+'/snapshots',json.dumps({**payload,'review_id':{}}).encode());self.assertEqual(status,400)
            Path(folder,'.gitignore').write_text('!\n')
            count=self.server.service.store.db.execute('SELECT count(*) FROM code_reviews').fetchone()[0]
            status,_,body=self.call('POST',base+'/review',b'{}');self.assertEqual(status,422);self.assertEqual(json.loads(body),{'error':'ignoreRulesInvalid'})
            self.assertEqual(self.server.service.store.db.execute('SELECT count(*) FROM code_reviews').fetchone()[0],count)

if __name__=='__main__':unittest.main()

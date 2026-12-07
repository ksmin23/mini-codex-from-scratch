import base64
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import MagicMock,patch
from uuid import uuid4
from mini_codex_backend.config import Settings
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.agents import Agents
from mini_codex_backend.documents import MEMO,OUTPUT,MAX_OUTPUT
from test_lab01 import wait_run
import test_http_contract


def settled(service,run):
    end=time.monotonic()+5
    while run.artifact_state in ('pending','fetching') and time.monotonic()<end:time.sleep(.01)
    return run


class Immediate:
    def run(self,s,r):
        s.update(r,session_id='s-'+r.conversation_id,turn_id='t-'+r.id,environment_id='env' if r.environment_type=='openai_hosted' else None,
                 text='previous public answer',submission_state='submitted',status='completed')


class DocumentTests(unittest.TestCase):
    def test_upload_validation_binding_and_idempotency(self):
        s=Service(Settings(),Immediate());cid=s.create()['id']
        for name,text in [('../x.txt','x'),('x\\y.md','x'),('x.pdf','x'),('x\n.txt','x'),('x.txt','\0'),('x.md',''),('x.txt','x'*65537)]:
            with self.assertRaises(RequestError):s.stage_attachment(name,text)
        a=s.stage_attachment('회의.txt',MEMO);self.assertNotIn('text',a)
        key=str(uuid4());r=s.start(cid,'make email',key,attachment_ids=[a['id']]);run=wait_run(s,r['id'])
        self.assertEqual(s.start(cid,'make email',key,attachment_ids=[a['id']])['id'],run.id)
        other=s.stage_attachment('other.md','x')
        with self.assertRaises(RequestError) as caught:s.start(cid,'make email',key,attachment_ids=[other['id']])
        self.assertEqual(caught.exception.status,409)
        self.assertIsNone(s.store.attachment(other['id'])['run_id'])
        with self.assertRaises(RequestError):s.remove_attachment(a['id'])
        s.remove_attachment(other['id']);self.assertIsNone(s.store.attachment(other['id']))
        new=s.create()['id']
        with self.assertRaises(RequestError):s.start(new,'reuse',str(uuid4()),attachment_ids=[a['id']])
        self.assertEqual(s.snapshot(new)['runs'],[])

    def test_total_size_and_duplicate_refs_rejected_before_run(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];rows=[s.stage_attachment(f'{i}.txt','x'*65536) for i in range(3)]
        for ids in [[r['id'] for r in rows],[rows[0]['id']]*2,['invalid-id']]:
            with self.assertRaises(RequestError):s.start(cid,'draft',str(uuid4()),attachment_ids=ids)
        self.assertEqual(s.snapshot(cid)['runs'],[])
        self.assertTrue(all(s.store.attachment(r['id'])['run_id'] is None for r in rows))

    def test_exact_turn_path_cache_immutable_bytes_and_reopen(self):
        with tempfile.TemporaryDirectory() as home:
            s=Service(Settings(),Immediate(),Store(home));cid=s.create()['id'];a=s.stage_attachment('meeting-notes.txt',MEMO)
            row=s.start(cid,'email',str(uuid4()),attachment_ids=[a['id']]);run=wait_run(s,row['id'])
            adapter=object.__new__(Agents);adapter.api=MagicMock()
            adapter.api.retrieve.return_value.to_dict.return_value={'environment':{'id':'env','type':'openai_hosted'}}
            data='제목: 교육 준비\n\n12월 3일 교육\n'.encode()
            def remote(sid,tid,path=OUTPUT,aid='remote-good'):
                item=MagicMock();item.to_dict.return_value={'id':aid,'session_id':sid,'turn_id':tid,'path':path,'size_bytes':len(data)};return item
            adapter.api.artifacts.list.return_value=[remote(run.session_id,'old'),remote('wrong-session',run.turn_id),remote(run.session_id,run.turn_id,'/workspace/other.md'),remote(run.session_id,run.turn_id),remote(run.session_id,run.turn_id)]
            adapter.api.artifacts.with_streaming_response.content.return_value.__enter__.return_value.iter_bytes.return_value=[data]
            s.runner=adapter;s.refresh_artifacts(run.id);settled(s,run)
            self.assertEqual(run.artifact_state,'ready');self.assertEqual(len(run.artifacts),1)
            meta,content=s.document_content(run.id,run.artifacts[0]['id']);self.assertEqual(content,data)
            self.assertEqual(adapter.api.artifacts.with_streaming_response.content.call_count,1)
            with self.assertRaises(RequestError):s.document_content('wrong-run',meta['id'])
            before=s.snapshot(cid);s.store.close();store=Store(home);restored=Service(Settings(),store=store);restored.restore()
            self.assertEqual(restored.snapshot(cid),before)
            self.assertEqual(restored.document_content(run.id,meta['id'])[1],data)
            store.close()

    def test_missing_unavailable_and_retry_never_resubmit_input(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];a=s.stage_attachment('memo.txt',MEMO)
        r=s.start(cid,'draft',str(uuid4()),attachment_ids=[a['id']]);run=wait_run(s,r['id'])
        adapter=MagicMock();adapter.collect_artifacts.return_value=[];s.runner=adapter
        s.refresh_artifacts(run.id);settled(s,run);self.assertEqual(run.artifact_state,'missing');self.assertEqual(run.status,'completed')
        adapter.collect_artifacts.side_effect=RuntimeError('SECRET_PROVIDER_VALUE')
        s.refresh_artifacts(run.id);settled(s,run);self.assertEqual(run.artifact_error,'artifactUnavailable')
        self.assertNotIn('SECRET_PROVIDER_VALUE',json.dumps(run.public()))
        adapter.collect_artifacts.side_effect=None
        adapter.collect_artifacts.return_value=[s.cache_document(run,'new-remote',b'# recovered','agents')]
        s.refresh_artifacts(run.id);settled(s,run);self.assertEqual(run.artifact_state,'ready')
        adapter.run.assert_not_called();adapter.execute.assert_not_called();self.assertEqual(len(s.snapshot(cid)['runs']),1)

    def test_retrieval_retry_after_transient_storage_error_is_not_stuck(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];a=s.stage_attachment('memo.txt',MEMO)
        row=s.start(cid,'draft',str(uuid4()),attachment_ids=[a['id']]);run=wait_run(s,row['id'])
        collector=MagicMock();collector.collect_artifacts.return_value=[];s.runner=collector
        with patch.object(s.store,'save',side_effect=sqlite3.OperationalError('temporary')):
            with self.assertRaises(sqlite3.OperationalError):s.refresh_artifacts(run.id)
        self.assertNotIn(run.id,s.artifact_fetching)
        s.refresh_artifacts(run.id);settled(s,run)
        collector.collect_artifacts.assert_called_once_with(s,run)
        self.assertEqual(run.artifact_state,'missing');self.assertEqual(run.status,'completed')

    def test_old_turn_retrieval_scans_beyond_one_hundred_artifacts(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];a=s.stage_attachment('memo.txt',MEMO)
        row=s.start(cid,'draft',str(uuid4()),attachment_ids=[a['id']]);run=wait_run(s,row['id'])
        agent=object.__new__(Agents);agent.api=MagicMock()
        agent.api.retrieve.return_value.to_dict.return_value={'environment':{'id':'new-environment'}}
        def item(tid,aid):
            result=MagicMock();result.to_dict.return_value={'id':aid,'session_id':run.session_id,'turn_id':tid,'environment_id':'original-environment','path':OUTPUT,'size_bytes':6};return result
        agent.api.artifacts.list.return_value=iter([item('newer-turn','new-'+str(i))for i in range(105)]+[item(run.turn_id,'old-artifact')])
        agent.api.artifacts.with_streaming_response.content.return_value.__enter__.return_value.iter_bytes.return_value=[b'# kept']
        s.runner=agent;s.refresh_artifacts(run.id);settled(s,run)
        self.assertEqual(run.artifact_state,'ready');self.assertEqual(s.document_content(run.id,run.artifacts[0]['id'])[1],b'# kept')
        self.assertEqual(run.environment_id,'env') # Preserve the original Run environment, not the current session environment.

    def test_oversized_and_invalid_utf8_document_never_becomes_ready(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];r=s.start(cid,'x',str(uuid4()));run=wait_run(s,r['id'])
        for data in [b'x'*(MAX_OUTPUT+1),b'\xff']:
            with self.assertRaises(RequestError):s.cache_document(run,'r',data,'agents')
        self.assertEqual(s.store.artifacts_for_run(run.id),[])

    def test_none_to_hosted_handoff_preserves_transcript_and_inline_file(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];first=s.start(cid,'Remember PROJECT-OWL',str(uuid4()));wait_run(s,first['id'])
        a=s.stage_attachment('meeting-notes.txt',MEMO);second=s.start(cid,'write email',str(uuid4()),attachment_ids=[a['id']]);run=wait_run(s,second['id'])
        adapter=object.__new__(Agents)
        previous=s.snapshot(cid)['runs'][:-1]
        sid,messages,environment=adapter.document_input(s,run,previous)
        self.assertIsNone(sid);self.assertEqual(run.previous_session_id,previous[0]['session_id'])
        self.assertEqual(environment['type'],'openai_hosted');self.assertEqual(base64.b64decode(environment['files'][0]['data']).decode(),MEMO)
        self.assertEqual(messages[0]['role'],'user');text=messages[0]['content'][0]['text']
        self.assertIn('Remember PROJECT-OWL',text);self.assertIn('previous public answer',text);self.assertIn(OUTPUT,text)
        previous[0]['text']='x'*530000
        from mini_codex_backend.hosted import HandoffError
        with self.assertRaises(HandoffError):adapter.document_input(s,run,previous)

    def test_cancelled_document_cannot_retrieve_old_artifacts(self):
        s=Service(Settings());cid=s.create()['id'];a=s.stage_attachment('memo.txt',MEMO)
        r=s.start(cid,'/document-slow',str(uuid4()),attachment_ids=[a['id']]);s.cancel(r['id']);run=wait_run(s,r['id'])
        self.assertEqual(run.status,'cancelled');self.assertEqual(run.artifacts,[])
        with self.assertRaises(RequestError):s.refresh_artifacts(run.id)

    def test_existing_hosted_upload_has_unique_paths_and_waits_before_model_input(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];a=s.stage_attachment('same.txt','one');first=s.start(cid,'first',str(uuid4()),attachment_ids=[a['id']]);wait_run(s,first['id'])
        b=s.stage_attachment('same.txt','two');second=s.start(cid,'next',str(uuid4()),attachment_ids=[b['id']]);run=wait_run(s,second['id'])
        agent=object.__new__(Agents);agent.client=MagicMock();agent.install_attachments(s,run)
        args=agent.client.beta.agents.environments.files.create.call_args
        self.assertEqual(args.args[0],'env');self.assertEqual(args.kwargs['path'],b['path']);self.assertNotEqual(a['path'],b['path'])
        self.assertEqual(base64.b64decode(args.kwargs['data']),b'two');self.assertEqual(run.attachment_upload_state,'installed')
        agent.client.beta.agents.environments.files.create.side_effect=OSError('SECRET')
        from mini_codex_backend.hosted import HandoffError
        with self.assertRaises(HandoffError):agent.install_attachments(s,run)
        self.assertEqual(run.attachment_upload_state,'unknown')

    def test_schema_v1_and_legacy_run_migrate_without_losing_text(self):
        with tempfile.TemporaryDirectory() as home:
            store=Store(home);s=Service(Settings(),Immediate(),store);cid=s.create()['id'];r=s.start(cid,'legacy',str(uuid4()));run=wait_run(s,r['id'])
            row=run.public()
            for k in ('attachments','environment_type','previous_session_id','artifact_state','artifact_error','attachment_upload_state'):row.pop(k)
            with store.db:
                store.db.execute('UPDATE runs SET data=? WHERE id=?',(json.dumps(row),run.id));store.db.execute('DROP TABLE artifacts');store.db.execute('DROP TABLE attachments');store.db.execute('PRAGMA user_version=1')
            store.close();new=Store(home);restored=Service(Settings(),store=new)
            self.assertEqual(new.db.execute('PRAGMA user_version').fetchone()[0],2)
            self.assertEqual(restored.get_run(run.id).text,'previous public answer');self.assertEqual(restored.get_run(run.id).attachments,[]);new.close()


class DocumentHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):test_http_contract.HttpContractTests.setUpClass.__func__(cls)
    @classmethod
    def tearDownClass(cls):test_http_contract.HttpContractTests.tearDownClass.__func__(cls)
    def call(self,*args,**kwargs):return test_http_contract.HttpContractTests.call(self,*args,**kwargs)

    def test_upload_endpoint_and_preview_download_byte_contract(self):
        status,_,data=self.call('POST','/api/attachments',json.dumps({'name':'notes.txt','text':MEMO}).encode());self.assertEqual(status,201);a=json.loads(data)
        status,_,data=self.call('POST','/api/conversations',b'{}');cid=json.loads(data)['id']
        body={'prompt':'draft','request_id':str(uuid4()),'attachment_ids':[a['id']]}
        status,_,data=self.call('POST','/api/conversations/'+cid+'/runs',json.dumps(body).encode());self.assertEqual(status,202);run=wait_run(self.server.service,json.loads(data)['id'])
        meta=run.artifacts[0];base='/api/runs/'+run.id+'/artifacts/'+meta['id']
        status,_,preview=self.call('GET',base);self.assertEqual(status,200)
        status,headers,download=self.call('GET',base+'/download');self.assertEqual(status,200)
        self.assertIn('attachment;',headers['Content-Disposition']);self.assertEqual(download,json.loads(preview)['text'].encode())
        self.assertEqual(self.call('GET','/api/runs/wrong/artifacts/'+meta['id'])[0],404)

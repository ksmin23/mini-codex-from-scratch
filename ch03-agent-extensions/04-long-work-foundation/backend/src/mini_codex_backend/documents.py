"""Bounded text uploads, immutable per-Turn document cache, and fixture work."""
import hashlib
import json
from pathlib import PurePosixPath
from threading import Thread
from uuid import UUID,uuid4,uuid5,NAMESPACE_URL
from .csv_data import CSV_OUTPUT,rows as csv_rows,aggregate,SALES

MAX_FILE=65536
MAX_TOTAL=131072
MAX_OUTPUT=262144
OUTPUT='/workspace/outputs/team-email.md'
MEMO='교육 준비 회의\n결정 사항: 12월 3일 테스트 교육을 진행한다.\n다음 할 일: 지민은 12월 1일까지 실습 자료를 준비한다.\n다음 할 일: 민수는 12월 2일까지 설치 안내를 공유한다.\n'


def identifier(value):
    from .service import RequestError
    try:return str(UUID(value))
    except (ValueError,TypeError,AttributeError):raise RequestError(400,'invalidAttachment') from None


def attachment(name,text):
    from .service import RequestError
    if not isinstance(name,str) or not 1<=len(name)<=120 or name!=PurePosixPath(name).name or any(c in name for c in ('\\','\0','\r','\n')) or PurePosixPath(name).suffix.lower() not in ('.txt','.md','.csv'):
        raise RequestError(400,'invalidAttachment')
    if not isinstance(text,str) or '\0' in text:raise RequestError(400,'invalidAttachment')
    try:data=text.encode('utf-8')
    except UnicodeError:raise RequestError(400,'invalidAttachment') from None
    if not 0<len(data)<=MAX_FILE:raise RequestError(413,'attachmentTooLarge')
    if name.lower().endswith('.csv'):csv_rows(text)
    aid=str(uuid4())
    return {'id':aid,'name':name,'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),
            'path':f'/workspace/inputs/{aid}/{name}','text':text}


def public_attachment(row):
    return {k:v for k,v in row.items() if k not in ('text','run_id')}


class Documents:
    def stage_attachment(self,name,text):
        row=attachment(name,text)
        with self.changed:self.store.stage_attachment(row)
        return public_attachment(row)

    def remove_attachment(self,aid):
        from .service import RequestError
        aid=identifier(aid)
        with self.changed:
            row=self.store.attachment(aid)
            if not row:raise RequestError(404,'attachmentMissing')
            if row['run_id']:raise RequestError(409,'attachmentUsed')
            self.store.remove_attachment(aid)
        return {'removed':True}

    def attachment_ids(self,ids):
        from .service import RequestError
        if ids is None:return []
        if not isinstance(ids,list) or len(ids)>3:raise RequestError(400,'invalidAttachment')
        normalized=[identifier(i) for i in ids]
        if len(set(normalized))!=len(normalized):raise RequestError(400,'invalidAttachment')
        return normalized

    def prepare_attachments(self,ids):
        from .service import RequestError
        rows=[]
        for aid in ids:
            row=self.store.attachment(aid)
            if not row:raise RequestError(404,'attachmentMissing')
            if row['run_id']:raise RequestError(409,'attachmentUsed')
            rows.append(public_attachment(row))
        if sum(r['size'] for r in rows)>MAX_TOTAL:raise RequestError(413,'attachmentTooLarge')
        return rows

    def cache_document(self,run,remote_id,data,origin,path=OUTPUT):
        from .service import RequestError
        if len(data)>MAX_OUTPUT:raise RequestError(413,'artifactTooLarge')
        if path not in (OUTPUT,CSV_OUTPUT,'/workspace/outputs/coding-result.md'):raise RequestError(422,'artifactInvalid')
        try:data.decode('utf-8')
        except UnicodeError:raise RequestError(422,'artifactInvalid') from None
        if path==CSV_OUTPUT:csv_rows(data.decode('utf-8'),summary=True)
        aid=str(uuid5(NAMESPACE_URL,run.session_id+'/'+run.turn_id+'/'+remote_id))
        meta={'id':aid,'run_id':run.id,'session_id':run.session_id,'turn_id':run.turn_id,
              'remote_artifact_id':remote_id,'path':path,'name':PurePosixPath(path).name,'size':len(data),
              'sha256':hashlib.sha256(data).hexdigest(),'origin':origin}
        with self.changed:self.store.cache_artifact(meta,data)
        return meta

    def document_content(self,rid,aid):
        from .service import RequestError
        with self.changed:
            run=self.get_run(rid)
            if not any(a['id']==aid for a in run.artifacts):raise RequestError(404,'artifactMissing')
            saved=self.store.artifact(aid)
            if not saved or saved[0]['run_id']!=rid:raise RequestError(404,'artifactMissing')
            meta,data=saved
            if len(data)!=meta['size'] or hashlib.sha256(data).hexdigest()!=meta['sha256']:raise RequestError(503,'artifactInvalid')
            return meta,data

    def refresh_artifacts(self,rid):
        from .service import RequestError
        with self.changed:
            run=self.get_run(rid)
            if run.status!='completed' or run.environment_type!='openai_hosted' or run.snapshot_id or run.skill:raise RequestError(409,'artifactNotReady')
            if rid in self.artifact_fetching:return run.public()
            self.update(run,artifact_state='fetching',artifact_error=None)
            self.artifact_fetching.add(rid)
        Thread(target=self._refresh_artifacts,args=(run,),daemon=True).start()
        return run.public()

    def _refresh_artifacts(self,run):
        from .service import RequestError
        import sqlite3
        try:
            with self.changed:
                cached=self.store.artifacts_for_run(run.id)
                if any(hashlib.sha256(self.store.artifact(m['id'])[1]).hexdigest()!=m['sha256'] for m in cached):cached=[]
            if not cached:
                if self.runner:cached=self.runner.collect_artifacts(self,run)
                else:raise RequestError(404,'artifactMissing')
            self.update(run,artifacts=cached,artifact_state='ready' if cached else 'missing' if run.attachments else 'empty',
                        artifact_error='artifactMissing' if not cached and run.attachments else None)
        except sqlite3.Error:pass
        except Exception as exc:
            try:self.update(run,artifact_state='unavailable',artifact_error=exc.code if isinstance(exc,RequestError) else 'artifactUnavailable')
            except sqlite3.Error:pass
        finally:
            with self.changed:self.artifact_fetching.discard(run.id)

    def restore_documents(self):
        for run in list(self.runs.values()):
            if run.snapshot_id or run.skill:
                if run.artifact_state in ('pending','fetching'):self.update(run,artifact_state='not_requested',artifact_error=None)
                continue
            if run.status in ('failed','cancelled') and run.artifact_state=='pending':
                self.update(run,artifact_state='not_requested',artifact_error=None)
            if run.status=='completed' and run.artifact_state in ('pending','fetching'):
                self.refresh_artifacts(run.id)

    def fixture_document(self,run):
        from .service import now
        previous=self.snapshot(run.conversation_id)['runs'][:-1]
        old=next((r for r in reversed(previous) if r['session_id']),None)
        self.update(run,settings_status='fixture',submission_state='fixture',session_id='fixture-hosted-'+run.conversation_id,
            previous_session_id=old['session_id'] if old and old['environment_type']!='openai_hosted' else None,
            environment_id='fixture-env-'+run.conversation_id,turn_id='fixture-'+run.id)
        self.update(run,text='문서를 작성하고 있습니다. / Preparing the document.')
        if run.expected_artifact_path==CSV_OUTPUT:
            self.fixture_analysis(run);return
        if run.stop.wait(20 if run.prompt=='/document-slow' else 3):
            self.update(run,status='cancelled',artifact_state='not_requested');return
        if run.prompt=='/document-missing':
            self.update(run,status='completed',text='No published document (fixture).',artifact_state='missing',artifact_error='artifactMissing');return
        instructions=[m['text'] for m in self.steering_messages(run) if m['delivery_state']=='accepted']
        note='\n\n추가 지시 (fixture): '+' / '.join(instructions) if instructions else ''
        text='# 팀 공유 이메일 초안\n\n> Fixture example — generated locally, not by the API.\n\n제목: 12월 3일 테스트 교육 준비 안내\n\n안녕하세요.\n\n12월 3일 테스트 교육을 진행합니다.\n\n- 지민: 12월 1일까지 실습 자료 준비\n- 민수: 12월 2일까지 설치 안내 공유\n\n감사합니다.'+note+'\n'
        meta=self.cache_document(run,'fixture-'+run.id,text.encode(),'fixture')
        self.update(run,text='team-email.md',status='completed',artifacts=[meta],artifact_state='ready',last_confirmed_status='completed',last_checked_at=now())

    def fixture_analysis(self,run):
        sources=next(([a for a in r['attachments'] if a['name'].lower().endswith('.csv')] for r in reversed(self.snapshot(run.conversation_id)['runs']) if any(a['name'].lower().endswith('.csv') for a in r['attachments'])),[])
        text=[self.store.attachment(a['id'])['text'] for a in sources] if sources else SALES
        for index,name in enumerate(('read_csv','monthly_aggregate','write_csv')):
            item={'id':f'fixture-{run.id}-{index}','turn_id':run.turn_id,'type':'command_execution','command':'fixture: '+name,'status':'in_progress'}
            self.record_item(run,item,'fixture')
            if run.stop.wait(20 if run.prompt=='/process-slow' and index==1 else .7):
                self.record_item(run,{**item,'status':'incomplete','output':'Fixture cancelled'},'fixture')
                self.update(run,status='cancelled',artifact_state='not_requested');return
            failed=run.prompt=='/process-error' and index==1
            self.record_item(run,{**item,'status':'failed' if failed else 'completed','exit_code':1 if failed else 0,'output':'Fixture failure' if failed else 'Fixture step finished'},'fixture')
            if failed:
                self.update(run,status='failed',error='runFailed',artifact_state='not_requested');return
        data=aggregate(text).encode();meta=self.cache_document(run,'fixture-'+run.id,data,'fixture',CSV_OUTPUT)
        self.update(run,status='completed',text='monthly-summary.csv',artifacts=[meta],artifact_state='ready',progress_state='fixture')

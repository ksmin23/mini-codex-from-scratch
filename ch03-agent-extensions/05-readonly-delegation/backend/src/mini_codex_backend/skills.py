"""One reviewed documentation Skill: frozen bytes, explicit hosted binding, no scripts."""
import base64
from datetime import datetime,timezone
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sqlite3
from threading import Thread
import zipfile
import yaml
from .approval import SettingsApplyError

NAME='docs-research'
FILES=('SKILL.md','references/report-template.md')

def identity(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def sha(data):return hashlib.sha256(data).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()

class UniqueLoader(yaml.SafeLoader):pass
def mapping(loader,node):
    pairs=loader.construct_pairs(node)
    if any(not isinstance(k,str) for k,v in pairs) or len({k for k,v in pairs})!=len(pairs):raise ValueError()
    return dict(pairs)
UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,mapping)

def registration(value):
    if not isinstance(value,dict) or set(value)-{'config'}:raise ValueError()
    rows=value.get('config',[])
    if not isinstance(rows,list) or len(rows)>1:raise ValueError()
    for row in rows:
        if not isinstance(row,dict) or set(row)-{'path','enabled'}:raise ValueError()
        path=row.get('path')
        if not isinstance(path,str) or not Path(path).is_absolute() or Path(path).name!='SKILL.md' or any(x in path for x in ('\x00','/../','/./')) or type(row.get('enabled',True))is not bool:raise ValueError()
    return tuple(dict(row,enabled=row.get('enabled',True)) for row in rows)

def inspect(row):
    if not row['enabled'] or not all(hasattr(os,k) for k in ('O_NOFOLLOW','O_DIRECTORY')):raise ValueError()
    root=Path(row['path']).parent
    # Reject symlink parents too, rather than resolving outside the reviewed tree.
    if any(p.is_symlink() for p in (root,*root.parents)):raise ValueError()
    directories={p:identity(p.lstat()) for p in (root,root/'references') if p.is_dir()}
    found=[]
    for directory,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            p=Path(directory)/name
            if p.is_symlink():raise ValueError()
            rel=p.relative_to(root).as_posix()
            if p.is_dir():
                if rel!='references':raise ValueError()
            else:
                if rel not in FILES:raise ValueError()
                found.append(rel)
    if sorted(found)!=sorted(FILES):raise ValueError()
    contents={}; identities={}
    for rel in FILES:
        p=root/rel
        if not stat.S_ISREG(p.lstat().st_mode):raise ValueError()
        rootfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        parentfd=None
        try:
            if '/' in rel:parentfd=os.open('references',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=rootfd)
            fd=os.open(Path(rel).name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parentfd if parentfd is not None else rootfd)
        finally:
            if parentfd is not None:os.close(parentfd)
            os.close(rootfd)
        with os.fdopen(fd,'rb') as f:
            before=os.fstat(f.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size>32768:raise ValueError()
            data=f.read(32769);after=os.fstat(f.fileno())
        if identity(before)!=identity(after) or len(data)>32768:raise ValueError()
        data.decode('utf-8');contents[rel]=data;identities[rel]=after
    for rel,record in identities.items():
        if identity((root/rel).lstat())!=identity(record):raise ValueError()
    if any(identity(p.lstat())!=record or p.is_symlink() for p,record in directories.items()):raise ValueError()
    if sum(map(len,contents.values()))>65536:raise ValueError()
    text=contents['SKILL.md'].decode('utf-8')
    if not text.startswith('---\n') or '\n---\n' not in text[4:]:raise ValueError()
    meta=yaml.load(text[4:].split('\n---\n',1)[0],Loader=UniqueLoader)
    if not isinstance(meta,dict) or set(meta)!={'name','description'} or meta['name']!=NAME or not isinstance(meta['description'],str) or not meta['description'].strip() or len(meta['description'].encode())>2048:raise ValueError()
    manifest=[{'path':rel,'sha256':sha(contents[rel]),'size':len(contents[rel])} for rel in sorted(contents)]
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for rel in sorted(contents):
            entry=zipfile.ZipInfo(NAME+'/'+rel,date_time=(1980,1,1,0,0,0));entry.external_attr=0o100644<<16;entry.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(entry,contents[rel])
    packed=data.getvalue()
    if len(packed)>131072:raise ValueError()
    return {'id':NAME,**meta,'bundle_hash':sha(canonical(manifest)),'zip_sha256':sha(packed),'manifest':manifest,'zip_size':len(packed),'bytes':packed}

def available(settings):
    if not settings.skills_config:return []
    try:return [{**{k:v for k,v in inspect(settings.skills_config[0]).items() if k!='bytes'},'available':True}]
    except (OSError,ValueError,UnicodeError,RecursionError,yaml.YAMLError):return [{'id':NAME,'name':NAME,'available':False,'error':'skillUnavailable'}]

class SkillError(SettingsApplyError):pass

class Skills:
    def skill_selection(self,cid,skill_id,expected_hash,revision):
        from .service import RequestError,ACTIVE,now
        with self.changed:
            c=self.snapshot(cid)
            if type(revision)is not int or revision!=c['revision']:raise RequestError(409,'skillChanged')
            if any(r['status'] in ACTIVE for r in c['runs']) or self.skill_bound(c):raise RequestError(409,'skillLocked')
            bundle=self.skill_bundle(skill_id,expected_hash) if skill_id is not None else None
            if bundle and any(not r.get('skill') or r.get('session_id') for r in c['runs']):raise RequestError(409,'skillNewConversation')
            row={**self.conversations[cid],'skill_selection':({k:v for k,v in bundle.items() if k!='bytes'} if bundle else None),'revision':revision+1,'updated_at':now()}
            self.store.save(row);self.conversations[cid]=row;self.changed.notify_all();return self.snapshot(cid)

    def skill_bound(self,c):
        rows=[self.runs[r['id'] if isinstance(r,dict) else r] for r in c['runs']]
        return any(r.skill and (r.session_id or r.skill_state in ('creating','unconfirmed')) for r in rows)

    def skill_bundle(self,skill_id,expected_hash):
        from .service import RequestError
        if skill_id!=NAME:raise RequestError(400,'skillInvalid')
        try:bundle=inspect(self.settings.skills_config[0])
        except (IndexError,OSError,ValueError,UnicodeError,RecursionError,yaml.YAMLError):raise RequestError(409,'skillUnavailable') from None
        if bundle['bundle_hash']!=expected_hash:raise RequestError(409,'skillChanged')
        return bundle

    def prepare_skill(self,c,request,mcp_ids):
        from .service import RequestError
        selected=c.get('skill_selection');prior=next((self.runs[x] for x in c['runs'] if self.runs[x].skill and self.runs[x].session_id),None)
        if request is None:
            if selected or prior:raise RequestError(409,'skillChanged')
            return None
        if not isinstance(request,dict) or set(request)!={'id','bundle_hash','revision'} or type(request['revision'])is not int or request['revision']!=c['revision']:raise RequestError(409,'skillChanged')
        if mcp_ids!=['openai_docs']:raise RequestError(409,'skillDependency')
        if prior:
            # Registration/dependency must remain enabled; content edits do not change frozen bytes.
            if not self.settings.skills_config or not self.settings.skills_config[0]['enabled'] or not available(self.settings)[0]['available']:raise RequestError(409,'skillUnavailable')
            if request['id']!=NAME or request['bundle_hash']!=prior.skill['bundle_hash']:raise RequestError(409,'skillLocked')
            return self.store.skill_bundle(prior.skill['bundle_hash'])
        if any(not self.runs[r].skill or self.runs[r].session_id or self.runs[r].skill_state in ('creating','unconfirmed') for r in c['runs']):raise RequestError(409,'skillNewConversation')
        bundle=self.skill_bundle(request['id'],request['bundle_hash'])
        if 'skill_selection' in c and (not selected or selected['bundle_hash']!=bundle['bundle_hash']):raise RequestError(409,'skillChanged')
        return bundle

    def resume_skill(self,rid):
        from .service import RequestError
        with self.changed:
            run=self.get_run(rid)
            if not self.runner or not run.skill or run.skill_state!='ready_to_resume' or run.status!='unknown' or run.stop.is_set():raise RequestError(409,'skillResumeBlocked')
            current=self.snapshot(run.conversation_id)
            self.prepare_skill(self.conversations[run.conversation_id],{'id':NAME,'bundle_hash':run.skill['bundle_hash'],'revision':current['revision']},run.mcp_selection)
            from .mcp import select
            if select(self.settings,run.mcp_selection)!=(run.mcp or {}).get('servers'):raise RequestError(409,'skillDependency')
            self.enforce_budget(run)
            if run.status!='unknown':raise RequestError(409,'skillResumeBlocked')
            self.update(run,status='queued',skill_state='installed',error=None)
            Thread(target=self.work,args=(run,),daemon=True).start();return run.public()

    def fixture_skill(self,run):
        from .service import now
        self.update(run,skill_state='installed',settings_status='fixture',submission_state='fixture',session_id='fixture-'+run.conversation_id,turn_id='fixture-'+run.id,mcp={**run.mcp,'status':'fixture'})
        if run.stop.wait(20 if run.prompt=='/skill-stop' else .5):self.update(run,status='cancelled');return
        self.record_item(run,{'id':'skill-'+run.id,'turn_id':run.turn_id,'type':'command_execution','command':'cat /skills/docs-research/SKILL.md','output':'fixture-private-content','exit_code':0,'status':'completed'},'fixture')
        self.record_item(run,{'id':'mcp-'+run.id,'turn_id':run.turn_id,'type':'mcp_call','name':'search_openai_docs','status':'completed','output':{'content':[{'type':'text','text':'https://developers.openai.com/api/docs/guides/agents-api/tools/mcp'}]}},'fixture')
        self.update(run,text='# 질문 / Question\n\nMCP 연결 위치를 비교합니다.\n\n## 확인 사실 / Facts\n\n- service는 OpenAI에서 연결합니다.\n- environment는 실행 환경에서 연결합니다.\n\n| 방식 | 연결 위치 |\n|---|---|\n| service | OpenAI |\n| environment | sandbox |\n\n## 출처 / Sources\n\n[OpenAI MCP](https://developers.openai.com/api/docs/guides/agents-api/tools/mcp)\n\n## 한계 / Limits\n\n고정 응답 검증입니다. 실제 설치·사용 근거가 아닙니다.',status='completed',progress_state='fixture')

class SkillAgent:
    def confirm_skill(self,service,run,data):
        environment=data.get('environment') if isinstance(data,dict) else None
        expected=run.skill
        rows=environment.get('skills') if isinstance(environment,dict) else None
        eid=environment.get('id') if isinstance(environment,dict) else None
        matched=(isinstance(data,dict) and data.get('id')==run.session_id
                 and isinstance(environment,dict) and environment.get('type')=='openai_hosted'
                 and isinstance(eid,str) and bool(eid) and (not run.environment_id or eid==run.environment_id)
                 and isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict)
                 and all(rows[0].get(key)==value for key,value in
                         {'type':'inline','name':expected['name'],'description':expected['description']}.items()))
        service.update(run,skill_state='installed' if matched else 'unconfirmed',
                       **({'environment_id':eid} if matched else {}),skill_checked_at=datetime.now(timezone.utc).isoformat())
        if not matched:raise SkillError()

    def skill_input(self,service,run,previous):
        from .local_tools import local_agent_options
        bundle=service.store.skill_bundle(run.skill['bundle_hash'])
        sid=run.session_id or next((r['session_id'] for r in reversed(previous) if r.get('skill') and r.get('session_id')),None)
        if sid:
            previous_environment=next((r.get('environment_id') for r in reversed(previous) if r.get('skill') and r.get('session_id')==sid),None)
            service.update(run,session_id=sid,environment_id=run.environment_id or previous_environment)
        else:
            if run.skill_state in ('creating','unconfirmed'):raise SkillError()
            service.update(run,skill_state='creating',skill_operation=run.id)
            payload={'type':'inline','name':bundle['name'],'description':bundle['description'],'source':{'type':'base64','media_type':'application/zip','data':base64.b64encode(bundle['bytes']).decode()}}
            try:
                data=self.api.create(agent=local_agent_options(run,creating=True),environment={'type':'openai_hosted','skills':[payload]},review=run.approval_requested,metadata={'mini_codex_skill_operation':run.id},stream=False,**service.budget_create_options(run)).to_dict()
            except Exception as exc:
                if getattr(exc,'status_code',None) in (400,401,403,404,422):service.update(run,skill_state='failed')
                raise
            sid=data['id'];service.update(run,session_id=sid,environment_id=(data.get('environment') or {}).get('id'),skill_state='session_created')
        # Bounded polling, covered by the original Run deadline; never create again.
        import time
        while True:
            service.enforce_budget(run)
            if run.stop.is_set():
                service.update(run,skill_state='preparation_cancelled');return sid,[],None
            data=self.api.retrieve(sid,timeout=5).to_dict()
            if run.stop.is_set():
                service.update(run,skill_state='preparation_cancelled');return sid,[],None
            if data.get('status')=='idle':break
            if data.get('status') not in ('initializing','pending','creating','starting'):raise SkillError()
            time.sleep(.4)
        self.confirm_skill(service,run,data)
        return sid,[{'role':'user','content':[{'type':'input_text','text':run.prompt}]}],None

    def reconcile_skill(self,service,run):
        if not run.session_id:
            service.update(run,status='unknown',skill_state='unconfirmed',error='skillUnconfirmed');return
        try:
            data=self.api.retrieve(run.session_id,timeout=5).to_dict()
            turns=list(self.api.turns.list(run.session_id))
            with service.changed:
                if run.stop.is_set() or run.status in ('completed','failed','cancelled'):return
                self.confirm_skill(service,run,data)
                known={r.turn_id for r in service.runs.values() if r.id!=run.id and r.session_id==run.session_id and r.status in ('completed','failed','cancelled') and r.turn_id}
                if data.get('status')!='idle' or any(t.id not in known for t in turns if not getattr(t,'subagent_id',None)):raise SkillError()
                service.update(run,status='unknown',skill_state='ready_to_resume',error='skillResumeRequired')
        except sqlite3.Error:raise
        except Exception:
            with service.changed:
                if not run.stop.is_set() and run.status not in ('completed','failed','cancelled'):
                    service.update(run,status='unknown',skill_state='unconfirmed',error='skillUnconfirmed')

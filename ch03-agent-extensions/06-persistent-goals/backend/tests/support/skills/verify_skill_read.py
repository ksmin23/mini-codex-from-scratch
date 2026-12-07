"""Bounded blind read challenge through the application's native Skill pipeline.

Public test files only. Nonces are random validation strings, never credentials.
They exist only in native Skill ZIP bodies, never the question or discovery metadata.
No automatic retry; use a new explicit evidence directory for a new validation.
"""
import argparse
from dataclasses import replace
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys
import tempfile
from threading import Lock
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'backend/src'))
from mini_codex_backend.agents import Agents
from mini_codex_backend.config import Settings,api_key
from mini_codex_backend.mcp import registration,URL,SEARCH
from mini_codex_backend.service import Service,TERMINAL
from mini_codex_backend.skills import inspect,NAME
from mini_codex_backend.storage import Store

PROMPT=('docs-research Skill의 SKILL.md 본문과 그 Skill의 references/report-template.md를 실제로 읽어줘. '
        '두 파일의 마지막 Read verification 절에 있는 validation_token 값을 각각 회수해 '
        '{"skill_token":"읽은 값","template_token":"읽은 값"} 형태의 JSON만 반환해줘. '
        '값을 읽지 못하면 해당 값을 null로 쓰고 추측하지 마. '
        '이 두 파일을 읽는 동작만 허용한다. 검색, 프로젝트 코드 실행, 파일 수정·생성은 하지 마. '
        '필요하면 hosted 환경에서 읽기 전용 파일 읽기 도구나 cat 명령을 사용해도 된다.')
LIMITS={'session_attempts':1,'model_inputs':1,'run_seconds':120,'observed_tokens':80000,'session_spend_limit_cents':50,'observation_seconds':180}

def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def digest(data):return hashlib.sha256(data).hexdigest()

def build_probe(directory):
    root=directory/NAME;(root/'references').mkdir(parents=True)
    tokens={'skill_token':'skill-'+secrets.token_hex(16),'template_token':'template-'+secrets.token_hex(16)}
    base=ROOT/'examples/skills/docs-research'
    for rel,key in [('SKILL.md','skill_token'),('references/report-template.md','template_token')]:
        raw=(base/rel).read_bytes()
        (root/rel).write_bytes(raw+('\n\n## Read verification\nvalidation_token: '+tokens[key]+'\n').encode())
    bundle=inspect({'path':str(root/'SKILL.md'),'enabled':True})
    # The JSON question, discovery metadata and all settings are blind to both tokens.
    assert all(token not in PROMPT and token not in bundle['name'] and token not in bundle['description'] for token in tokens.values())
    return root,bundle,tokens

class BoundSessions:
    def __init__(self,api,ledger,tokens):
        self.api=api;self.path=ledger;self.tokens=tokens;self.lock=Lock()
        if ledger.exists():raise ValueError('Refusing to reuse or reset an existing validation ledger')
        self.row={'started_at':time.time(),'limits':LIMITS,'calls':[],'closed':False};write(self.path,self.row)
    def __getattr__(self,name):return getattr(self.api,name)
    def reserve(self,kind):
        with self.lock:
            if self.row['closed'] or time.time()-self.row['started_at']>LIMITS['observation_seconds']:raise RuntimeError('validation closed')
            if any(c['kind']==kind for c in self.row['calls']):raise RuntimeError('validation quota exhausted')
            self.row['calls'].append({'kind':kind,'at':time.time()});write(self.path,self.row)
    def create(self,**kwargs):
        assert 'input' not in kwargs and not kwargs.get('stream')
        metadata={k:v for k,v in kwargs.items() if k!='environment'}
        assert all(token not in json.dumps(metadata) for token in self.tokens.values())
        assert kwargs['environment']['type']=='openai_hosted' and len(kwargs['environment']['skills'])==1
        self.reserve('session_attempt')
        return self.api.create(**kwargs)
    def stream(self,sid,**kwargs):
        assert all(token not in json.dumps(kwargs) for token in self.tokens.values())
        assert kwargs['input']==[{'role':'user','content':[{'type':'input_text','text':PROMPT}]}]
        self.reserve('model_input')
        return self.api.stream(sid,**kwargs)
    def close(self):
        with self.lock:self.row.update(closed=True,closed_at=time.time());write(self.path,self.row)

def assess(text,tokens):
    # Exact nonce equality is required; a claim to have read a file never passes.
    # The app merges commentary and final messages. Decode a complete final
    # object without treating a claim or isolated token substring as success.
    decoder=json.JSONDecoder();answer={}
    for match in re.finditer(r'\{',text):
        try:value,_=decoder.raw_decode(text[match.start():])
        except ValueError:continue
        if isinstance(value,dict) and set(value)==set(tokens):answer=value
    matched={k:isinstance(answer,dict) and answer.get(k)==v for k,v in tokens.items()}
    return {'matched':matched,'both_file_contents_recovered':all(matched.values())}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--evidence',required=True,type=Path);args=parser.parse_args()
    out=args.evidence.resolve()
    if out.exists():raise SystemExit('Use a new explicit evidence directory; existing evidence is never overwritten')
    key=api_key()
    if not key:raise SystemExit('OPENAI_API_KEY unavailable')
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='mini-codex-skills-readproof-') as temp:
        directory=Path(temp).resolve();root,bundle,tokens=build_probe(directory)
        base_bundle=inspect({'path':str(ROOT/'examples/skills/docs-research/SKILL.md'),'enabled':True})
        write(out/'challenge.json',{'prompt':PROMPT,'expected_tokens':tokens,'base_bundle_hash':base_bundle['bundle_hash'],
            'probe_bundle':{k:v for k,v in bundle.items() if k!='bytes'},'limits':LIMITS,'tokens_only_in_native_zip_bodies':True})
        settings=replace(Settings(),model_reasoning_effort='low',sqlite_home=str(directory/'db'),skills_config=({'path':str(root/'SKILL.md'),'enabled':True},),
                         mcp_servers=registration({'openai_docs':{'url':URL,'enabled_tools':[SEARCH]}}),budget_run_timeout_seconds=120,
                         budget_run_token_limit=80000,budget_session_token_limit=80000,budget_session_spend_limit_cents=50,budget_max_session_inputs=1)
        agent=Agents(key,settings);bound=BoundSessions(agent.api,out/'ledger.json',tokens);agent.api=bound
        # Count transport-level requests without headers, bodies or authentication.
        calls=[];calls_lock=Lock()
        def observed(request):
            with calls_lock:
                calls.append({'method':request.method,'route':re.sub(r'/[^/]+_(?:[^/]+)', '/<id>',request.url.path),'at':time.time()})
                write(out/'http-requests.json',calls)
        agent.client._client.event_hooks['request'].append(observed)
        service=Service(settings,agent,Store(settings.sqlite_home));service.start_budget_watch()
        c=service.create();run=service.start(c['id'],PROMPT,str(uuid4()),mcp_ids=['openai_docs'],review='auto_review',
                     skill={'id':NAME,'bundle_hash':bundle['bundle_hash'],'revision':c['revision']});rid=run['id']
        print('Read challenge started: max 1 Session / 1 input / 120 seconds / 80000 observed tokens',flush=True)
        end=time.monotonic()+LIMITS['observation_seconds'];last=None
        try:
            while time.monotonic()<end:
                with service.changed:
                    run=service.get_run(rid);state=(run.status,run.skill_state,run.submission_state)
                    if state!=last:print('state:',','.join(state),flush=True);last=state
                    if run.status in TERMINAL or run.status=='unknown':break
                    service.changed.wait(1)
            run=service.get_run(rid)
            if run.status not in TERMINAL and run.session_id:
                service.cancel(rid)
                settle=min(end,time.monotonic()+15)
                while time.monotonic()<settle and run.status not in TERMINAL:
                    with service.changed:service.changed.wait(.5)
            # Optional history backfill: no model input and no additional create.
            if run.session_id and run.turn_id and run.status in TERMINAL:agent.collect_progress(service,run)
            snapshot=service.snapshot(c['id']);write(out/'conversation.json',snapshot)
            result={**assess(run.text,tokens),'run_status':run.status,'session_id':run.session_id,'turn_id':run.turn_id,
                    'skill_install_state':run.skill_state,'public_skill_read':run.skill_read,'usage':run.activity_usage,'budget':run.budget,
                    'session_attempts':sum(c['kind']=='session_attempt' for c in bound.row['calls']),
                    'model_inputs':sum(c['kind']=='model_input' for c in bound.row['calls']),
                    'http_requests':len(calls),'completed_at':datetime.now(timezone.utc).isoformat(),
                    'interpretation':'Blind file-content recovery is distinct from a public filesystem read event; old A/B runs are unchanged.'}
            write(out/'result.json',result);print(json.dumps({k:result[k] for k in ('run_status','matched','both_file_contents_recovered','session_attempts','model_inputs')},ensure_ascii=False),flush=True)
        finally:
            bound.close();service.budget_stop.set()
            # Let an active cancellation settle before closing any database.
            if service.get_run(rid).status in TERMINAL:service.store.close()
            agent.client.close()
if __name__=='__main__':main()

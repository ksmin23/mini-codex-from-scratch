"""Bounded live storage smoke. Each phase runs in a separate backend process.
Use --home with an EMPTY disposable directory, then setup, interrupt, recover in order.
Uses existing backend credentials; never prints credentials or full session objects.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
from uuid import uuid4
from mini_codex_backend.config import Settings, api_key
from mini_codex_backend.storage import Store
from mini_codex_backend.service import Service, TERMINAL
from mini_codex_backend.agents import Agents

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--home',type=Path,required=True); p.add_argument('--phase',choices=['setup','interrupt','recover'],required=True)
p.add_argument('--output',type=Path,required=True); args=p.parse_args()
settings=Settings(model_reasoning_effort='low',sqlite_home=str(args.home))
s=Service(settings,Agents(api_key(),settings),Store(args.home))

def wait(rid,predicate):
    deadline=time.monotonic()+120
    while time.monotonic()<deadline:
        run=s.get_run(rid)
        if predicate(run): return run
        if run.status in {'failed','unknown','waiting_action'}: raise RuntimeError('Run requires inspection: '+str(run.status))
        time.sleep(.1)
    raise RuntimeError('Live verification deadline exceeded')

def record(r):
    return {**{k:r.public()[k] for k in ['id','status','session_id','turn_id','settings','confirmed_settings','submission_state','last_confirmed_status','last_checked_at','recovery_state']},
            'text_chars':len(r.text),'text_sha256':hashlib.sha256(r.text.encode()).hexdigest()}

if args.phase=='setup':
    if s.workspace()['conversations']: raise RuntimeError('Use an empty disposable database directory')
    project=s.project('Lab 02 live verification'); cid=s.create(project['id'])['id']; s.select(project['id'],cid)
    r=s.start(cid,'기억할 표식은 LAB02-SEED-725야. 이 표식만 한 번 답해줘.',str(uuid4()))
    run=wait(r['id'],lambda r:r.status=='completed')
    report={'phase':'setup','selection':s.workspace()['selection'],'run':record(run)}
elif args.phase=='interrupt':
    cid=s.workspace()['selection']['conversation_id']; before=s.snapshot(cid)
    r=s.start(cid,'앞서 정한 표식을 첫 줄에 쓰고, 코딩 에이전트의 동작을 60단계로 나눠 각 단계마다 두 문장씩 설명해줘.',str(uuid4()))
    run=wait(r['id'],lambda r:bool(r.turn_id and r.text))
    assert run.session_id==before['runs'][0]['session_id']
    report={'phase':'interrupt','selection':s.workspace()['selection'],'run':record(run),'interrupted_while_active':run.status not in TERMINAL}
else:
    cid=s.workspace()['selection']['conversation_id']; original=s.snapshot(cid); rid=original['runs'][-1]['id']
    s.restore()
    deadline=time.monotonic()+120
    while time.monotonic()<deadline and s.get_run(rid).status not in TERMINAL:
        s.recheck(rid); time.sleep(1)
    run=s.get_run(rid); assert run.status=='completed',run.status
    assert run.text.startswith(original['runs'][-1]['text'])
    assert len(s.snapshot(cid)['runs'])==2
    request_id=original['runs'][-1]['request_id']
    assert s.start(cid,original['runs'][-1]['prompt'],request_id)['id']==rid
    recovered=record(run)
    r=s.start(cid,'저장한 표식만 다시 답해줘.',str(uuid4()))
    followup=wait(r['id'],lambda r:r.status=='completed')
    assert 'LAB02-SEED-725' in followup.text
    assert followup.session_id==run.session_id and followup.turn_id!=run.turn_id
    report={'phase':'recover','selection':s.workspace()['selection'],'recovered':recovered,'followup':record(followup),
            'deduplicated':True,'prefix_preserved':True,'context_retained':True,'runs':len(s.snapshot(cid)['runs'])}
args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'phase':args.phase,'result':'passed'},ensure_ascii=False),flush=True)
# The interrupt phase deliberately exits without joining the daemon worker. SQLite commits are already durable.

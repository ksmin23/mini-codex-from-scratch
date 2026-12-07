"""Explicit bounded live probe; uses a dedicated SQLite home and synthetic files only."""
import argparse,json,time
from pathlib import Path
from uuid import uuid4
from mini_codex_backend.config import Settings,api_key
from mini_codex_backend.agents import Agents
from mini_codex_backend.service import Service
from mini_codex_backend.storage import Store

def main():
 p=argparse.ArgumentParser();p.add_argument('--home',required=True);p.add_argument('--timeout',type=int,default=240);args=p.parse_args()
 home=Path(args.home)
 if home.exists():p.error('--home must be a fresh directory; existing proof data is preserved')
 if not 1<=args.timeout<=600:p.error('--timeout must be between 1 and 600 seconds')
 home.mkdir(parents=True,exist_ok=False);source=home/'synthetic-source';source.mkdir()
 (source/'app.py').write_text('def greeting(name):\n    return "snapshot-original: " + name\n')
 (source/'README.md').write_text('# Synthetic snapshot\nMarker: hosted-snapshot-20261126\n')
 settings=Settings(request_timeout_seconds=90);agent=Agents(api_key(),settings);s=Service(settings,agent,Store(home/'db'))
 project=s.project('Hosted snapshot demo',str(source));review=s.folder_review(project['id']);snap=s.confirm_snapshot(project['id'],review['id'],['app.py','README.md'],str(uuid4()))
 # Prove uploads come from SQLite rather than the mutable source folder.
 (source/'app.py').write_text('raise RuntimeError("local-changed-after-snapshot")\n')
 c=s.create(project['id']);run=s.start(c['id'],'저장된 app.py의 greeting 함수가 반환하는 접두어와 README의 Marker를 설명해줘. 프로젝트 코드를 실행하지 마.',str(uuid4()),snapshot_id=snap['id'])
 refs={'home':str(home),'project_id':project['id'],'conversation_id':c['id'],'snapshot_id':snap['id'],'run_id':run['id']}
 (home/'refs.json').write_text(json.dumps(refs,indent=2))
 end=time.monotonic()+args.timeout
 while time.monotonic()<end:
  r=s.get_run(run['id']).public()
  if r['status'] in ('completed','failed','cancelled','unknown'):
   # Completed status is committed just before artifact verification.
   if r['status']=='completed' and r['snapshot_verification']=='pending':time.sleep(1);continue
   break
  time.sleep(1)
 r=s.get_run(run['id']).public();(home/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({**refs,**{k:r[k] for k in ('status','snapshot_transfer','snapshot_uploaded','snapshot_verification','session_id','environment_id','turn_id','error')}},ensure_ascii=False))
 if r['status']!='completed' or r['snapshot_verification']!='verified':raise SystemExit(1)
if __name__=='__main__':main()

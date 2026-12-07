"""Read-only check for the three/five/six-run actual proof scenario; does not submit input."""
import json,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from mini_codex_backend.config import api_key
from openai import OpenAI
import argparse
p=argparse.ArgumentParser();p.add_argument('--home',required=True);p.add_argument('--baseline');p.add_argument('--output',required=True);p.add_argument('--expected-runs',type=int,choices=(3,5,6),default=3);p.add_argument('--allow-disconnected',action='store_true');args=p.parse_args()
if Path(args.output).exists():p.error('--output must be a new file; existing evidence is preserved')
home=Path(args.home);refs=json.loads((home/'refs.json').read_text());client=OpenAI(api_key=api_key(),timeout=60,max_retries=0)
with urllib.request.urlopen('http://127.0.0.1:8765/api/conversations/'+refs['conversation_id']) as f:conversation=json.load(f)
with urllib.request.urlopen('http://127.0.0.1:8765/api/projects/'+refs['project_id']+'/snapshots') as f:snapshots=json.load(f)
assert len(conversation['runs'])==args.expected_runs and len(snapshots)==2
assert all(r['status']=='completed' and r['snapshot_verification']=='verified' for r in conversation['runs'])
last=conversation['runs'][-1];first=conversation['runs'][0]
transition=next(r for r in conversation['runs'] if r['snapshot_id']!=first['snapshot_id'])
assert transition['previous_session_id']==first['session_id'] and transition['environment_previous_id']==first['environment_id']
assert all(word in transition['text'] for word in ['new-folder-only','hosted-snapshot-v2','snapshot-original: '])
assert all(word in last['text'] for word in ['new-folder-only','hosted-snapshot-v2'])
resources=[]
for sid in sorted(set(r['session_id'] for r in conversation['runs'])):
 session=client.beta.agents.sessions.retrieve(sid).to_dict();env=session['environment']['id']
 turns=[{'id':t.id,'status':t.status} for t in client.beta.agents.sessions.turns.list(sid) if not t.subagent_id]
 try:files=[f.to_dict() for f in client.beta.agents.environments.files.list(env,path='/workspace/mini-codex',limit=100)]
 except Exception as exc:
  if args.allow_disconnected and getattr(exc,'status_code',None)==409:files=None
  else:raise SystemExit('Environment Files lookup unavailable; HTTP '+str(getattr(exc,'status_code',None))) from None
 expected=first['snapshot_root'] if sid==first['session_id'] else last['snapshot_root']
 assert {t['id'] for t in turns}=={r['turn_id'] for r in conversation['runs'] if r['session_id']==sid}
 assert session['status']=='idle' and all(t['status']=='completed' for t in turns)
 if files is not None:assert len(files)==3 and all(f['path'].startswith(expected+'/') for f in files)
 resources.append({'session_id':sid,'environment_id':env,'status':session['status'],'root_turns':turns,'snapshot_files':files,'files_state':'listed' if files is not None else 'unavailable_409'})
result={'checked_at':datetime.now(timezone.utc).isoformat(),'conversation':conversation,'snapshots':snapshots,'resources':resources,'active_root_turns':0,'sessions_deleted':False,'reason':'Synthetic sessions retained for follow-up inspection; no input or tool replay in this check.'}
if args.baseline:
 before=json.loads(Path(args.baseline).read_text())
 assert before['conversation']==conversation and before['snapshots']==snapshots and before['resources']==resources
 result['restart_assertions']={'conversation_unchanged':True,'snapshots_unchanged':True,'remote_turns_and_files_unchanged':True,'no_input_replay':True}
with Path(args.output).open('x') as output:output.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print({'runs':len(conversation['runs']),'snapshots':len(snapshots),'root_turn_counts':[len(x['root_turns']) for x in resources],'active':0,'connected_environment_scopes_verified':sum(r['files_state']=='listed' for r in resources),'file_lists_unavailable':sum(r['files_state']!='listed' for r in resources)})

"""App-owned actions. Policy, human decision, execution and delivery are independent.

This is NOT an OS sandbox. Only explicitly opted-in trusted test snapshots run.
"""
import base64
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile
from threading import Thread
import time
from uuid import uuid4
from .snapshot_hosted import snapshot_bytes
from .workspaces import scan

POLICY='local-tests-v1'
PROFILE='python-unittest-v1'
LIMIT=262144
TIMEOUT=60
TTL=600
FINAL={'completed','failed','denied','blocked','expired','cancelled','execution_unknown'}

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

def policy(operation, *, supported=True, forbidden=False, valid=True, within=False):
    if not supported or forbidden or not valid:return 'deny'
    return 'allow' if within and operation!='process' else 'ask'

# The child emits a separate structured file: stdout is never used as test evidence.
HARNESS='''import unittest,sys,os,json
sys.path.insert(0, os.getcwd())
suite=unittest.defaultTestLoader.discover('tests',pattern='test_*.py')
result=unittest.TextTestRunner(verbosity=2).run(suite)
with open(sys.argv[1], 'w', encoding='utf-8') as f:
 json.dump(dict(tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped)),f)
sys.exit(0 if result.wasSuccessful() else 1)
'''


def tool(run):
    return {'type':'function','name':'run_project_tests','async':False,
      'description':'Request local Python unittest in the approved snapshot copy. The app asks the user; do not run project tests with hosted shell. Report actual returned result, never infer approval.',
      'parameters':{'type':'object','properties':{
         'snapshot_id':{'type':'string','enum':[run.snapshot_id]},
         'profile_id':{'type':'string','enum':[PROFILE]}},
         'required':['snapshot_id','profile_id'],'additionalProperties':False}}


def local_agent_options(run, *, creating=False):
    from .options import agent_options
    options=agent_options(run.settings,creating=creating)
    if getattr(run,'delegation',None) or getattr(run,'goal_id',None):options['multi_agent']={'enabled':False}
    # Explicitly clear previous function definitions when a reused session opts out.
    if run.local_tools:options['tools']=[tool(run)]
    elif getattr(run,'mcp',None) is not None:
        from .mcp import tools
        options['tools']=tools(run)
    elif not creating:options['tools']=[]
    return options


def instruction(run):
    return ('\nApp-local action instructions: request run_project_tests exactly with snapshot_id='+run.snapshot_id+
            ' and profile_id='+PROFILE+'. The app handles a human approval before local execution. '
            'Never run project tests in hosted shell, never supply approval flags, never retry a denied/expired/blocked call. '
            'After the tool result explain its actual test count, outcome and local execution/delivery distinctions.\n')


class LocalTools:
    def init_local_tools(self):
        self.local_busy=None
        for run in self.runs.values():
            actions=deepcopy(run.local_actions);dirty=False
            for a in actions:
                if a['state']=='executing':a.update(state='execution_unknown',error='localExecutionUnknown');dirty=True
                elif a['state']=='approved':a.update(state='pending',decision=None,error='localReapprove',revision=a['revision']+1);dirty=True
                if a['delivery']=='sending':a['delivery']='unknown';dirty=True
            if dirty:self.update(run,local_actions=actions)

    def put_action(self,run,aid,**changes):
        with self.changed:
            actions=deepcopy(run.local_actions)
            a=next(a for a in actions if a['id']==aid)
            a.update(changes)
            self.update(run,local_actions=actions)
            return deepcopy(a)

    def local_snapshot(self,run):
        # Verify both durable bytes and the selected current source, without changing it.
        data=snapshot_bytes(self.store,run.snapshot_id)
        pid=self.conversations[run.conversation_id]['project_id']
        if data['project_id']!=pid:raise ValueError('project mismatch')
        p=self.project_info(next(p for p in self.store.projects() if p['id']==pid))
        if p['folder_revision']!=data['folder_revision'] or p['folder']!=data['connection']:raise ValueError('connection changed')
        current=scan(p['folder'])
        allowed={e['path'] for e in current['entries'] if not e['reason']}
        if not all(e['path'] in allowed and current['bodies'].get(e['path'])==data['bodies'][e['path']] for e in data['entries']):raise ValueError('source changed')
        return data

    def capture_actions(self,run,actions):
        from .service import now
        with self.changed:
            for action in actions:
                if action.get('type')!='function_call':continue
                # IDs come from the provider's actual pending calls, not model arguments.
                if not all(isinstance(action.get(k),str) and 0<len(action[k])<=256 for k in ('turn_id','call_id','name')):continue
                if run.turn_id and action['turn_id']!=run.turn_id:continue
                key=(action['turn_id'],action['call_id'])
                fingerprint=digest({'name':action['name'],'arguments':action.get('arguments')})
                old=next((a for a in run.local_actions if (a['turn_id'],a['call_id'])==key),None)
                if old:
                    if old['input_hash']!=fingerprint:self.put_action(run,old['id'],state='blocked',error='localConflict',result=None)
                    continue
                valid=os.name=='posix' and run.local_tools and action['name']=='run_project_tests' and action.get('arguments')=={'snapshot_id':run.snapshot_id,'profile_id':PROFILE}
                error=None
                if valid:
                    try:data=self.local_snapshot(run)
                    except (ValueError,KeyError,TypeError,OSError):valid=False;error='localTargetChanged'
                decision=policy('process',supported=action['name']=='run_project_tests',valid=valid,
                                forbidden=len(run.local_actions)>=3 or run.cancel_requested)
                a={'id':str(uuid4()),'session_id':run.session_id,'turn_id':action['turn_id'],'call_id':action['call_id'],
                   'run_id':run.id,'project_id':self.conversations[run.conversation_id]['project_id'],
                   'name':action['name'],'input_hash':fingerprint,'arguments':action.get('arguments') if valid else None,
                   'operation':'process','location':'local','origin':{'kind':'unknown'},'policy':decision,'policy_version':POLICY,
                   'adapter_version':PROFILE,'rule_id':'trusted-test-confirm-v1','current_scope':{'automatic_process':False},
                   'requested_scope':{'operation':'process','profile':PROFILE,'location':'local_copy','snapshot_id':run.snapshot_id},'snapshot_id':run.snapshot_id,'target_hash':digest(data['entries']) if valid else None,
                   'profile':PROFILE,'command':[sys.executable,'-I','-B','-c','<fixed unittest harness>'],
                   'created_at':now(),'expires_at':time.time()+TTL,'revision':1,'state':'pending' if decision=='ask' else 'blocked',
                   'decision':None,'delivery':'not_sent','result':None,'error':error or ('localBlocked' if decision=='deny' else None),
                   'execution_count':0,'files':len(data['entries']) if valid else 0,'timeout_seconds':TIMEOUT,'output_limit':LIMIT}
                if run.cancel_requested:a.update(state='cancelled',error='localCancelled')
                self.update(run,local_actions=[*run.local_actions,a],status='waiting_action',error=None,
                            turn_id=action['turn_id'],submission_state='submitted',**self.budget_action_fields(run,a))
                self.budget_waiting(run,a)
            return run.local_actions

    def local_pending(self,run):
        if not self.runner:return [{'type':'function_call','name':a['name'],'arguments':a['arguments'],
                                    'turn_id':a['turn_id'],'call_id':a['call_id']} for a in run.local_actions if a['delivery']!='confirmed']
        remote=self.runner.api.retrieve(run.session_id).to_dict()
        if remote.get('status')!='requires_action':return []
        return remote.get('required_actions',[])

    def matching_pending(self,run,a):
        if a['session_id']!=run.session_id:return False
        return any(p.get('type')=='function_call' and p.get('turn_id')==a['turn_id'] and p.get('call_id')==a['call_id'] and
                   digest({'name':p.get('name'),'arguments':p.get('arguments')})==a['input_hash'] for p in self.local_pending(run))

    def expire_local(self,run):
        for a in list(run.local_actions):
            if a['state'] in ('pending','approved') and (run.cancel_requested or time.time()>=a['expires_at']):
                self.put_action(run,a['id'],state='cancelled' if run.cancel_requested else 'expired',error='localCancelled' if run.cancel_requested else 'localExpired')

    def decide_local(self,rid,aid,decision,revision):
        self.enforce_budget(self.get_run(rid))
        from .service import RequestError, now, TERMINAL
        if decision not in ('approve','deny') or type(revision) is not int:raise RequestError(400,'localInvalid')
        with self.changed:
            run=self.get_run(rid);self.expire_local(run)
            a=next((a for a in run.local_actions if a['id']==aid),None)
            if not a:raise RequestError(404,'localMissing')
            if a['revision']!=revision:raise RequestError(409,'localConflict')
            if a['decision']==decision:return run.public()
            if a['state']!='pending' or a['policy']!='ask' or run.cancel_requested or run.status in TERMINAL:raise RequestError(409,'localConflict')
            if any(old['id']!=aid and old['delivery']!='confirmed' for old in run.local_actions[:run.local_actions.index(a)]):raise RequestError(409,'localOrder')
            if decision=='approve' and self.local_busy:raise RequestError(409,'localBusy')
            self.put_action(run,aid,state='approved' if decision=='approve' else 'denied',decision=decision,decided_at=now(),error=None)
            if decision=='approve':
                self.local_busy=aid
                Thread(target=self.execute_local,args=(run,aid),daemon=True).start()
            else:Thread(target=self.deliver_local,args=(run,aid),daemon=True).start()
            return run.public()

    def execute_local(self,run,aid):
        self.enforce_budget(run)
        from .service import now
        try:
            a=next(a for a in run.local_actions if a['id']==aid)
            try:
                valid_remote=self.matching_pending(run,a)
            except Exception:
                self.put_action(run,aid,state='pending',decision=None,revision=a['revision']+1,error='localLookupFailed');return
            with self.changed:
                self.expire_local(run)
                a=next(a for a in run.local_actions if a['id']==aid)
                if a['state']!='approved':return
                if not valid_remote:
                    self.put_action(run,aid,state='blocked',error='localRemoteChanged');return
                try:data=self.local_snapshot(run)
                except (ValueError,KeyError,TypeError,OSError):
                    self.put_action(run,aid,state='blocked',error='localTargetChanged');return
                if digest(data['entries'])!=a['target_hash'] or a['policy_version']!=POLICY or a['adapter_version']!=PROFILE:
                    self.put_action(run,aid,state='blocked',error='localTargetChanged');return
                self.put_action(run,aid,state='executing',started_at=now(),start_intent=True)
            result=self.run_local_process(run,data,expires_at=a['expires_at'],on_started=lambda:self.put_action(run,aid,execution_count=a['execution_count']+1))
            with self.changed:
                current=next(a for a in run.local_actions if a['id']==aid)
                if current['state']!='executing':
                    self.put_action(run,aid,state='execution_unknown',result=result,error='localExecutionUnknown',finished_at=now())
                else:self.put_action(run,aid,state=result['execution_state'],result=result,error=result.get('error'),finished_at=now())
        except Exception:
            # No automatic replay after a process may have started, including storage failure.
            try:self.put_action(run,aid,state='execution_unknown',error='localExecutionUnknown')
            except Exception:pass
        finally:
            with self.changed:
                if self.local_busy==aid:self.local_busy=None
        self.deliver_local(run,aid)

    def run_local_process(self,run,data,timeout=TIMEOUT,on_started=None,expires_at=None):
        started=time.monotonic();output=bytearray();truncated=False;state='completed';code=None;counts=None;group_killed=False
        with tempfile.TemporaryDirectory(prefix='mini-codex-local-') as tmp:
            root=Path(tmp)/'work';root.mkdir();home=Path(tmp)/'home';home.mkdir();result_path=Path(tmp)/'result.json'
            for name,body in data['bodies'].items():
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(base64.b64decode(body,validate=True))
            env={'PATH':str(Path(sys.executable).parent)+os.pathsep+os.defpath,'HOME':str(home),'TMPDIR':tmp,
                 'LANG':'en_US.UTF-8','PYTHONIOENCODING':'utf-8'}
            self.enforce_budget(run)
            if run.stop.is_set() or expires_at is not None and time.time()>=expires_at:
                return {'execution_state':'cancelled' if run.stop.is_set() else 'expired','error':'localCancelled' if run.stop.is_set() else 'localExpired','exit_code':None,'tests':'unknown','counts':None,
                        'output':'','truncated':False,'duration_seconds':round(time.monotonic()-started,3),
                        'snapshot_id':run.snapshot_id,'target_hash':digest(data['entries']),'profile':PROFILE,'location':'local_copy','fixture':not bool(self.runner)}
            try:
                proc=subprocess.Popen([sys.executable,'-I','-B','-c',HARNESS,str(result_path)],cwd=root,env=env,
                     stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
            except OSError:
                return {'execution_state':'failed','exit_code':None,'tests':'unknown','counts':None,'error':'localStartFailed',
                        'output':'Local process could not start.','truncated':False,'duration_seconds':round(time.monotonic()-started,3),
                        'snapshot_id':run.snapshot_id,'target_hash':digest(data['entries']),'profile':PROFILE,'location':'local_copy','fixture':not bool(self.runner)}
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout,selectors.EVENT_READ)
                try:
                    if on_started:on_started()
                    while sel.get_map() or proc.poll() is None:
                        if not group_killed and (run.stop.is_set() or time.monotonic()-started>timeout):
                            state='cancelled' if run.stop.is_set() else 'failed'
                            try:os.killpg(proc.pid,signal.SIGKILL)
                            except ProcessLookupError:pass
                            group_killed=True
                        for key,_ in sel.select(.1):
                            chunk=os.read(key.fileobj.fileno(),8192)
                            if not chunk:sel.unregister(key.fileobj);continue
                            room=max(0,LIMIT-len(output));output.extend(chunk[:room]);truncated|=len(chunk)>room
                    code=proc.wait(timeout=5)
                finally:
                    # Also terminate grandchildren that closed their output before exiting.
                    if not group_killed:
                        try:os.killpg(proc.pid,signal.SIGKILL)
                        except ProcessLookupError:pass
                    proc.stdout.close()
                    proc.wait(timeout=5)
            try:
                raw=json.loads(result_path.read_text())
                if set(raw)=={'tests_run','failures','errors','skipped'} and all(type(n)is int and n>=0 for n in raw.values()):counts=raw
            except (OSError,ValueError,TypeError):pass
            tests='unknown'
            if counts and counts['tests_run']>counts['skipped']:
                tests='passed' if code==0 and not counts['failures'] and not counts['errors'] else 'failed'
            elif counts:tests='not_run'
            if state!='completed':tests='unknown'
            return {'execution_state':state,'exit_code':code,'tests':tests,'counts':counts,'output':output.decode('utf-8',errors='replace'),
                    'truncated':truncated,'duration_seconds':round(time.monotonic()-started,3),'snapshot_id':run.snapshot_id,
                    'target_hash':digest(data['entries']),'profile':PROFILE,'location':'local_copy','fixture':not bool(self.runner)}

    def deliver_local(self,run,aid):
        self.enforce_budget(run)
        from .service import now
        with self.changed:
            a=next(a for a in run.local_actions if a['id']==aid)
            if a['state'] not in FINAL or a['state']=='execution_unknown' or a['delivery'] in ('sending','confirmed') or run.cancel_requested:return
            saved=deepcopy(a)
        try:
            if not self.matching_pending(run,saved):return
        except Exception:return
        with self.changed:
            a=next(a for a in run.local_actions if a['id']==aid)
            if a['state']!=saved['state'] or a['delivery'] in ('sending','confirmed') or run.cancel_requested:return
            payload={'type':'agent.session.input.tool_result','turn_id':a['turn_id'],'call_id':a['call_id']}
            if a['result'] is not None:payload.update(success=True,output=json.dumps(a['result'],ensure_ascii=False))
            else:payload.update(success=False,error=a['error'] or 'local_'+a['state'])
            self.put_action(run,aid,delivery='sending')
        try:
            if self.runner:self.runner.api.events.create(run.session_id,events=[payload])
        except Exception:
            self.put_action(run,aid,delivery='unknown');return
        self.put_action(run,aid,delivery='confirmed',delivered_at=now())
        if not self.runner:
            result=a['result'];self.update(run,status='completed',text='## Local tool result · Fixture\n\n'+(json.dumps(result,ensure_ascii=False) if result else a['state']))
        else:self.recheck(run.id)

    def fixture_local(self,run):
        self.update(run,session_id='fixture-'+run.id,turn_id='fixture-turn-'+run.id,submission_state='fixture',settings_status='fixture')
        self.capture_actions(run,[{'type':'function_call','turn_id':run.turn_id,'call_id':'fixture-call-'+run.id,
             'name':'run_project_tests','arguments':{'snapshot_id':run.snapshot_id,'profile_id':PROFILE}}])

    def watch_local(self,run):
        with self.changed:
            if run.id in self.local_watching:return
            self.local_watching.add(run.id)
        def watch():
            from .service import TERMINAL
            try:
                while run.status not in TERMINAL:
                    with self.changed:self.expire_local(run)
                    for a in list(run.local_actions):
                        if a['state'] in FINAL:self.deliver_local(run,a['id'])
                    if self.runner:
                        try:self.runner.reconcile(self,run)
                        except Exception:pass  # Observation failure is not execution authority.
                    elif run.cancel_requested:
                        self.update(run,status='cancelled');break
                    # Wait is interruptible, but a cancelled run must still query its actual outcome.
                    time.sleep(.8)
            except Exception:
                # Persisted actions remain available; a later read can restart observation.
                pass
            finally:
                with self.changed:self.local_watching.discard(run.id)
        Thread(target=watch,daemon=True).start()

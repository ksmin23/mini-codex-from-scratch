"""Public tool-item observations; receipt time never claims execution or reasoning time."""
from threading import Thread
import re
import json
import hashlib
from urllib.parse import urlsplit
from .mcp import failure_code,empty_result
import sqlite3

TOOLS={'command_execution','function_call','function_call_output','mcp_call','web_search_call'}
STATES={'in_progress','completed','failed','incomplete','queued','waiting','cancelled'}

def excerpt(value,limit=4000):
    if not isinstance(value,str):return None
    value=re.sub(r'sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}','[redacted]',value)
    value=re.sub(r'(?i)Bearer\s+\S+','Bearer [redacted]',value)
    return value[:limit]+('…' if len(value)>limit else '')

def source_urls(value):
    sources=[]
    for candidate in re.findall(r'https?://[^\s<>"\\]+',value or ''):
        candidate=candidate.rstrip('.,);')
        try:parsed=urlsplit(candidate)
        except ValueError:continue
        if parsed.hostname not in {'developers.openai.com','platform.openai.com','learn.chatgpt.com'} or parsed.username or parsed.password:continue
        if candidate not in sources:sources.append(candidate)
        if len(sources)==20:break
    return sources

class Progress:
    def record_item(self,run,item,source='history',event_id=None,order=None):
        from .service import now
        if not run.turn_id or item.get('turn_id')!=run.turn_id or item.get('type') not in TOOLS:return
        if not isinstance(item.get('id'),str):return
        status=item.get('status')
        if status not in STATES:return
        with self.changed:
            events=[dict(e)for e in run.events];key='item:'+item['id'];old=next((e for e in events if e['id']==key),None)
            if old and event_id and event_id in old.get('event_ids',[]):return
            if not old and len(events)>=200:
                if not run.progress_truncated:self.update(run,progress_truncated=True)
                return
            row=dict(old) if old else {'id':key,'item_id':item['id'],'turn_id':run.turn_id,'kind':item['type'],
                'observed_at':now(),'time_source':'history_retrieval' if source=='history' else 'stream_receipt',
                'event_ids':[],'sequence':len(events)}
            if not old or old['status'] in ('in_progress','queued','waiting') or status not in ('in_progress','queued','waiting'):
                row['status']=status
                for name in ('command','output','name','server_label','cwd'):
                    if isinstance(item.get(name),str):row[name]=excerpt(item[name],1000 if name=='command' else 4000)
                for name in ('exit_code','duration_ms'):
                    if type(item.get(name)) is int:row[name]=item[name]
            if item['type']=='mcp_call' and (not old or old['status'] in ('in_progress','queued','waiting') or status not in ('in_progress','queued','waiting')):
                for field in ('output','error','arguments'):
                    if field in item and item[field] is not None:
                        raw=json.dumps(item[field],ensure_ascii=False,sort_keys=True)
                        row[field]=excerpt(raw,65536)
                        row[field+'_truncated']=len(raw.encode())>65536
                        if row[field+'_truncated']:
                            row[field]=excerpt(raw.encode()[:65536].decode('utf-8','ignore'),65536)
                            row[field+'_sha256']=hashlib.sha256(raw.encode()).hexdigest()
                if 'output' in item:row['empty_result']=empty_result(item['output'])
                if item.get('error') is not None:row['error_code']=failure_code(item['error'])
                row['sources']=source_urls(row.get('output'))
            if run.skill and item['type']=='command_execution':
                row['output']='[Hosted Skill command output omitted]'
                command=item.get('command','')
                if any(path in command for path in ('SKILL.md','report-template.md')):
                    row['output']='[Skill file content omitted]';row.pop('cwd',None)
                    import shlex
                    try:argv=shlex.split(command)
                    except ValueError:argv=[]
                    reads=bool(argv) and argv[0] in ('cat','/bin/cat') and len(argv)==2 and argv[1].endswith('/docs-research/SKILL.md')
                    if reads and status=='completed' and item.get('exit_code')==0:
                        raw=item.get('output');expected=next(f['sha256'] for f in run.skill['manifest'] if f['path']=='SKILL.md')
                        if source!='fixture' and (not isinstance(raw,str) or hashlib.sha256(raw.encode()).hexdigest()!=expected):reads=False
                        if reads:self.update(run,skill_read={'item_id':item['id'],'source':source,'file':'SKILL.md' if 'SKILL.md' in command else 'references/report-template.md','bundle_hash':run.skill['bundle_hash'],'observed_at':now(),'fixture':source=='fixture'})
            row['source']=source if not old or old['source']==source else 'stream+history'
            if event_id:row['event_ids']=(row['event_ids']+[event_id])[-16:]
            if source=='history' and order is not None:row['history_order']=order
            if old==row:return
            row['last_observed_at']=now()
            if old:events[events.index(old)]=row
            else:events.append(row)
            events.sort(key=lambda e:e.get('history_order',100000+e['sequence']))
            self.update(run,events=events,progress_state='fixture' if source=='fixture' else 'streaming' if source=='stream' else run.progress_state)
            if run.mcp and source!='fixture' and len([e for e in events if e['kind']=='mcp_call'])>=5 and not run.cancel_requested:
                self.update(run,mcp={**run.mcp,'stop_reason':'mcpCallLimit','observed_calls':len([e for e in events if e['kind']=='mcp_call'])})
                self.cancel(run.id,reason='mcp_call_limit')

    def record_usage(self,run,usage,source):
        from .service import now
        if not isinstance(usage,dict):return
        values={k:v for k,v in usage.items() if k in ('input_tokens','output_tokens','total_tokens') and type(v) is int and v>=0}
        # Keep the observation and shared accounting in one critical section;
        # a lower concurrent snapshot must not hide a higher unbooked total.
        with self.changed:
            if values and (not run.activity_usage or run.activity_usage['values']!=values or run.activity_usage['source']!=source):
                self.update(run,activity_usage={'values':values,'source':source,'observed_at':now()})
            if values:self.delegation_usage_changed(run)

    def observe_goal_message(self,run,item,source):
        if not run.goal_id or run.goal_output is None:return
        from .goal_output import observe
        with self.changed:
            value=observe(run.goal_output,item,run.turn_id,source)
            if value!=run.goal_output:self.update(run,goal_output=value)

    def observe_progress(self,run,event):
        if event.get('session_id')!=run.session_id or event.get('turn_id')!=run.turn_id:return
        kind=event.get('type')
        if kind in ('agent.session.turn.item.added','agent.session.turn.item.done'):
            self.observe_goal_message(run,event.get('item') or {},'stream')
            self.record_item(run,event.get('item') or {},'stream',event.get('event_id'))
        if kind=='agent.session.turn.completed':self.record_usage(run,event.get('usage'),'stream.usage')

    def refresh_progress(self,rid):
        from .service import RequestError
        with self.changed:
            run=self.get_run(rid)
            if not self.runner or not run.session_id or not run.turn_id:raise RequestError(409,'progressUnavailable')
            if rid in self.progress_fetching:return run.public()
            self.update(run,progress_state='refreshing');self.progress_fetching.add(rid)
        def work():
            try:self.runner.collect_progress(self,run)
            finally:
                with self.changed:self.progress_fetching.discard(rid)
        Thread(target=work,daemon=True).start()
        return run.public()

class AgentProgress:
    def collect_progress(self,service,run,items=None):
        try:
            if items is None:items=(self.run_api(run,service) if getattr(run,'delegation',None) or getattr(run,'goal_id',None) else self.api).items.list(run.session_id,order='asc')
            index=0
            for item in items:
                data=item if isinstance(item,dict) else item.to_dict()
                if data.get('turn_id')!=run.turn_id:continue
                service.observe_goal_message(run,data,'history')
                service.record_item(run,data,'history',order=index);index+=1
            turn=(self.run_api(run,service) if getattr(run,'delegation',None) or getattr(run,'goal_id',None) else self.api).turns.retrieve(run.turn_id,session_id=run.session_id).to_dict()
            service.record_usage(run,turn.get('usage'),'turn.usage')
            service.observe_budget(run,{},turn.get('usage'))
            service.update(run,progress_state='reconciled')
        except sqlite3.Error:raise
        except Exception:service.update(run,progress_state='partial' if run.events else 'unavailable')

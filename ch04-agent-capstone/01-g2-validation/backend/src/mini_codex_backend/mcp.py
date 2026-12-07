"""Small anonymous read-only MCP contract; no arbitrary URLs, credentials or processes."""
from copy import deepcopy
import hashlib
import json
from datetime import datetime,timezone
from .approval import SettingsApplyError

URL='https://developers.openai.com/mcp'
SEARCH='search_openai_docs'
class McpSettingsError(SettingsApplyError):pass

def confirmation_error(exc):
    """Allowlisted diagnostics only: never serialize exception text/body/URL."""
    name=type(exc).__name__
    kind=('timeout' if name in ('TimeoutError','APITimeoutError','ReadTimeout','ConnectTimeout') else
          'connection_error' if name=='APIConnectionError' else
          'configuration_mismatch' if isinstance(exc,SettingsApplyError) else
          'invalid_response' if isinstance(exc,(ValueError,TypeError,KeyError)) else 'lookup_error')
    code=getattr(exc,'status_code',None)
    row={'kind':kind}
    if type(code)is int and 100<=code<=599:row.update(kind='http_error',http_status=code)
    return row

def failure_code(error):
    if not isinstance(error,dict):return 'mcpFailureUnknown'
    if error.get('status_code') in (401,403):return 'mcpAuthNeeded'
    code=error.get('code')
    return {'timeout':'mcpTimedOut','connection_error':'mcpConnectionFailed'}.get(code,'mcpFailureUnknown') if isinstance(code,str) else 'mcpFailureUnknown'

def empty_result(output):
    if not isinstance(output,dict):return None
    if isinstance(output.get('hits'),list):return not output['hits']
    for block in output.get('content',[]) if isinstance(output.get('content'),list) else []:
        if isinstance(block,dict) and isinstance(block.get('text'),str):
            try:value=json.loads(block['text'])
            except (ValueError,RecursionError):continue
            if isinstance(value,dict) and isinstance(value.get('hits'),list):return not value['hits']
    return None


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def registration(value):
    if not isinstance(value,dict) or set(value)-{'openai_docs'}:raise ValueError()
    rows=[]
    for name,row in value.items():
        if not isinstance(row,dict) or set(row)-{'url','enabled','enabled_tools'}:raise ValueError()
        if row.get('url')!=URL or type(row.get('enabled',True))is not bool or row.get('enabled_tools')!=[SEARCH]:raise ValueError()
        item={'id':name,'url':URL,'enabled':row.get('enabled',True),'enabled_tools':[SEARCH],'connection_origin':'service'}
        rows.append({**item,'hash':digest(item)})
    return tuple(rows)

def select(settings,ids):
    from .service import RequestError
    if not isinstance(ids,list) or len(ids)>1 or any(type(i)is not str for i in ids) or len(ids)!=len(set(ids)):
        raise RequestError(400,'mcpInvalidSelection')
    rows={r['id']:r for r in settings.mcp_servers if r['enabled']}
    if any(i not in rows for i in ids):raise RequestError(409,'mcpUnavailable')
    return [deepcopy(rows[i]) for i in ids]

def tools(run):
    return [{'type':'mcp','server_label':s['id'],'transport':{'type':'http','server_url':s['url']},
             'allowed_tools':s['enabled_tools'],'connection_origin':'service','required':True} for s in (run.mcp or {}).get('servers',[])]

def confirm(service,run,data):
    if run.mcp is None:return
    agent=data.get('agent') if isinstance(data,dict) else None
    actual=agent.get('tools') if isinstance(agent,dict) else None
    valid=isinstance(actual,list)
    expected=tools(run)
    actual_mcp=[x for x in actual if isinstance(x,dict) and x.get('type')=='mcp'] if valid else []
    valid=valid and len(actual_mcp)==len(expected)
    for a,b in zip(actual_mcp,expected):
        transport=a.get('transport')
        if not isinstance(transport,dict):valid=False;continue
        valid=valid and all(a.get(k)==b[k] for k in ('server_label','allowed_tools','connection_origin','required')) and transport.get('type')=='http' and transport.get('server_url')==URL
    service.update(run,mcp={**run.mcp,'status':'confirmed' if valid else 'unconfirmed',
                           'confirmation_reason':None if valid else 'mcp_mismatch',
                           'confirmation_error':None if valid else {'kind':'configuration_mismatch'},
                           'checked_at':datetime.now(timezone.utc).isoformat()})
    if not valid:raise McpSettingsError()

class MCP:
    def mcp_selection(self,cid,ids):
        from .service import ACTIVE,RequestError,now
        with self.changed:
            c=self.snapshot(cid)
            if any(r['status']in ACTIVE or self.unsettled_steering(self.runs[r['id']])for r in c['runs']):raise RequestError(409,'runActive')
            if self.skill_bound(c) and ids!=c.get('mcp_selection',[]):raise RequestError(409,'skillLocked')
            if c.get('skill_selection') and not self.skill_bound(c) and ids!=['openai_docs']:
                raise RequestError(409,'skillDependency')
            select(self.settings,ids)
            row={**self.conversations[cid],'mcp_selection':list(ids),'revision':c['revision']+1,'updated_at':now()}
            self.store.save(row);self.conversations[cid]=row;self.changed.notify_all()
            return self.snapshot(cid)

    def fixture_mcp(self,run):
        self.update(run,settings_status='fixture',submission_state='fixture',session_id='fixture-'+run.conversation_id,turn_id='fixture-'+run.id,mcp={**run.mcp,'status':'fixture'})
        self.record_item(run,{'id':'mcp-'+run.id,'turn_id':run.turn_id,'type':'mcp_call','name':SEARCH,'server_label':'openai_docs','status':'in_progress'},'fixture')
        if run.stop.wait(1):self.update(run,status='cancelled');return
        if run.prompt=='/mcp-error':
            self.record_item(run,{'id':'mcp-'+run.id,'turn_id':run.turn_id,'type':'mcp_call','status':'failed','error':'Connection failed (fixture)'},'fixture')
            self.update(run,status='failed',error='mcpConnectionFailed');return
        if run.prompt=='/mcp-empty':
            self.record_item(run,{'id':'mcp-'+run.id,'turn_id':run.turn_id,'type':'mcp_call','status':'completed','output':{'hits':[]}},'fixture')
            self.update(run,status='completed',text='No search results (fixture).');return
        output={'content':[{'type':'text','text':'HTTP service connects from OpenAI; environment connects from the selected session environment. https://developers.openai.com/api/docs/guides/agents-api/tools/mcp'}]}
        self.record_item(run,{'id':'mcp-'+run.id,'turn_id':run.turn_id,'type':'mcp_call','name':SEARCH,'server_label':'openai_docs','status':'completed','output':output},'fixture')
        self.update(run,text='**MCP (fixture)**\n\nHTTP/service: OpenAI service.\n\nHTTP/environment: session environment.\n\n[Documentation](https://developers.openai.com/api/docs/guides/agents-api/tools/mcp)',status='completed',progress_state='fixture')

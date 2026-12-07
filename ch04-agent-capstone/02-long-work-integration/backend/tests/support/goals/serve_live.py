"""Bounded, restartable live evidence server. Never reset or remove its ledger."""
import json,sys,time
from pathlib import Path
from threading import RLock,Thread
from http.server import ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT/'backend/src'))
from mini_codex_backend.service import Service
from mini_codex_backend.storage import Store
from mini_codex_backend.agents import Agents
from mini_codex_backend.config import load_settings,api_key
from mini_codex_backend.server import Handler
OUT=Path(__file__).parent/'evidence';LEDGER=OUT/'live-ledger.json';lock=RLock();current=None
LIMITS={'inputs':3,'sessions':2,'reads':80,'subscriptions':4,'tokens':180000,'seconds':600,'session_spend_cents':50}
def change(fn):
 with lock:
  d=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'limits':LIMITS,'started_at':None,'inputs':0,'sessions':0,'reads':0,'subscriptions':0,'usage':{},'calls':[],'closed':False}
  result=fn(d);LEDGER.write_text(json.dumps(d,ensure_ascii=False,indent=2));return result
class Guard:
 def __init__(self,raw,path='sessions'):self.raw,self.path=raw,path
 def __getattr__(self,name):
  value=getattr(self.raw,name)
  if not callable(value):return Guard(value,self.path+'.'+name)
  def call(*args,**kw):
   types=[e.get('type') for e in kw.get('events',[])]
   creating=self.path=='sessions' and name=='create';input_=bool(creating and kw.get('input') or name=='stream' and kw.get('input') or 'agent.session.input.message' in types)
   cancel='agent.session.input.cancel' in types
   read=name in ('list','retrieve') or cancel
   counters=([('sessions',1)] if creating else [])+([('inputs',1)] if input_ else [])+([('reads',1)] if read else [])+([('subscriptions',1)] if name=='stream' or creating and kw.get('stream') else [])
   def reserve(d):
    if d['closed'] or d.get('inputs_closed') and input_ or d['started_at'] and time.time()>=d['started_at']+600:raise RuntimeError('live envelope closed')
    cleanup=cancel or current and any(r.stop.is_set() and r.status not in ('completed','failed','cancelled') for r in current.runs.values())
    if input_ and (d.get('inputs_closed') or sum(d['usage'].values())>=180000 or d['started_at'] and time.time()>=d['started_at']+540):raise RuntimeError('input envelope closed')
    if read and d['reads']>=(80 if cleanup else 64):raise RuntimeError('read envelope closed')
    if any(d[k]+n>LIMITS[k] for k,n in counters):raise RuntimeError('count envelope closed')
    if input_ and d['started_at'] is None:d['started_at']=time.time()
    for k,n in counters:d[k]+=n
    d['calls'].append({'method':self.path+'.'+name,'at':time.time(),'input':input_,'cancel':cancel});return len(d['calls'])-1
   index=change(reserve)
   try:result=value(*args,**kw);change(lambda d:d['calls'][index].update(returned_at=time.time()));return result
   except Exception as e:change(lambda d:d['calls'][index].update(error=type(e).__name__,http_status=getattr(e,'status_code',None)));raise
  return call
class AuditedService(Service):
 def update(self,run,**kw):
  result=super().update(run,**kw)
  n=(run.activity_usage or {}).get('values',{}).get('total_tokens')
  if type(n)is int:
   def account(d):d['usage'][run.id]=max(n,d['usage'].get(run.id,0))
   change(account)
  return result
if __name__=='__main__':
 OUT.mkdir(exist_ok=True);change(lambda d:None)
 if json.loads(LEDGER.read_text())['closed']:raise SystemExit('Closed ledger, no replay')
 key=api_key()
 if not key:raise SystemExit('Credential unavailable')
 settings=load_settings(Path(__file__).with_name('live.toml'),sqlite_home='/tmp/mini-goals-g1-live')
 runner=Agents(key,settings);runner.api=Guard(runner.api)
 current=AuditedService(settings,runner,Store(settings.sqlite_home));current.restore();current.start_budget_watch()
 def envelope_watch():
  while not current.budget_stop.wait(.5):
   with lock:d=json.loads(LEDGER.read_text())
   if d['started_at'] is None:continue
   elapsed=time.time()-d['started_at'];over=sum(d['usage'].values())>=LIMITS['tokens']
   if over or elapsed>=540:
    change(lambda row:row.update(inputs_closed=True))
    for r in list(current.runs.values()):
     if r.status not in ('completed','failed','cancelled') and not r.cancel_requested:current.cancel(r.id,reason='verification_envelope')
   if elapsed>=600:
    change(lambda row:row.update(closed=True,closed_at=time.time(),close_reason='hard_deadline'))
    current.budget_stop.set();return
 Thread(target=envelope_watch,daemon=True).start()
 with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as server:
  server.service=current;server.config_error=None;server.mode='agents';server.daemon_threads=True
  print('G1 live ready; no inputs sent',flush=True)
  try:server.serve_forever()
  except KeyboardInterrupt:pass
  finally:current.budget_stop.set()

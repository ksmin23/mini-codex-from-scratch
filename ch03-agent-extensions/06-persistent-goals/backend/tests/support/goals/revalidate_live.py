"""Separate bounded G1 revalidation. Original ledger and evidence remain immutable."""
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
OUT=Path(__file__).parent/'evidence/revalidation-2026-11-29'
LEDGER=OUT/'ledger.json';DB='/tmp/mini-g1-revalidation-live';lock=RLock();current=None
LIMITS={'inputs':4,'sessions':3,'reads':120,'subscriptions':5,'tokens':300000,'seconds':900,'cleanup_reads':30,'cleanup_seconds':120,'session_spend_cents':50}
def change(fn):
 with lock:
  d=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'limits':LIMITS,'started_at':None,'inputs':0,'sessions':0,'reads':0,'subscriptions':0,'usage':{},'calls':[],'closed':False}
  result=fn(d);LEDGER.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');return result
class Guard:
 def __init__(self,raw,path='sessions'):self.raw,self.path=raw,path
 def __getattr__(self,name):
  value=getattr(self.raw,name)
  if not callable(value):return Guard(value,self.path+'.'+name)
  def invoke(*args,**kw):
   types=[e.get('type') for e in kw.get('events',[])]
   creating=self.path=='sessions' and name=='create'
   input_=bool(creating and kw.get('input') or name=='stream' and kw.get('input') or 'agent.session.input.message' in types)
   cancel='agent.session.input.cancel' in types
   read=name in ('list','retrieve') or cancel
   counts=([('sessions',1)] if creating else [])+([('inputs',1)] if input_ else [])+([('reads',1)] if read else [])+([('subscriptions',1)] if name=='stream' or creating and kw.get('stream') else [])
   def reserve(d):
    elapsed=0 if d['started_at'] is None else time.time()-d['started_at']
    if d['closed'] or elapsed>=LIMITS['seconds']:raise RuntimeError('verification envelope closed')
    cleanup=cancel or bool(d.get('inputs_closed')) or current and any(r.stop.is_set() for r in current.runs.values())
    if input_ and (d.get('inputs_closed') or sum(d['usage'].values())>=LIMITS['tokens'] or elapsed>=LIMITS['seconds']-LIMITS['cleanup_seconds']):raise RuntimeError('verification input closed')
    if read and d['reads']>=LIMITS['reads']-(0 if cleanup else LIMITS['cleanup_reads']):raise RuntimeError('verification reads closed')
    if any(d[k]+n>LIMITS[k] for k,n in counts):raise RuntimeError('verification count closed')
    if input_ and d['started_at'] is None:d['started_at']=time.time()
    for k,n in counts:d[k]+=n
    d['calls'].append({'method':self.path+'.'+name,'at':time.time(),'input':input_,'cancel':cancel});return len(d['calls'])-1
   idx=change(reserve)
   try:result=value(*args,**kw);change(lambda d:d['calls'][idx].update(returned_at=time.time()));return result
   except Exception as e:change(lambda d:d['calls'][idx].update(error=type(e).__name__,http_status=getattr(e,'status_code',None)));raise
  return invoke
class Audited(Service):
 def update(self,run,**kw):
  result=super().update(run,**kw)
  n=(run.activity_usage or {}).get('values',{}).get('total_tokens')
  if type(n)is int:change(lambda d:d['usage'].update({run.id:max(n,d['usage'].get(run.id,0))}))
  return result
class Saved(Handler):
 def do_POST(self):
  if self.path=='/api/selection':return super().do_POST()
  self.close_connection=True;self.reply(403,{'error':'accessDenied'})
if __name__=='__main__':
 saved='--saved' in sys.argv
 OUT.mkdir(exist_ok=True,parents=True)
 settings=load_settings(Path(__file__).with_name('live.toml'),sqlite_home=DB)
 if saved:current=Service(settings,object(),Store(DB))
 else:
  change(lambda d:None)
  if json.loads(LEDGER.read_text())['closed']:raise SystemExit('Closed ledger: no replay')
  key=api_key()
  if not key:raise SystemExit('Credential unavailable')
  runner=Agents(key,settings);runner.api=Guard(runner.api)
  current=Audited(settings,runner,Store(DB));current.restore();current.start_budget_watch()
  def watch():
   while not current.budget_stop.wait(.5):
    with lock:d=json.loads(LEDGER.read_text())
    if d['started_at'] is None:continue
    elapsed=time.time()-d['started_at']
    if sum(d['usage'].values())>=LIMITS['tokens'] or elapsed>=LIMITS['seconds']-LIMITS['cleanup_seconds']:
     change(lambda row:row.update(inputs_closed=True))
     for r in list(current.runs.values()):
      if r.status not in ('completed','failed','cancelled') and not r.cancel_requested:current.cancel(r.id,reason='verification_envelope')
    if elapsed>=LIMITS['seconds']:
     change(lambda row:row.update(closed=True,closed_at=time.time(),close_reason='hard_deadline'));return
  Thread(target=watch,daemon=True).start()
 with ThreadingHTTPServer(('127.0.0.1',8765),Saved if saved else Handler) as server:
  server.service=current;server.config_error=None;server.mode='agents';server.daemon_threads=True
  print('G1 revalidation ready; no input submitted',flush=True)
  try:server.serve_forever()
  except KeyboardInterrupt:pass
  finally:current.budget_stop.set()

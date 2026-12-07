"""Fresh bounded phase-boundary validation; old ledgers are never reopened."""
import sys,time,json
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parent))
import revalidate_live as v
from phase_ledger import change
v.change=lambda fn:change(v.LEDGER,v.LIMITS,fn)
from mini_codex_backend.config import load_settings,api_key
from mini_codex_backend.agents import Agents
from mini_codex_backend.storage import Store
from mini_codex_backend.service import Service
v.OUT=Path(__file__).parent/'evidence/phase-validation-2026-11-29'
v.LEDGER=v.OUT/'ledger.json';v.DB='/tmp/mini-g1-phase-validation'
v.LIMITS={'inputs':4,'sessions':3,'reads':120,'subscriptions':5,'tokens':300000,'seconds':900,'cleanup_reads':30,'cleanup_seconds':120,'session_spend_cents':50}
def envelope_state(d,at):
 if d['started_at'] is None:return 'idle'
 elapsed=at-d['started_at']
 if elapsed>=v.LIMITS['seconds']:return 'closed'
 if elapsed>=v.LIMITS['seconds']-v.LIMITS['cleanup_seconds'] or sum(d['usage'].values())>=v.LIMITS['tokens']:return 'cleanup'
 return 'active'

def main(service_class=None):
 v.OUT.mkdir(parents=True,exist_ok=True)
 saved='--saved' in sys.argv
 settings=load_settings(Path(__file__).with_name('live.toml'),sqlite_home=v.DB)
 if saved:s=v.current=Service(settings,object(),Store(v.DB))
 else:
  v.change(lambda d:None)
  if json.loads(v.LEDGER.read_text())['closed']:raise SystemExit('Closed ledger: no replay')
  key=api_key()
  if not key:raise SystemExit('Credential unavailable')
  runner=Agents(key,settings);runner.api=v.Guard(runner.api)
  s=v.current=(service_class or v.Audited)(settings,runner,Store(v.DB));s.restore();s.start_budget_watch()
  def watch():
   while not s.budget_stop.wait(.5):
    with v.lock:d=json.loads(v.LEDGER.read_text())
    state=envelope_state(d,time.time())
    if state=='closed':v.change(lambda row:row.update(closed=True,closed_at=time.time(),close_reason='hard_deadline'));return
    if state=='cleanup':
     v.change(lambda row:row.update(inputs_closed=True))
     for r in list(s.runs.values()):
      if r.status not in ('completed','failed','cancelled') and not r.cancel_requested:s.cancel(r.id,reason='verification_envelope')
  Thread(target=watch,daemon=True).start()
 with ThreadingHTTPServer(('127.0.0.1',8765),v.Saved if saved else v.Handler) as server:
  server.service=s;server.config_error=None;server.mode='agents';server.daemon_threads=True
  print('Phase validation ready; saved='+str(saved)+'; no input submitted',flush=True)
  try:server.serve_forever()
  except KeyboardInterrupt:pass
  finally:s.budget_stop.set()

if __name__=='__main__':main()

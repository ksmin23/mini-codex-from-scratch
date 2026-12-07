"""Durable app protection. Read observation and time enforcement are independent.

Usage/spend are best-effort high-water observations, never billing guarantees.
"""
from copy import deepcopy
from datetime import datetime
from threading import Event,Thread
import sqlite3
import time

TERMINAL={'completed','failed','cancelled'}
SESSION_REASONS={'budgetSessionTokens','budgetSessionSpend','budgetInputs','budgetPolicyChanged','budgetUnconfirmed','budgetNewSession'}

class BudgetError(Exception):
 def __init__(self,code):self.code=code

def new_budget(settings,fixture=False):
 if not settings.budget_enabled:return None
 values={k.removeprefix('budget_'):v for k,v in settings.public().items() if k.startswith('budget_')}
 start=time.time()
 return {'version':1,'limits':values,'session_policy':{'spend_limit_cents':values['session_spend_limit_cents'],'token_limit':values['session_token_limit'],'max_inputs':values['max_session_inputs']},
         'started_at':start,'deadline_at':start+values['run_timeout_seconds'],'approval_deadlines':{},
         'confirmation':'fixture' if fixture else 'unconfirmed','created_by_run':False,'input_keys':[],'session_inputs':0,
         'run_tokens':None,'session_tokens':None,'consumed_cents':None,'checked_at':None,
         'reason':None,'state':'active','cancel_state':'not_requested'}

def token_total(value):
 if isinstance(value,dict) and type(value.get('total_tokens'))is int and value['total_tokens']>=0:return value['total_tokens']
 return None

class Budgets:
 def init_budgets(self):
  self.budget_stop=Event();self.budget_monitor_started=False
  self.budget_emergency={};self.budget_approval_clocks={};self.budget_workers=set();self.budget_poll_due={};self.budget_cancel_due={};self.budget_clocks={}
  for r in self.runs.values():
   if r.budget:
    if not isinstance(r.budget,dict) or r.budget.get('version')!=1:raise sqlite3.DatabaseError('invalid stored budget')
    self.arm_budget_clock(r)
    for action in r.local_actions:self.budget_waiting(r,action)
    for aid,deadline in r.budget['approval_deadlines'].items():
     self.budget_approval_clocks[(r.id,aid)]=time.monotonic()+max(0,min(r.budget['limits']['approval_wait_timeout_seconds'],deadline-time.time()))

 def arm_budget_clock(self,run):
  b=run.budget
  # A backward wall-clock change on restart cannot grant more than one full limit.
  remaining=max(0,min(b['limits']['run_timeout_seconds'],b['deadline_at']-time.time()))
  self.budget_clocks[run.id]=time.monotonic()+remaining

 def set_budget(self,run,**changes):
  with self.changed:
   if not run.budget:return
   b=deepcopy(run.budget);b.update(changes);self.update(run,budget=b)
   if 'deadline_at'in changes:self.arm_budget_clock(run)

 def related_budget_runs(self,run):
  return [r for r in self.runs.values() if r.budget and (r.id==run.id or run.session_id and r.session_id==run.session_id)]

 def check_budget_history(self,run,previous):
  # An inline follow-up always provisions a fresh hosted coding Session.
  if not run.budget or run.inline_feedback:return
  latest=next((r for r in reversed(previous) if r.get('session_id')),None)
  if not latest:return
  b=latest.get('budget')
  if not b:raise BudgetError('budgetNewSession')
  if b['session_policy']!=run.budget['session_policy']:raise BudgetError('budgetPolicyChanged')
  if b['reason']in SESSION_REASONS:raise BudgetError(b['reason'])
  keys={k for r in self.runs.values() if r.session_id==latest['session_id'] and r.budget for k in r.budget['input_keys']}
  if len(keys)>=b['session_policy']['max_inputs']:raise BudgetError('budgetInputs')
  if b['session_tokens']is not None and b['session_tokens']>=b['session_policy']['token_limit']:raise BudgetError('budgetSessionTokens')
  if b['consumed_cents']is not None and b['consumed_cents']>=b['session_policy']['spend_limit_cents']:raise BudgetError('budgetSessionSpend')

 def authorize_budget_input(self,run,key):
  from .service import RequestError
  try:self.reserve_budget_input(run,key)
  except RequestError as exc:raise BudgetError(exc.code) from None

 def reserve_budget_input(self,run,key):
  from .service import RequestError
  self.enforce_budget(run)
  with self.changed:
   if not run.budget:return
   b=run.budget
   if b['reason'] or run.cancel_requested:raise RequestError(409,b['reason'] or 'budgetStopped')
   others=self.related_budget_runs(run)
   stopped=next((r.budget['reason'] for r in others if r.budget['reason']in SESSION_REASONS),None)
   if stopped:raise RequestError(409,stopped)
   keys={k for r in others for k in r.budget['input_keys']}
   if key in keys:return
   if len(keys)>=b['session_policy']['max_inputs']:
    self.request_budget_stop(run,'budgetInputs');raise RequestError(409,'budgetInputs')
   self.set_budget(run,input_keys=[*b['input_keys'],key],session_inputs=len(keys)+1)

 def budget_create_options(self,run):
  if not run.budget:return {}
  self.enforce_budget(run)
  if run.stop.is_set():raise BudgetError(run.budget['reason'] or 'budgetStopped')
  self.set_budget(run,created_by_run=True)
  return {'spend_control':{'limit':run.budget['session_policy']['spend_limit_cents']}}

 def confirm_budget(self,run,data):
  if not run.budget:return
  with self.changed:
   b=run.budget
   others=[r for r in self.related_budget_runs(run) if r.id!=run.id and r.budget['confirmation']=='confirmed']
   if not b['created_by_run'] and not others:raise BudgetError('budgetNewSession')
   if any(r.budget['session_policy']!=b['session_policy'] for r in others):raise BudgetError('budgetPolicyChanged')
   spend=data.get('spend_control')
   if not isinstance(spend,dict) or type(spend.get('limit'))is not int or spend['limit']!=b['session_policy']['spend_limit_cents']:
    raise BudgetError('budgetUnconfirmed')
   self.set_budget(run,confirmation='confirmed')
  self.observe_budget(run,data,None)

 def budget_action_fields(self,run,action):
  if not run.budget:return {}
  b=deepcopy(run.budget)
  b['approval_deadlines'][action['id']]=datetime.fromisoformat(action['created_at']).timestamp()+b['limits']['approval_wait_timeout_seconds']
  return {'budget':b}

 def budget_waiting(self,run,action):
  if not run.budget:return
  with self.changed:
   if action['id']not in run.budget['approval_deadlines']:
    self.set_budget(run,approval_deadlines=self.budget_action_fields(run,action)['budget']['approval_deadlines'])
   key=(run.id,action['id']);deadline=run.budget['approval_deadlines'][action['id']]
   if key not in self.budget_approval_clocks:
    self.budget_approval_clocks[key]=time.monotonic()+max(0,min(run.budget['limits']['approval_wait_timeout_seconds'],deadline-time.time()))

 def observe_budget(self,run,session,usage):
  if not run.budget:return
  with self.changed:
   b=run.budget;changes={};total=token_total(usage);session_total=token_total(session.get('usage'))
   spent=(session.get('spend_control')or{}).get('consumed')
   for key,value in [('run_tokens',total),('session_tokens',session_total),('consumed_cents',spent)]:
    if type(value)is int and value>=0 and (b[key]is None or value>b[key]):changes[key]=value
   if changes or session:changes['checked_at']=time.time();self.set_budget(run,**changes)
   if session.get('status')=='budget_reached':self.request_budget_stop(run,'budgetSessionSpend')
  self.enforce_budget(run)

 def enforce_budget(self,run):
  if not run.budget or run.status in TERMINAL:return
  with self.changed:
   b=run.budget;reason=b['reason'];policy=b['session_policy']
   if not reason:
    reason=next((r.budget['reason'] for r in self.related_budget_runs(run) if r.id!=run.id and r.budget['reason']in SESSION_REASONS),None)
    deadline=self.budget_clocks.get(run.id)
    if time.time()>=b['deadline_at'] or deadline is not None and time.monotonic()>=deadline:reason=reason or 'budgetRunTime'
    if any(a['state']=='pending' and (time.time()>=b['approval_deadlines'].get(a['id'],float('inf')) or time.monotonic()>=self.budget_approval_clocks.get((run.id,a['id']),float('inf'))) for a in run.local_actions):reason=reason or 'budgetApprovalTime'
    if b['run_tokens']is not None and b['run_tokens']>=b['limits']['run_token_limit']:reason=reason or 'budgetRunTokens'
    if b['session_tokens']is not None and b['session_tokens']>=policy['token_limit']:reason='budgetSessionTokens'
    if b['consumed_cents']is not None and b['consumed_cents']>=policy['spend_limit_cents']:reason='budgetSessionSpend'
   if reason:self.request_budget_stop(run,reason)

 def request_budget_stop(self,run,reason):
  with self.changed:
   if not run.budget or run.status in TERMINAL:return
   if not run.budget['reason']:
    b=deepcopy(run.budget);b.update(reason=reason,state='stop_requested',
        cancel_state='request_accepted' if b['cancel_state']=='request_accepted' else 'pending')
    try:self.update(run,budget=b,cancel_requested=True,status='cancelling' if self.runner else 'cancelled')
    except sqlite3.Error:
     self.budget_emergency[run.id]=reason;run.stop.set();raise
    self.budget_emergency.pop(run.id,None)
   run.stop.set()
   if (getattr(run,'delegation',None) or {}).get('role')=='parent':self.cancel_delegation(run,reason='budget')
   self.expire_local(run)

 def block_budget(self,run,reason):
  with self.changed:
   if not run.budget:return
   # Before dispatch there is no new remote input to cancel.
   b=deepcopy(run.budget);b.update(reason=reason,state='blocked',cancel_state='not_submitted')
   self.update(run,budget=b,status='failed',error=reason);run.stop.set()

 def record_budget_cancel(self,run,accepted=False):
  with self.changed:
   if not run.budget:return
   # Later lookup failure or a settled Turn cannot undo a known API receipt.
   # A receipt still says nothing about whether the remote work has ended.
   if run.budget['cancel_state']=='request_accepted':return
   self.set_budget(run,cancel_state='request_accepted' if accepted else 'unknown')

 def budget_tick(self):
  """No network on the timer thread, including when earlier reads are stuck."""
  with self.changed:runs=list(self.runs.values())
  for run in runs:
   try:
    if not self.goal_namespace(run):continue
    try:self.enforce_budget(run)
    except sqlite3.Error:pass
    if not run.budget or run.status in TERMINAL or not self.runner or not run.session_id:continue
    with self.changed:
     if run.id in self.budget_workers or time.monotonic()<self.budget_poll_due.get(run.id,0):continue
     self.budget_poll_due[run.id]=time.monotonic()+5;self.budget_workers.add(run.id)
    try:Thread(target=self.poll_budget,args=(run,),daemon=True).start()
    except RuntimeError:
     with self.changed:self.budget_workers.discard(run.id)
   except sqlite3.Error:pass  # Fail closed at dispatch; do not invent a saved decision.

 def poll_budget(self,run):
  cancel_attempted=False
  try:
   # A known deadline breach must dispatch cancellation before optional usage
   # reads. Slow/failed observability must not postpone the stop request.
   if run.budget and (run.budget['reason'] or run.id in self.budget_emergency) and run.stop.is_set():
    cancel_attempted=True
    try:self.record_budget_cancel(run,self.runner.send_cancel(run) is True)
    except sqlite3.Error:pass  # Stop was attempted; never invent a durable receipt.
    except Exception:self.record_budget_cancel(run)
   data={}
   api=self.runner.run_api(run,self) if getattr(run,'delegation',None) or getattr(run,'goal_id',None) else self.runner.api
   try:
    data=api.retrieve(run.session_id,timeout=5).to_dict()
    try:self.confirm_budget(run,data)
    except BudgetError as exc:self.request_budget_stop(run,exc.code)
   except sqlite3.Error:raise
   except Exception:pass  # Turn usage remains useful when Session reads lag.
   usage=None
   if run.turn_id:usage=api.turns.retrieve(run.turn_id,session_id=run.session_id,timeout=5).to_dict().get('usage')
   self.observe_budget(run,data,usage)
  except sqlite3.Error:raise
  except Exception:
   pass  # A read failure cannot pause the independent deadline checks.
  finally:
   try:
    if run.budget and (run.budget['reason'] or run.id in self.budget_emergency) and run.stop.is_set():
     if not cancel_attempted:
      accepted=self.runner.send_cancel(run)
      self.record_budget_cancel(run,accepted is True)
     self.runner.reconcile(self,run)
   except sqlite3.Error:pass
   except Exception:
    try:self.record_budget_cancel(run)
    except sqlite3.Error:pass
   finally:
    with self.changed:self.budget_workers.discard(run.id)

 def start_budget_watch(self):
  if self.budget_monitor_started:return
  self.budget_monitor_started=True
  def loop():
   while not self.budget_stop.wait(.5):
    try:
     self.goal_tick()
     if self.goal_auto_fixture:self.tick_fixture_followups()
    except sqlite3.Error:pass
    self.budget_tick()
  Thread(target=loop,daemon=True).start()

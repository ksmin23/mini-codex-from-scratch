"""PG-T01..11: durable G1 dispatch, fault gates and explicit continuation."""
from copy import deepcopy
from dataclasses import replace
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.config import Settings
from mini_codex_backend.mcp import registration
from mini_codex_backend.goals import DEFAULTS,GoalResource,proposal

SETTINGS=replace(Settings(),mcp_servers=registration({'openai_docs':{'url':'https://developers.openai.com/mcp','enabled_tools':['search_openai_docs']}}))
class GoalsTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.s=Service(SETTINGS,store=Store(self.tmp.name));self.cid=self.s.create()['id']
  self.addCleanup(lambda:self.s.store.close())
 def create(self,**kw):return self.s.goal_create(self.cid,{'request_id':str(uuid4()),'objective':'Compare MCP connections','completion_criteria':'Sources and checklist','constraints':'Read only; official docs',**kw})
 def act(self,g,a,**kw):
  with patch('mini_codex_backend.goals.Thread'):
   return self.s.goal_action(g['id'],{'request_id':str(uuid4()),'expected_revision':g['revision'],'action':a,'decision_version':g['decisions'][-1]['version'] if g['decisions'] else None,**kw})
 def finish(self,g,**kw):
  r=self.s.runs[g['steps'][-1]['run_id']]
  self.s.update(r,session_id='session-1',turn_id=r.id,status='completed',submission_state='submitted',settings_status='fixture',mcp={**r.mcp,'status':'fixture'},text=json.dumps({'summary':'Official docs https://developers.openai.com/api/docs/guides/agents-api/tools/mcp','proposed_status':'continue','next_action':'Create checklist','expected_outcome':'Checklist'}),**kw)
  self.s.record_usage(r,{'total_tokens':100},'turn.usage');return self.s.goal(g['id'])
 def test_PG01_draft_no_input_G2_disabled(self):
  g=self.create();self.assertEqual(g['state'],'draft');self.assertFalse(self.s.runs)
  deadline=g['deadline_at'];g=self.act(g,'update_draft',objective='Updated objective',completion_criteria='Updated criteria',constraints='Still read only')
  self.assertEqual(g['definition_revision'],2);self.assertEqual(g['deadline_at'],deadline);self.assertFalse(self.s.runs)
  with self.assertRaises(RequestError):self.create()
  self.cid=self.s.create()['id']
  with self.assertRaises(RequestError):self.create(mode='bounded_auto')
 def test_PG01_invalid_types_limits(self):
  for obj in [None,'',[],1]:
   with self.assertRaises(RequestError):self.create(objective=obj)
  for n in [0,-1,True,1.2,10000000]:
   with self.assertRaises(RequestError):self.create(limits={**DEFAULTS,'tokens':n})
 def test_PG02_fixture_cannot_mutate_live_origin(self):
  from mini_codex_backend.foundation_fixture import command
  from mini_codex_backend.foundation import FoundationError
  g=self.create()
  self.assertEqual(self.s.foundation.snapshot(self.cid)['goals'],[])
  with self.assertRaises(FoundationError):command(self.s,self.cid,{'action':'ready','goal_id':g['id'],'revision':0,'request_id':'x'})
 def test_PG03_same_session_reservation(self):
  g=self.finish(self.act(self.create(),'start'));g=self.act(g,'continue')
  self.assertEqual(g['reserved'],{'steps':2,'inputs':2,'sessions':1})
  r=self.s.runs[g['steps'][-1]['run_id']];self.assertEqual(self.s.goal_input(r)[0],'session-1')
 def test_G1_service_search_policy_at_step_boundaries(self):
  from mini_codex_backend.local_tools import local_agent_options
  from mini_codex_backend.mcp import confirm, McpSettingsError, URL, SEARCH
  goal=self.act(self.create(constraints='Step 1: at most two searches. Step 2: no searches.'),'start')
  first=self.s.runs[goal['steps'][0]['run_id']]
  config=local_agent_options(first,creating=True)
  self.assertEqual(config['tools'],[{'type':'mcp','server_label':'openai_docs','allowed_tools':[SEARCH],
                                    'transport':{'type':'http','server_url':URL},'connection_origin':'service','required':True}])
  goal=self.act(self.finish(goal),'continue')
  second=self.s.runs[goal['steps'][1]['run_id']]
  self.assertEqual(self.s.goal_input(second)[0],'session-1')
  self.assertEqual(local_agent_options(second)['tools'],config['tools'])
  with self.assertRaises(McpSettingsError):
   confirm(self.s,second,{'agent':{'tools':[]}})
  confirm(self.s,second,{'agent':{'tools':config['tools']}})
  self.assertEqual(second.mcp['status'],'confirmed')

 def test_G1_observed_searches_do_not_prevent_third_or_second_step_first_call(self):
  goal=self.act(self.create(),'start')
  first=self.s.runs[goal['steps'][0]['run_id']]
  self.s.update(first,session_id='session-1',turn_id=first.id)
  def observe(run,index,source):
   self.s.record_item(run,{'id':str(index),'turn_id':run.id,'type':'mcp_call','status':'completed',
                           'server_label':'openai_docs','name':'search_openai_docs'},source)
  with patch.object(self.s,'cancel') as stop:
   for index in range(4):
    observe(first,index,'stream')
    observe(first,index,'history')
   self.assertEqual(len(first.events),4)
   stop.assert_not_called()
   observe(first,4,'stream')
   stop.assert_called_once_with(first.id,reason='mcp_call_limit')
  # Independent fixture Goal for step two; do not continue the stopped example.
  self.cid=self.s.create()['id']
  goal=self.act(self.finish(self.act(self.create(),'start')),'continue')
  second=self.s.runs[goal['steps'][1]['run_id']]
  self.s.update(second,session_id='session-1',turn_id=second.id)
  with patch.object(self.s,'cancel') as stop:
   observe(second,0,'stream')
   self.assertEqual(len(second.events),1)
   stop.assert_not_called()
 def test_PG04_invalid_proposal_user_revision(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][-1]['run_id']]
  self.s.update(r,text='bad',status='completed',session_id='s',turn_id='t',submission_state='submitted',settings_status='fixture',mcp={**r.mcp,'status':'fixture'})
  self.s.record_usage(r,{'total_tokens':1},'turn.usage');g=self.s.goal(g['id']);self.assertFalse(g['decisions'][-1]['valid'])
  g=self.act(g,'revise_proposal',proposal={'summary':'User checked','next_action':'Read docs','expected_outcome':'Report','proposed_status':'continue'})
  self.assertEqual(len(g['decisions']),2);self.assertEqual(g['decisions'][-1]['origin'],'user_review')
 def test_PG04_parser_rejects_shape_and_size(self):
  for raw in ['[]','{}','```json\n{}\n```','x'*17000,json.dumps({'summary':'x','next_action':'x','expected_outcome':'x','proposed_status':'execute'})]:
   with self.assertRaises((ValueError,TypeError)):proposal(raw)
 def test_PG05_replay_stale_and_body_conflict(self):
  g=self.create();body={'request_id':'same','action':'start','expected_revision':0}
  with patch('mini_codex_backend.goals.Thread'):
   a=self.s.goal_action(g['id'],body);b=self.s.goal_action(g['id'],body)
   self.assertEqual(a,b);self.assertEqual(len(self.s.runs),1)
   with self.assertRaises(Exception):self.s.goal_action(g['id'],{**body,'action':'continue'})
   with self.assertRaises(RequestError):self.act(g,'start')
 def test_PG05_sql_rollback_before_dispatch(self):
  g=self.create()
  with patch.object(self.s.store,'_save',side_effect=sqlite3.OperationalError()):
   with self.assertRaises(sqlite3.Error):self.act(g,'start')
  self.assertEqual(self.s.goal(g['id'])['steps'],[]);self.assertFalse(self.s.runs)
 def test_PG05_general_run_and_steering_blocked(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][-1]['run_id']]
  with self.assertRaises(RequestError):self.s.start(self.cid,'q',str(uuid4()))
  with self.assertRaises(RequestError):self.s.steer(self.cid,r.id,'q','id','s','t')
 def test_PG06_unknown_and_active_no_followup(self):
  g=self.act(self.create(),'start');g=self.act(g,'continue') if False else g
  with self.assertRaises(RequestError):self.act(g,'continue')
  r=self.s.runs[g['steps'][-1]['run_id']];self.s.update(r,status='unknown',submission_state='submitting');g=self.s.goal(g['id'])
  g=self.act(g,'continue');self.assertEqual(g['reason'],'goalResultUnknown');self.assertEqual(len(self.s.runs),1)
 def test_PG07_missing_and_highwater_usage(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][-1]['run_id']]
  self.s.update(r,status='completed',submission_state='submitted',session_id='s',turn_id='t')
  g=self.s.goal(g['id']);self.assertEqual(self.act(g,'continue')['reason'],'goalUsageUnknown')
  for value in [100,10,150,100]:self.s.record_usage(r,{'total_tokens':value},'turn.usage')
  self.assertEqual(self.s.goal(g['id'])['tokens'],150);self.assertEqual(len(self.s.runs),1)
 def test_PG08_deadline_limits_and_confirm_no_calls(self):
  g=self.finish(self.act(self.create(),'start'))
  with self.s.foundation.transaction():
   g['deadline_at']=0;self.s.foundation.put('goal',g)
  self.assertEqual(self.act(g,'continue')['reason'],'goalDeadline')
  g=self.s.goal(g['id']);g=self.act(g,'revise_proposal',proposal={'summary':'Done','next_action':'','expected_outcome':'','proposed_status':'review_complete'})
  g=self.act(g,'confirm_complete');self.assertEqual(g['state'],'completed');self.assertEqual(len(self.s.runs),1)
 def test_PG08_resource_normal_cleanup_and_restart_no_reset(self):
  from types import SimpleNamespace
  g=self.create();calls=[]
  raw=SimpleNamespace(retrieve=lambda *a,**kw:calls.append('get'))
  api=GoalResource(raw,self.s,g['id'])
  with self.s.foundation.transaction():g['reads']=32;self.s.foundation.put('goal',g)
  with self.assertRaises(RequestError):api.retrieve('s')
  with self.s.foundation.transaction():g['stop_at']=__import__('time').time();self.s.foundation.put('goal',g)
  api.retrieve('s');self.assertEqual(len(calls),1)
  with self.s.foundation.transaction():g=self.s.goal(g['id']);g['reads']=40;self.s.foundation.put('goal',g)
  with self.assertRaises(RequestError):api.retrieve('s')
 def test_PG09_pause_active_cancel_no_false_terminal(self):
  g=self.act(self.create(),'start');g=self.act(g,'pause');self.assertEqual(g['state'],'paused_user')
  r=self.s.runs[g['steps'][-1]['run_id']];self.s.update(r,status='unknown',submission_state='submitting')
  g=self.act(self.s.goal(g['id']),'cancel');self.assertEqual(self.s.goal(g['id'])['state'],'stopping')
 def test_PG10_restart_does_not_dispatch(self):
  g=self.finish(self.act(self.create(),'start'));before=deepcopy(g['reserved']);self.s.store.close()
  self.s=Service(SETTINGS,store=Store(self.tmp.name))
  with patch('mini_codex_backend.service.Thread'),patch('mini_codex_backend.goals.Thread') as worker:self.s.restore();worker.assert_not_called()
  restored=self.s.goal(g['id']);self.assertEqual(restored['reserved'],before);self.assertEqual(restored['recovery_state'],'restart_review')
 def test_PG11_no_auto_after_finish(self):
  g=self.finish(self.act(self.create(),'start'));self.assertEqual(g['mode'],'manual');self.assertEqual(len(self.s.runs),1)
 def test_PG02_version_fail_closed(self):
  g=self.create()
  with self.s.foundation.transaction():g['record_version']=99;self.s.foundation.put('goal',g)
  with self.assertRaises(RequestError):self.s.goal(g['id'])

# Separate SQLite connections/processes must arbitrate dispatch, not a Python lock.
def dispatch_process(home,gid,rev,key,ready,go):
 s=Service(SETTINGS,store=Store(home));ready.put(True);go.wait(5)
 try:
  with patch('mini_codex_backend.goals.Thread'):s.goal_action(gid,{'request_id':key,'action':'continue','expected_revision':rev,'decision_version':1})
 except RequestError:pass
 finally:s.store.close()

class GoalConcurrencyTests(unittest.TestCase):
 setUp=GoalsTests.setUp
 create=GoalsTests.create
 act=GoalsTests.act
 finish=GoalsTests.finish
 def test_PG05_two_processes_one_step(self):
  import multiprocessing as mp
  g=self.finish(self.act(self.create(),'start'));ctx=mp.get_context('spawn');ready=ctx.Queue();go=ctx.Event()
  children=[ctx.Process(target=dispatch_process,args=(self.tmp.name,g['id'],g['revision'],str(uuid4()),ready,go))for _ in range(2)]
  for p in children:p.start()
  for _ in children:ready.get(timeout=10)
  go.set()
  for p in children:p.join(10);self.assertEqual(p.exitcode,0)
  g=self.s.goal(g['id']);self.assertEqual(len(g['steps']),2);self.assertEqual(g['reserved']['inputs'],2)
 def test_PG07_concurrent_usage(self):
  from concurrent.futures import ThreadPoolExecutor
  g=self.finish(self.act(self.create(),'start'));r=self.s.runs[g['steps'][0]['run_id']]
  with ThreadPoolExecutor(4)as ex:list(ex.map(lambda n:self.s.record_usage(r,{'total_tokens':n},'turn.usage'),[200,10,400,300]))
  self.assertEqual(self.s.goal(g['id'])['tokens'],400)
 def test_PG09_paused_result_still_has_proposal(self):
  g=self.act(self.create(),'start');g=self.act(g,'pause');g=self.finish(g)
  self.assertEqual(g['state'],'paused_user');self.assertTrue(g['decisions'][-1]['valid']);self.assertEqual(self.act(g,'continue')['reserved']['steps'],2)

 def test_PG10_retry_prepared_never_unknown(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][0]['run_id']]
  self.s.update(r,status='failed',error='settingsFailed')
  g=self.s.goal(g['id']);self.assertEqual(g['reason'],'goalNotSubmitted')
  before=deepcopy(g['reserved']);g=self.act(g,'retry_prepared');self.assertEqual(g['reserved'],before);self.assertEqual(len(g['steps']),1)
  r=self.s.runs[r.id];self.s.update(r,status='unknown',submission_state='submitting');g=self.s.goal(g['id'])
  with self.assertRaises(RequestError):self.act(g,'retry_prepared')
 def test_PG08_update_limits_keeps_unknown_and_cumulative(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][0]['run_id']]
  self.s.update(r,status='unknown',submission_state='submitting');g=self.s.goal(g['id']);g=self.act(g,'pause')
  created=g['created_at'];reserved=deepcopy(g['reserved']);g=self.act(g,'update_limits',limits={**DEFAULTS,'seconds':500})
  self.assertEqual(g['deadline_at'],created+500);self.assertEqual(g['reserved'],reserved)
  self.assertEqual(self.act(g,'continue')['reason'],'goalResultUnknown')
 def test_PG07_late_cancelled_usage_still_blocks(self):
  g=self.finish(self.act(self.create(),'start'));g=self.act(g,'continue');r=self.s.runs[g['steps'][-1]['run_id']]
  self.s.update(r,session_id='session-1',turn_id='cancelled-turn',submission_state='submitted',status='cancelled')
  self.s.record_usage(r,{'total_tokens':186904},'turn.usage.validation-probe');g=self.s.goal(g['id'])
  self.assertEqual(g['tokens'],187004);self.assertEqual(len(g['steps']),2)
  with self.assertRaises(RequestError):self.act(g,'continue')

 def test_PG02_fixture_restart_never_changes_live_goal_run(self):
  self.s.store.close();self.s=Service(SETTINGS,runner=object(),store=Store(self.tmp.name))
  g=self.act(self.create(),'start');before=self.s.snapshot(self.cid)
  fixture=Service(SETTINGS,store=Store(self.tmp.name))
  try:
   fixture.restore();self.assertEqual(fixture.snapshot(self.cid),before)
   with self.assertRaises(RequestError):fixture.start(self.cid,'fake',str(uuid4()))
   with self.assertRaises(RequestError):fixture.goal_create(self.cid,{'request_id':'fake','objective':'q','completion_criteria':'q','constraints':'q'})
  finally:fixture.store.close()
 def test_PG09_durable_cancel_replay_and_restore_repair_stop(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][-1]['run_id']]
  self.s.update(r,status='running',submission_state='submitted',session_id='s',turn_id='t')
  g=self.s.goal(g['id']);body={'request_id':'cancel-crash','action':'cancel','expected_revision':g['revision']}
  with patch.object(self.s,'cancel',side_effect=RuntimeError('crash after commit')):
   with self.assertRaises(RuntimeError):self.s.goal_action(g['id'],body)
  self.assertEqual(self.s.goal(g['id'])['state'],'stopping')
  with patch.object(self.s,'cancel',wraps=self.s.cancel)as stop:self.s.goal_action(g['id'],body);self.assertTrue(stop.called)
  with patch.object(self.s,'cancel',wraps=self.s.cancel)as stop:self.s.restore_goals();self.assertEqual(stop.call_count,1)
 def test_PG04_invalid_user_proposals_return_request_error(self):
  g=self.finish(self.act(self.create(),'start'))
  for value in [{},[],{'summary':'x','proposed_status':[],'next_action':'x','expected_outcome':'x'}]:
   with self.assertRaises(RequestError)as e:self.act(g,'revise_proposal',proposal=value)
   self.assertEqual(e.exception.status,400)
 def test_PG02_unknown_version_restore_preserves_bytes(self):
  g=self.create()
  with self.s.foundation.transaction():g['record_version']=99;self.s.foundation.put('goal',g)
  before=self.s.store.db.execute('SELECT data FROM foundation_records WHERE id=?',(g['id'],)).fetchone()[0]
  with self.assertRaises(sqlite3.DatabaseError):self.s.restore_goals()
  self.assertEqual(self.s.store.db.execute('SELECT data FROM foundation_records WHERE id=?',(g['id'],)).fetchone()[0],before)
 def test_PG09_deadline_does_not_erase_cancel_intent(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][0]['run_id']]
  self.s.update(r,status='running',session_id='s',turn_id='t',submission_state='submitted')
  g=self.act(self.s.goal(g['id']),'cancel')
  with self.s.foundation.transaction():g=self.s.goal(g['id']);g['deadline_at']=0;self.s.foundation.put('goal',g)
  self.s.goal_tick();self.assertEqual(self.s.goal(g['id'])['state'],'stopping')
  self.s.update(r,status='cancelled');self.assertEqual(self.s.goal(g['id'])['state'],'cancelled')

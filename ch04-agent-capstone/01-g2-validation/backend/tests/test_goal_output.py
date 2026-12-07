"""Public phase boundary, late history, durable provenance and fail-closed continuation."""
import json
from types import SimpleNamespace
import unittest
import test_goals as fixtures
from mini_codex_backend.goal_output import observe,select
from mini_codex_backend.service import RequestError

VALUE={'summary':'Source-backed finding','proposed_status':'continue','next_action':'Compare findings','expected_outcome':'Checklist'}
RAW=json.dumps(VALUE)
def item(ident='final',phase='final_answer',text=RAW,turn='t'):
 return {'id':ident,'type':'message','role':'assistant','status':'completed','turn_id':turn,'phase':phase,'content':[{'type':'output_text','text':text}]}
def state():return {'version':1,'messages':{},'conflict':False}
class OutputTests(unittest.TestCase):
 def test_commentary_and_final_not_concatenated(self):
  s=observe(state(),item('comment','commentary','intermediate JSON {}'),'t','stream')
  s=observe(s,item(),'t','stream');r=SimpleNamespace(goal_output=s,turn_id='t',text='unmodified raw commentary + final')
  raw,source=select(r);self.assertEqual(raw,RAW);self.assertEqual(source['item_id'],'final');self.assertEqual(r.text,'unmodified raw commentary + final')
 def test_duplicate_history_idempotent(self):
  s=observe(state(),item(),'t','stream');s=observe(s,item(),'t','history')
  self.assertEqual(len(s['messages']),1);self.assertFalse(s['conflict'])
 def test_conflicting_same_id_never_overwrites(self):
  s=observe(state(),item(),'t','stream');s=observe(s,item(text='changed'),'t','history')
  self.assertTrue(s['conflict']);self.assertEqual(s['messages']['final']['text'],RAW)
 def test_missing_wrong_turn_multiple_and_oversize_rejected(self):
  cases=[state(),observe(state(),item(turn='other'),'t','stream'),observe(state(),item(phase=None),'t','history'),observe(observe(state(),item(),'t','stream'),item('second'),'t','history'),observe(state(),item(text='a'*17000),'t','stream')]
  for s in cases:
   with self.assertRaises(ValueError):select(SimpleNamespace(goal_output=s,turn_id='t'))
 def test_in_progress_cannot_replace_completed(self):
  s=observe(state(),item(),'t','stream');pending={**item(text='partial'),'status':'in_progress'}
  self.assertEqual(observe(s,pending,'t','history'),s)
 def test_historical_raw_boundary(self):
  self.assertEqual(select(SimpleNamespace(goal_output=None,text=RAW))[0],RAW)
class OutputIntegrationTests(unittest.TestCase):
 setUp=fixtures.GoalsTests.setUp
 create=fixtures.GoalsTests.create
 act=fixtures.GoalsTests.act
 def ready(self):
  g=self.act(self.create(),'start');r=self.s.runs[g['steps'][-1]['run_id']]
  self.s.update(r,goal_output=state(),session_id='s',turn_id='t',submission_state='submitted',settings_status='fixture',mcp={**r.mcp,'status':'fixture'},text='commentary\n'+RAW,status='completed')
  self.s.record_usage(r,{'total_tokens':1},'turn.usage')
  return g,r
 def test_late_message_creates_one_decision_with_provenance(self):
  g,r=self.ready();self.assertEqual(self.s.goal(g['id'])['decisions'],[])
  self.s.observe_goal_message(r,item('comment','commentary','{}'),'history')
  self.assertEqual(self.s.goal(g['id'])['decisions'],[])
  self.s.observe_goal_message(r,item(),'history');self.s.observe_goal_message(r,item(),'stream')
  g=self.s.goal(g['id']);self.assertEqual(len(g['decisions']),1);d=g['decisions'][0]
  self.assertTrue(d['valid']);self.assertEqual(d['output_source']['item_id'],'final')
  self.assertEqual(json.loads(self.s.store.db.execute('SELECT data FROM runs WHERE id=?',(r.id,)).fetchone()[0])['goal_output'],r.goal_output)
  self.assertEqual(len(self.act(g,'continue')['steps']),2)
 def test_malformed_final_held(self):
  g,r=self.ready();self.s.observe_goal_message(r,item(text='bad'),'history')
  g=self.s.goal(g['id']);self.assertFalse(g['decisions'][0]['valid'])
  with self.assertRaises(RequestError):self.act(g,'continue')
 def test_late_conflict_blocks_previous_valid_decision(self):
  g,r=self.ready();self.s.observe_goal_message(r,item(),'stream');self.s.observe_goal_message(r,item('another'),'history')
  updated=self.s.goal(g['id']);self.assertEqual(len(updated['decisions']),2);self.assertFalse(updated['decisions'][-1]['valid'])
  self.assertEqual(updated['reason'],'goalProposal')
  with self.assertRaises(RequestError):self.act(updated,'continue')
  self.assertEqual(len(self.s.runs),1)

class GoalReadWindowTests(unittest.TestCase):
 setUp=fixtures.GoalsTests.setUp
 create=fixtures.GoalsTests.create
 def test_normal_read_10s_cleanup_5s_and_deadline_clamp(self):
  import time
  from mini_codex_backend.goals import GoalResource
  g=self.create();calls=[]
  api=GoalResource(SimpleNamespace(retrieve=lambda *a,**kw:calls.append(kw)),self.s,g['id'])
  api.retrieve('s');self.assertEqual(calls[-1]['timeout'],10)
  with self.s.foundation.transaction():
   g=self.s.goal(g['id']);g['deadline_at']=time.time()+2;self.s.foundation.put('goal',g)
  api.retrieve('s');self.assertGreater(calls[-1]['timeout'],0);self.assertLessEqual(calls[-1]['timeout'],2)
  with self.s.foundation.transaction():
   g=self.s.goal(g['id']);g['stop_at']=time.time();self.s.foundation.put('goal',g)
  api.retrieve('s');self.assertEqual(calls[-1]['timeout'],5)

class OldStepEvidenceTests(unittest.TestCase):
 setUp=fixtures.GoalsTests.setUp
 create=fixtures.GoalsTests.create
 act=fixtures.GoalsTests.act
 ready=OutputIntegrationTests.ready
 def two_steps(self):
  g,first=self.ready();self.s.observe_goal_message(first,item(),'stream')
  g=self.act(self.s.goal(g['id']),'continue');second=self.s.runs[g['steps'][-1]['run_id']]
  self.s.update(second,goal_output=state())
  fixtures.GoalsTests.finish(self,g)
  self.s.observe_goal_message(second,item(turn=second.id),'stream')
  return self.s.goal(g['id']),first,second
 def test_late_old_conflict_preserves_current_source_and_blocks_followup(self):
  from mini_codex_backend.goals import step_decision
  g,first,second=self.two_steps();current=step_decision(g)
  self.s.observe_goal_message(first,item('late-other'),'history')
  g=self.s.goal(g['id']);self.assertEqual(step_decision(g),current)
  self.assertEqual(g['decisions'][-1]['source_run_id'],first.id)
  self.assertEqual(g['reason'],'goalHistoryConflict')
  for version in (current['version'],g['decisions'][-1]['version']):
   with self.assertRaises(RequestError):self.act(g,'revise_proposal',decision_version=version,proposal=VALUE)
  with self.assertRaises(RequestError):self.act(g,'confirm_complete',decision_version=current['version'])
  self.assertEqual(len(self.s.runs),2)
 def test_current_step_revision_rejects_old_step_version(self):
  from mini_codex_backend.goals import step_decision
  g,first,second=self.two_steps()
  with self.assertRaises(RequestError):self.act(g,'revise_proposal',decision_version=1,proposal=VALUE)
  g=self.act(g,'revise_proposal',decision_version=step_decision(g)['version'],proposal=VALUE)
  self.assertEqual(g['decisions'][-1]['source_run_id'],second.id)
 def test_dispatch_reads_durable_metadata_not_stale_run_cache(self):
  g,r=self.ready();self.s.observe_goal_message(r,item(),'stream');g=self.s.goal(g['id'])
  row=self.s.foundation._run(r.id,g['conversation_id']);row['goal_output']['conflict']=True
  self.s.store.db.execute('UPDATE runs SET data=? WHERE id=?',(json.dumps(row),r.id));self.s.store.db.commit()
  self.assertFalse(r.goal_output['conflict'])
  with self.assertRaises(RequestError):self.act(g,'continue')
  self.assertEqual(len(self.s.runs),1)

 def test_prior_step_durable_conflict_blocks_completion_before_observer(self):
  from mini_codex_backend.goals import step_decision
  g,first,second=self.two_steps()
  g=self.act(g,'revise_proposal',decision_version=step_decision(g)['version'],proposal={**VALUE,'proposed_status':'review_complete','next_action':''})
  row=self.s.foundation._run(first.id,g['conversation_id']);row['goal_output']['conflict']=True
  self.s.store.db.execute('UPDATE runs SET data=? WHERE id=?',(json.dumps(row),first.id));self.s.store.db.commit()
  with self.assertRaises(RequestError) as caught:self.act(g,'confirm_complete')
  self.assertEqual(caught.exception.code,'goalHistoryConflict')
  self.assertNotEqual(self.s.goal(g['id'])['state'],'completed')

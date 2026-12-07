import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from uuid import uuid4
from mini_codex_backend.storage import Store
from mini_codex_backend.service import Service, Run, RequestError
from mini_codex_backend.config import Settings, load_settings, ConfigError
from mini_codex_backend.agents import Agents
from test_lab01 import wait_run


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.home = self.tmp.name
        self.service = Service(Settings(), store=Store(self.home))
        self.addCleanup(self.service.store.close)

    def reopen(self):
        other = Service(Settings(), store=Store(self.home)); self.addCleanup(other.store.close)
        return other

    def test_projects_selection_history_options_and_idempotency_after_restart(self):
        s = self.service; project = s.project('교육'); c = s.create(project['id']); cid = c['id']
        s.select(project['id'], cid)
        values = {'model': 'gpt-6.1-sol', 'model_reasoning_effort': 'low', 'service_tier': 'fast'}
        key = str(uuid4()); r = s.start(cid, '/markdown-stop', key, values)
        s.cancel(r['id']); run = wait_run(s, r['id'])
        other = self.reopen(); self.assertEqual(other.workspace()['selection'], {'project_id': project['id'], 'conversation_id': cid})
        saved = other.snapshot(cid); self.assertEqual(saved['project_id'], project['id'])
        self.assertTrue(other.get_run(run.id).stop.is_set())
        self.assertEqual(saved['runs'][0], run.public()); self.assertEqual(len(saved['messages']),1)
        self.assertEqual(other.start(cid, '/markdown-stop', key, values)['id'], run.id)
        with self.assertRaises(RequestError): other.start(cid, 'different', key, values)
        with self.assertRaises(RequestError): other.select(None, cid)
        self.assertEqual(other.create()['project_id'], None)

    def test_same_request_after_default_changes_returns_original_snapshot(self):
        s=self.service; cid=s.create()['id']; key=str(uuid4())
        r=s.start(cid,'/markdown-stop',key); s.cancel(r['id']); wait_run(s,r['id'])
        other=self.reopen(); other.settings=Settings('gpt-6.1-sol',10,'high','fast')
        duplicate=other.start(cid,'/markdown-stop',key)
        self.assertEqual(duplicate['id'],r['id']); self.assertEqual(duplicate['settings'],r['settings'])

    def test_transaction_failure_before_dispatch_has_no_partial_rows(self):
        s = self.service; cid = s.create()['id']
        with patch.object(s.store, '_message', side_effect=sqlite3.OperationalError('canary')):
            with patch('mini_codex_backend.service.Thread') as thread:
                with self.assertRaises(sqlite3.Error): s.start(cid, 'prompt', str(uuid4()))
                thread.assert_not_called()
        self.assertEqual(s.snapshot(cid)['runs'], [])
        self.assertEqual(self.reopen().snapshot(cid)['runs'], [])
        self.assertEqual(s.store.messages(cid), [])

    def test_steer00_multiple_messages_one_run_keys_order_and_independent_state(self):
        s = self.service; cid = s.create()['id']; r = s.start(cid, '/markdown-stop', str(uuid4()))
        s.cancel(r['id']); wait_run(s, r['id'])
        initial = s.snapshot(cid)['messages'][0]
        steering = {**copy.deepcopy(initial), 'id': str(uuid4()), 'sequence': 2, 'submission_key': str(uuid4()),
                    'intent': 'steering', 'text': 'shorter', 'intended_run_id': r['id'],
                    'intended_session_id': 's1', 'intended_turn_id': 't1', 'delivery_state': 'accepted',
                    'actual_session_id': 's1', 'actual_turn_id': None,
                    'incorporation_state': 'unconfirmed', 'incorporation_evidence': None}
        s.store.add_message(steering)
        with self.assertRaises(sqlite3.IntegrityError): s.store.add_message({**steering, 'id': str(uuid4()), 'sequence':3})
        other = self.reopen(); rows = other.snapshot(cid)['messages']
        self.assertEqual([m['sequence'] for m in rows], [1,2]); self.assertEqual(rows[1],steering)
        self.assertEqual(len(other.snapshot(cid)['runs']),1)
        with self.assertRaises(sqlite3.IntegrityError): s.store.add_message({**steering, 'id':str(uuid4()), 'sequence':3,'submission_key':str(uuid4()),'run_id':'missing'})
        self.assertEqual(len(s.store.messages(cid)),2)
        wrong_cid = s.create()['id']
        with self.assertRaises(sqlite3.IntegrityError):
            s.store.add_message({**steering, 'id':str(uuid4()), 'conversation_id':wrong_cid, 'sequence':1, 'submission_key':str(uuid4())})

    def test_interrupted_fixture_preserves_partial_and_does_not_resume(self):
        s = self.service; cid = s.create()['id']
        # Store an interrupted worker state without running a live background worker.
        run = Run(str(uuid4()),cid,str(uuid4()),'prompt',Settings().public(),status='running',text='partial')
        c = {**s.conversations[cid], 'runs':[run.id]}; s.store.save(c,run.public())
        other = self.reopen(); other.restore()
        self.assertEqual(other.get_run(run.id).status,'failed')
        self.assertEqual(other.get_run(run.id).text,'partial')
        self.assertEqual(other.get_run(run.id).error,'fixtureInterrupted')

    def test_corrupt_storage_is_reported_without_reset(self):
        s=self.service; cid=s.create()['id']
        with s.store.db:
            s.store.db.execute('UPDATE conversations SET data=? WHERE id=?', ('not json',cid))
        with self.assertRaises(sqlite3.DatabaseError): self.reopen()
        self.assertEqual(s.store.db.execute('SELECT data FROM conversations WHERE id=?',(cid,)).fetchone()[0],'not json')

    def test_restart_prepared_vs_uncertain_submission_never_dispatches(self):
        for state in ['prepared','submitting']:
            with self.subTest(state=state):
                s=self.service; cid=s.create()['id']
                run=Run(str(uuid4()),cid,str(uuid4()),'prompt',Settings().public(),status='running',submission_state=state)
                s.store.save({**s.conversations[cid], 'runs':[run.id]},run.public())
                agent=RecoveryTests().agent()
                other=Service(Settings(),agent,Store(self.home)); self.addCleanup(other.store.close)
                other.restore()
                import time
                deadline=time.monotonic()+2
                while other.reconciling and time.monotonic()<deadline: time.sleep(.01)
                self.assertEqual(other.get_run(run.id).status,'failed' if state=='prepared' else 'unknown')
                agent.api.create.assert_not_called(); agent.api.stream.assert_not_called()

    def test_restart_keeps_cancel_intent_and_waits_for_remote_terminal(self):
        s=self.service; cid=s.create()['id']
        run=Run(str(uuid4()),cid,str(uuid4()),'prompt',Settings().public(),status='cancelling',
                submission_state='submitted',session_id='s1',turn_id='t1',cancel_requested=True)
        s.store.save({**s.conversations[cid], 'runs':[run.id]},run.public())
        agent=RecoveryTests().agent(); agent.api.turns.list.return_value[0].status='in_progress'
        other=Service(Settings(),agent,Store(self.home)); self.addCleanup(other.store.close)
        restored=other.get_run(run.id); self.assertTrue(restored.stop.is_set())
        agent.reconcile(other,restored)
        self.assertEqual(restored.status,'running')
        agent.api.events.create.assert_called_once()
        agent.api.turns.list.return_value[0].status='cancelled'
        agent.reconcile(other,restored); self.assertEqual(restored.status,'cancelled')

    def test_sqlite_path_precedence_and_invalid_value(self):
        p = Path(self.home)/'config.toml'; p.write_text(f'sqlite_home="{self.home}/file"')
        self.assertEqual(load_settings(p,env={}).sqlite_home, self.home+'/file')
        self.assertEqual(load_settings(p,env={'MINI_CODEX_SQLITE_HOME': self.home+'/env'}).sqlite_home,self.home+'/env')
        self.assertEqual(load_settings(p,env={},sqlite_home=self.home+'/cli').sqlite_home,self.home+'/cli')
        p.write_text('sqlite_home=42')
        with self.assertRaises(ConfigError): load_settings(p,env={},sqlite_home=self.home)


class RecoveryTests(unittest.TestCase):
    def agent(self):
        a=object.__new__(Agents); a.api=MagicMock()
        a.api.retrieve.return_value.to_dict.return_value={'status':'idle'}
        t=MagicMock(); t.id='t1'; t.subagent_id=None; t.status='completed'
        a.api.turns.list.return_value=[t]
        item=MagicMock(); item.to_dict.return_value={'turn_id':'t1','role':'assistant','content':[{'type':'output_text','text':'restored'}]}
        a.api.items.list.return_value=[item]
        return a

    def run_state(self,agent,**kw):
        s=Service(Settings(),agent); cid=s.create()['id']
        r=Run('r1',cid,str(uuid4()),'prompt',Settings().public(),status='unknown',submission_state='submitting',**kw)
        s.runs[r.id]=r; s.conversations[cid]['runs'].append(r.id); return s,r

    def test_reconcile_terminal_and_repeat_never_resubmits(self):
        a=self.agent(); s,r=self.run_state(a,session_id='s1',turn_id='t1')
        a.reconcile(s,r); a.reconcile(s,r)
        self.assertEqual((r.status,r.text,r.last_confirmed_status),('completed','restored','completed'))
        self.assertIsNotNone(r.last_checked_at)
        a.api.create.assert_not_called(); a.api.stream.assert_not_called(); a.api.events.create.assert_not_called()

    def test_unknown_no_ref_outage_and_action_wait_keep_evidence(self):
        a=self.agent(); s,r=self.run_state(a,text='saved',last_checked_at='old',last_confirmed_status='running')
        a.reconcile(s,r); self.assertEqual(r.error,'submissionUnknown'); self.assertEqual(r.text,'saved')
        r.session_id='s1'; a.api.retrieve.side_effect=OSError('SECRET')
        a.reconcile(s,r); self.assertEqual((r.status,r.last_checked_at,r.last_confirmed_status),('unknown','old','running'))
        a.api.retrieve.side_effect=None; a.api.retrieve.return_value.to_dict.return_value={'status':'requires_action'}
        a.api.turns.list.return_value[0].status='in_progress'
        a.reconcile(s,r); self.assertEqual(r.status,'waiting_action'); self.assertEqual(r.error,'actionRequired')
        a.api.stream.assert_not_called()

    def test_ambiguous_turns_and_baseline_never_claim_wrong_run(self):
        a=self.agent(); s,r=self.run_state(a,session_id='s1',baseline_turn_ids=['t1'])
        a.reconcile(s,r); self.assertEqual(r.status,'unknown')
        with self.assertRaises(RequestError): s.start(r.conversation_id,'next',str(uuid4()))

class HttpLab02Tests(unittest.TestCase):
    def test_selection_and_project_validation_are_safe(self):
        s=Service(Settings())
        for value in [[], {}, 42, ' ', 'x'*81]:
            with self.assertRaises(RequestError): s.project(value)
        for pid,cid in [([],None),(None,[]),({},None),('missing',None)]:
            with self.assertRaises(RequestError): s.select(pid,cid)

    def test_reused_submission_key_across_chats_is_rejected(self):
        s=Service(Settings()); cid=s.create()['id']; key=str(uuid4())
        r=s.start(cid,'/markdown-stop',key); s.cancel(r['id']); wait_run(s,r['id'])
        with self.assertRaises(RequestError) as caught: s.start(s.create()['id'],'different',key)
        self.assertEqual(caught.exception.status,409)

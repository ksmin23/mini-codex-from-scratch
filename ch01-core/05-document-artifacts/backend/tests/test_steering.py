import tempfile
import sqlite3
import unittest
from uuid import uuid4
from unittest.mock import patch, MagicMock
from types import SimpleNamespace
from mini_codex_backend.service import Service, Run, RequestError
from mini_codex_backend.config import Settings
from mini_codex_backend.storage import Store
from mini_codex_backend.agents import Agents


class SteeringTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.s=Service(Settings(), store=Store(self.tmp.name)); self.addCleanup(self.s.store.close)
        self.cid=self.s.create()['id']
        with patch('mini_codex_backend.service.Thread'):
            self.run=self.s.get_run(self.s.start(self.cid,'/steering',str(uuid4()))['id'])
        self.s.update(self.run,status='running',session_id='s1',turn_id='t1')

    def submit(self,text='Only a table',key=None,**kw):
        with patch('mini_codex_backend.steering.Thread'):
            return self.s.steer(kw.get('cid',self.cid),self.run.id,text,key or str(uuid4()),kw.get('sid','s1'),kw.get('tid','t1'))

    def test_submit_persisted_before_dispatch_and_lookup_never_resends(self):
        key=str(uuid4()); m=self.submit(key=key)
        self.assertEqual(m['delivery_state'],'prepared')
        self.assertIsNone(m['actual_turn_id']); self.assertEqual(m['sequence'],2)
        with patch('mini_codex_backend.steering.Thread') as worker:
            self.assertEqual(self.s.steer(self.cid,self.run.id,m['text'],key,'s1','t1'),m)
            worker.assert_not_called()
        for text,sid,tid in [('changed','s1','t1'),(m['text'],'old','t1'),(m['text'],'s1','old')]:
            with self.assertRaises(RequestError): self.s.steer(self.cid,self.run.id,text,key,sid,tid)

    def test_storage_failure_does_not_dispatch_or_partially_save(self):
        with patch.object(self.s.store,'_message',side_effect=sqlite3.OperationalError()):
            with patch('mini_codex_backend.steering.Thread') as worker:
                with self.assertRaises(sqlite3.Error): self.submit()
                worker.assert_not_called()
        self.assertEqual(len(self.s.snapshot(self.cid)['messages']),1)

    def test_blocked_states_refs_target_invalid_text_and_pending(self):
        for status in ['queued','cancelling','unknown','waiting_action','completed','failed','cancelled']:
            self.s.update(self.run,status=status)
            with self.assertRaises(RequestError): self.submit()
        self.s.update(self.run,status='running')
        for kw in [{'sid':'wrong'},{'tid':None},{'cid':self.s.create()['id']}]:
            with self.assertRaises(RequestError): self.submit(**kw)
        for text in ['', ' ', 'a'*4001, None]:
            with self.assertRaises(RequestError): self.submit(text)
        self.submit()
        with self.assertRaises(RequestError): self.submit('second')

    def test_acceptance_separate_from_incorporation_and_output_contract(self):
        m=self.submit(); self.s.dispatch_steering(self.run,m)
        self.assertEqual(m['actual_turn_id'],'t1'); self.assertEqual(m['incorporation_state'],'unconfirmed')
        self.assertTrue(self.s.fixture_steered(self.run))
        saved=self.s.snapshot(self.cid)
        self.assertEqual(len(saved['runs']),1); self.assertEqual(len(saved['messages']),2)
        self.assertIn('| Decision | Next action |',saved['runs'][0]['text'])
        self.assertEqual(saved['messages'][1]['incorporation_state'],'confirmed')

    def test_order_same_body_new_key_and_unresolved_blocks(self):
        first=self.submit(); self.s.dispatch_steering(self.run,first)
        second=self.submit(); self.assertNotEqual(first['submission_key'],second['submission_key'])
        self.assertEqual(second['sequence'],3)
        self.s.message_update(second,delivery_state='accepted')
        with self.assertRaises(RequestError): self.submit('third')

    def test_restart_prepared_not_sent_sending_unknown_no_replay(self):
        m=self.submit(); self.s.message_update(m,delivery_state='sending')
        other=Service(Settings(),store=Store(self.tmp.name)); self.addCleanup(other.store.close)
        other.restore_steering()
        saved=other.snapshot(self.cid)['messages'][1]
        self.assertEqual(saved['delivery_state'],'unknown'); self.assertEqual(saved['submission_key'],m['submission_key'])
        self.assertEqual(saved['text'],m['text'])
        with self.assertRaises(RequestError): other.steer(self.cid,self.run.id,'new',str(uuid4()),'s1','t1')

    def test_stop_independent_from_inflight_and_terminal_unconfirmed(self):
        m=self.submit(); self.s.message_update(m,delivery_state='sending')
        self.s.cancel(self.run.id)
        self.assertTrue(self.run.stop.is_set()); self.assertTrue(self.run.cancel_requested)
        self.s.update(self.run,status='cancelled')
        self.assertEqual(self.run.status,'unknown')
        self.assertEqual(self.run.last_confirmed_status,'cancelled')
        self.s.message_update(m,delivery_state='accepted',actual_turn_id='t1')
        self.s.update(self.run,status='cancelled'); self.assertEqual(self.run.status,'cancelled')

    def test_pre_submit_end_is_not_sent(self):
        m=self.submit(); self.s.update(self.run,status='completed')
        self.s.dispatch_steering(self.run,m)
        self.assertEqual(m['delivery_state'],'not_sent')

    def test_raced_new_turn_is_linked_once_without_cancelling_it(self):
        m=self.submit(); self.s.update(self.run,status='completed')
        item={'id':'i1','turn_id':'t2'}
        self.s.link_steering(self.run,m,item); self.s.link_steering(self.run,m,item)
        rows=self.s.snapshot(self.cid)['runs']
        self.assertEqual(len(rows),2); self.assertEqual(rows[1]['turn_id'],'t2')
        self.assertEqual(rows[1]['source'],'manual')
        self.assertEqual(m['actual_run_id'],rows[1]['id']); self.assertFalse(rows[1]['cancel_requested'])
        self.assertEqual(m['incorporation_state'],'unconfirmed')

    def agent(self):
        a=Agents.__new__(Agents);a.api=MagicMock(); self.s.runner=a
        a.api.retrieve.return_value=SimpleNamespace(status='running')
        a.api.turns.list.return_value=[SimpleNamespace(id='t1',subagent_id=None,status='running')]
        a.api.items.list.return_value=[]
        return a

    def test_remote_timeout_not_replayed_and_ambiguous_items_not_linked(self):
        a=self.agent();m=self.submit();a.api.events.create.side_effect=TimeoutError()
        self.s.dispatch_steering(self.run,m)
        self.assertEqual(m['delivery_state'],'unknown');self.assertEqual(a.api.events.create.call_count,1)
        self.assertEqual(len(m['attempts']),1);self.assertEqual(m['attempts'][0]['outcome'],'unknown')
        with patch('mini_codex_backend.steering.Thread') as worker:
            self.s.steer(self.cid,self.run.id,m['text'],m['submission_key'],'s1','t1');worker.assert_not_called()
        def item(i):return SimpleNamespace(to_dict=lambda:{'id':i,'role':'user','turn_id':'t1','content':[{'type':'input_text','text':m['text']}]})
        a.api.items.list.return_value=[item('i1'),item('i2')];a.reconcile_steering(self.s,self.run)
        self.assertIsNone(m['actual_turn_id'])
        a.api.items.list.return_value=[item('i1')];a.reconcile_steering(self.s,self.run)
        self.assertEqual(self.s.snapshot(self.cid)['messages'][1]['actual_turn_id'],'t1')

    def test_cancel_does_not_target_another_active_turn(self):
        a=self.agent();a.api.turns.list.return_value=[SimpleNamespace(id='t2',subagent_id=None,status='running')]
        a.send_cancel(self.run);a.api.events.create.assert_not_called()

    def test_preflight_failure_never_claims_remote_submission(self):
        a=self.agent();a.api.retrieve.side_effect=TimeoutError();m=self.submit()
        self.s.dispatch_steering(self.run,m)
        self.assertEqual(m['delivery_state'],'not_sent');a.api.events.create.assert_not_called()

    def test_race_link_transaction_rolls_back_on_message_write_failure(self):
        m=self.submit()
        self.s.store.db.executescript("CREATE TRIGGER reject_message BEFORE UPDATE ON messages BEGIN SELECT RAISE(ABORT, 'test'); END;")
        with self.assertRaises(sqlite3.Error): self.s.link_steering(self.run,m,{'id':'i1','turn_id':'t2'})
        self.assertEqual(len(self.s.snapshot(self.cid)['runs']),1)
        self.assertEqual(self.s.store.db.execute('SELECT count(*) FROM runs').fetchone()[0],1)

    def test_unresolved_instruction_blocks_new_run_even_after_target_ended(self):
        m=self.submit();self.s.message_update(m,delivery_state='accepted')
        self.s.update(self.run,status='completed')
        with self.assertRaises(RequestError): self.s.start(self.cid,'followup',str(uuid4()))

    def test_restart_prepared_is_not_sent_and_preserves_original_target(self):
        m=self.submit()
        other=Service(Settings(),store=Store(self.tmp.name));self.addCleanup(other.store.close)
        other.restore_steering();row=other.snapshot(self.cid)['messages'][1]
        self.assertEqual(row['delivery_state'],'not_sent')
        self.assertEqual((row['text'],row['submission_key'],row['intended_turn_id']),(m['text'],m['submission_key'],'t1'))

    def test_remote_target_completed_during_preflight_does_not_send(self):
        a=self.agent();a.api.turns.list.return_value=[SimpleNamespace(id='t1',subagent_id=None,status='completed')]
        m=self.submit();self.s.dispatch_steering(self.run,m)
        self.assertEqual(m['delivery_state'],'not_sent');a.api.events.create.assert_not_called()

    def test_stop_is_serviced_while_remote_instruction_call_is_blocked(self):
        from threading import Event
        entered,release,cancelled,finished=Event(),Event(),Event(),Event()
        class BlockedRunner:
            def steer(inner,service,run,m):
                service.message_update(m,delivery_state='sending');entered.set()
                release.wait(3)
                service.message_update(m,delivery_state='accepted',actual_turn_id=run.turn_id)
                finished.set()
            def cancel(inner,service,run): cancelled.set()
        self.s.runner=BlockedRunner()
        self.s.steer(self.cid,self.run.id,'shorter',str(uuid4()),'s1','t1')
        try:
            self.assertTrue(entered.wait(2))
            self.s.cancel(self.run.id)
            self.assertTrue(cancelled.wait(2));self.assertFalse(finished.is_set())
        finally:
            release.set();self.assertTrue(finished.wait(2))

    def test_stop_intent_is_saved_after_main_turn_ends_with_unresolved_delivery(self):
        m=self.submit();self.s.message_update(m,delivery_state='unknown')
        self.s.update(self.run,status='completed')
        self.s.cancel(self.run.id)
        self.assertTrue(self.run.cancel_requested);self.assertEqual(self.run.status,'cancelling')

    def test_live_steering_lookup_does_not_overwrite_stream_with_saved_output(self):
        a=self.agent();a.reconcile_steering=MagicMock();a.reconcile=MagicMock()
        self.s._recheck(self.run)
        a.reconcile_steering.assert_called_once_with(self.s,self.run);a.reconcile.assert_not_called()
        self.s.update(self.run,status='unknown')
        self.s._recheck(self.run);a.reconcile.assert_called_once_with(self.s,self.run)

    def test_multiple_assistant_items_preserve_markdown_block_boundaries(self):
        from mini_codex_backend.agents import TurnText
        text=TurnText()
        for i,value in enumerate(['1. Original streamed response.', '| Decision | Next action |\n|---|---|\n| Keep | Test |']):
            text.accept({'type':'agent.session.turn.output_text.done','event_id':str(i),'turn_id':'t1',
                         'output_index':i,'content_index':0,'text':value})
        self.assertIn('response.\n\n| Decision',text.text)

    def test_failed_live_lookup_preserves_state_and_does_not_leak_provider_exception(self):
        a=self.agent();a.reconcile_steering=MagicMock(side_effect=RuntimeError('provider-secret-canary'))
        from contextlib import redirect_stdout,redirect_stderr
        from io import StringIO
        log=StringIO()
        with redirect_stdout(log),redirect_stderr(log): self.s._recheck(self.run)
        self.assertNotIn('provider-secret-canary',log.getvalue())
        self.assertEqual(self.run.status,'running');self.assertEqual(self.run.text,'')

    def test_accepted_input_is_not_marked_unsent_when_item_lookup_fails(self):
        a=self.agent();m=self.submit()
        a.reconcile_steering=MagicMock(side_effect=TimeoutError())
        self.s.dispatch_steering(self.run,m)
        self.assertEqual(m['delivery_state'],'accepted')
        self.assertIsNone(m['actual_turn_id']);self.assertTrue(self.s.unsettled_steering(self.run))
        a.api.events.create.assert_called_once()
        with self.assertRaises(RequestError):self.submit('next instruction')
        self.s.steer(self.cid,self.run.id,m['text'],m['submission_key'],'s1','t1')
        a.api.events.create.assert_called_once()

    def test_fixture_cancel_before_late_acceptance_does_not_stay_unknown(self):
        m=self.submit();update=self.s.message_update
        def interleave(message,**values):
            result=update(message,**values)
            if values.get('delivery_state')=='sending':
                self.s.cancel(self.run.id);self.s.update(self.run,status='cancelled')
                self.assertEqual(self.run.status,'unknown')
            return result
        with patch.object(self.s,'message_update',side_effect=interleave):
            self.s.dispatch_steering(self.run,m)
        self.assertEqual(m['delivery_state'],'accepted')
        self.assertEqual(self.run.status,'cancelled')
        self.assertEqual(m['actual_turn_id'],'t1')

    def test_remote_rejection_and_timeout_keep_distinct_delivery_states(self):
        from openai import APIStatusError
        from httpx2 import Response,Request
        a=self.agent()
        def error(status):
            return APIStatusError('rejected',response=Response(status,request=Request('POST','https://api.openai.com/v1/agents/sessions/s1/events')),body={})
        a.api.events.create.side_effect=[error(400),error(408)]
        first=self.submit();self.s.dispatch_steering(self.run,first)
        self.assertEqual(first['delivery_state'],'failed');self.assertFalse(self.s.unsettled_steering(self.run))
        second=self.submit();self.s.dispatch_steering(self.run,second)
        self.assertEqual(second['delivery_state'],'unknown');self.assertTrue(self.s.unsettled_steering(self.run))

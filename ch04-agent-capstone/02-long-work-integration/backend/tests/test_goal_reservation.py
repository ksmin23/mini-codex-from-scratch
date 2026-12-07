"""Exercise G2 claims through independent SQLite connections without dispatch."""
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
import unittest
from unittest.mock import Mock, patch

import test_goals as fixtures
from mini_codex_backend.goal_reservation import PROFILE
from mini_codex_backend.service import RequestError, Service
from mini_codex_backend.storage import Store


class GoalReservationTests(unittest.TestCase):
    setUp = fixtures.GoalsTests.setUp
    create = fixtures.GoalsTests.create
    act = fixtures.GoalsTests.act

    def ready(self, session='session-1', *, next_action='Compare evidence', evidence_hash='a' * 64):
        goal = self.act(self.create(), 'start')
        run = self.s.get_run(goal['steps'][0]['run_id'])
        answer = json.dumps(dict(summary='Official evidence', proposed_status='continue',
                                 next_action=next_action, expected_outcome='Two rows'))
        self.s.update(run, session_id=session, turn_id='turn-1',
                      goal_output={'version': 1, 'messages': {}, 'conflict': False})
        self.s.observe_goal_message(run, dict(id='final-1', type='message', phase='final_answer',
                                    status='completed', role='assistant', turn_id='turn-1',
                                    content=[dict(type='output_text', text=answer)]), 'stream')
        self.s.update(run, status='completed', text=answer, submission_state='submitted',
                      settings_status='fixture', mcp={'servers': [], 'status': 'fixture',
                                                      'evidence_profile': PROFILE, 'evidence_hash': evidence_hash})
        self.s.record_usage(run, {'total_tokens': 100}, 'turn.usage')
        return self.s.goal(goal['id'])

    def arm(self, goal):
        return self.s.prepare_fixture_followup(goal['id'], goal['revision'], user_opt_in=True)

    def other(self, runner=None):
        service = Service(fixtures.SETTINGS, runner=runner, store=Store(self.tmp.name))
        self.addCleanup(service.store.close)
        return service

    def test_one_claim_across_two_connections(self):
        goal = self.ready()
        contract = self.arm(goal)
        barrier = Barrier(2)
        def compete(service):
            barrier.wait(timeout=5)
            try:
                return service.reserve_fixture_followup(goal['id'], contract['generation'])
            except RequestError:
                return None
        with patch('mini_codex_backend.goals.Thread') as worker, ThreadPoolExecutor(2) as pool:
            results = list(pool.map(compete, [self.s, self.other()]))
            worker.assert_not_called()
        claims = [claim for claim in results if claim]
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]['session_id'], 'session-1')
        self.assertEqual(claims[0]['sequence'], 2)
        stored = self.s.goal(goal['id'])
        self.assertEqual(stored['auto_followup']['reservation'], claims[0])
        self.assertEqual(stored['reserved'], goal['reserved'])
        self.assertFalse(self.s.goal_snapshot(self.cid)['automatic_dispatch'])

    def test_blocks_unknown_usage_policy_and_opt_in(self):
        goal = self.ready()
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.s.prepare_fixture_followup(goal['id'], goal['revision'], user_opt_in=False)
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.other(Mock()).prepare_fixture_followup(goal['id'], goal['revision'], user_opt_in=True)
        for changes, code in [
            ({'terminal': False}, 'goalResultUnknown'),
            ({'usage_known': False}, 'goalUsageUnknown'),
        ]:
            updated = self.s.goal(goal['id'])
            updated['steps'][0]['intent'].update(changes)
            with self.s.foundation.transaction():
                self.s.goal_save(updated)
            with self.assertRaisesRegex(RequestError, code):
                self.arm(updated)
            with self.s.foundation.transaction():
                self.s.goal_save(goal)
        goal = self.s.goal(goal['id'])
        run = self.s.get_run(goal['steps'][0]['run_id'])
        self.s.record_usage(run, {'total_tokens': 120000}, 'turn.usage')
        with self.assertRaisesRegex(RequestError, 'goalLimit'):
            self.arm(self.s.goal(goal['id']))

    def test_other_goal_blocked_and_restart_preserves_disarmed_claim(self):
        goal = self.ready()
        self.cid = self.s.create()['id']
        other_goal = self.ready('session-2')
        contract = self.arm(goal)
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.arm(other_goal)
        claim = self.s.reserve_fixture_followup(goal['id'], contract['generation'])
        restarted = self.other()
        with patch('mini_codex_backend.goals.Thread') as worker:
            restarted.restore()
            worker.assert_not_called()
        stored = restarted.goal(goal['id'])
        self.assertEqual(stored['auto_followup']['state'], 'disarmed')
        self.assertEqual(stored['auto_followup']['reason'], 'restart_review')
        self.assertEqual(stored['auto_followup']['reservation'], claim)
        self.assertEqual(len(stored['steps']), 1)
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            restarted.reserve_fixture_followup(goal['id'], contract['generation'])

    def test_pause_invalidates_claim(self):
        goal = self.ready()
        contract = self.arm(goal)
        paused = self.act(self.s.goal(goal['id']), 'pause')
        self.assertEqual(paused['auto_followup']['state'], 'disarmed')
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.s.reserve_fixture_followup(goal['id'], contract['generation'])

    def test_manual_continue_revokes_claim_and_uses_original_session(self):
        goal = self.ready()
        contract = self.arm(goal)
        self.s.reserve_fixture_followup(goal['id'], contract['generation'])
        continued = self.act(self.s.goal(goal['id']), 'continue')
        self.assertEqual(continued['auto_followup']['state'], 'disarmed')
        self.assertEqual(continued['steps'][1]['intent']['remote_ref'], 'session-1')
        self.assertEqual(continued['reserved'], {'steps': 2, 'inputs': 2, 'sessions': 1})
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.s.reserve_fixture_followup(goal['id'], contract['generation'])

    def test_rechecks_persisted_final_answer_at_reservation(self):
        goal = self.ready()
        contract = self.arm(goal)
        run = self.s.get_run(goal['steps'][0]['run_id'])
        # Simulate a late persisted update before the Goal observer updates its revision.
        row = run.public()
        row['goal_output'] = {**row['goal_output'], 'conflict': True}
        self.s.store.save(self.s.conversations[self.cid], row)
        with self.assertRaisesRegex(RequestError, 'goalProposal'):
            self.s.reserve_fixture_followup(goal['id'], contract['generation'])
        self.assertIsNone(self.s.goal(goal['id'])['auto_followup']['reservation'])

    def test_blocks_newer_run_usage_before_goal_observer_accounts_for_it(self):
        goal = self.ready()
        contract = self.arm(goal)
        run = self.s.get_run(goal['steps'][0]['run_id'])
        row = run.public()
        row['activity_usage'] = {**row['activity_usage'], 'values': {'total_tokens': 61000}}
        self.s.store.save(self.s.conversations[self.cid], row)
        with self.assertRaisesRegex(RequestError, 'goalUsageUnknown'):
            self.s.reserve_fixture_followup(goal['id'], contract['generation'])
        self.assertIsNone(self.s.goal(goal['id'])['auto_followup']['reservation'])

    def claimed(self):
        goal = self.ready()
        contract = self.arm(goal)
        claim = self.s.reserve_fixture_followup(goal['id'], contract['generation'])
        return goal['id'], claim['id']

    def test_two_connections_create_one_run_and_send_once(self):
        gid, claim = self.claimed()
        second = self.other()
        barrier = Barrier(2)
        send = Mock(return_value='fixture stream')
        def compete(service):
            barrier.wait(timeout=5)
            run_id = service.consume_fixture_followup(gid, claim)
            try:
                service.submit_fixture_followup(gid, run_id, send)
            except RequestError as exc:
                self.assertEqual(exc.code, 'goalAutoDisabled')
            return run_id
        with patch('mini_codex_backend.goals.Thread') as worker, ThreadPoolExecutor(2) as pool:
            ids = list(pool.map(compete, [self.s, second]))
            worker.assert_not_called()
        self.assertEqual(ids[0], ids[1])
        goal = self.s.goal(gid)
        self.assertEqual(goal['reserved'], {'steps': 2, 'inputs': 2, 'sessions': 1})
        self.assertEqual(len(self.other().snapshot(self.cid)['runs']), 2)
        self.assertEqual(goal['steps'][1]['intent']['state'], 'submitting')
        self.assertEqual(len(self.s.store.messages(self.cid)), 2)
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], 'session-1')
        self.assertIn('Step 2: Compare evidence', send.call_args.args[1])
        self.assertEqual(send.call_args.kwargs['idempotency_key'], ids[0])

    def test_pause_before_consumption_or_submission_blocks_transport(self):
        gid, claim = self.claimed()
        self.act(self.s.goal(gid), 'pause')
        with self.assertRaises(RequestError):
            self.s.consume_fixture_followup(gid, claim)
        self.assertEqual(len(self.s.goal(gid)['steps']), 1)

        self.cid = self.s.create()['id']
        goal = self.ready('session-2')
        contract = self.arm(goal)
        claim = self.s.reserve_fixture_followup(goal['id'], contract['generation'])
        run_id = self.s.consume_fixture_followup(goal['id'], claim['id'])
        other = self.other()
        self.act(other.goal(goal['id']), 'pause')
        send = Mock()
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            other.submit_fixture_followup(goal['id'], run_id, send)
        send.assert_not_called()

    def test_restart_revokes_prepared_run_without_replay(self):
        gid, claim = self.claimed()
        rid = self.s.consume_fixture_followup(gid, claim)
        restarted = self.other()
        with patch('mini_codex_backend.goals.Thread') as worker:
            restarted.restore()
            worker.assert_not_called()
        send = Mock()
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.s.submit_fixture_followup(gid, rid, send)
        send.assert_not_called()
        self.assertEqual(restarted.goal(gid)['auto_followup']['reason'], 'restart_review')
        self.assertEqual(restarted.get_run(rid).submission_state, 'prepared')

    def test_lost_response_cannot_retry_before_or_after_restart(self):
        gid, claim = self.claimed()
        rid = self.s.consume_fixture_followup(gid, claim)
        send = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            self.s.submit_fixture_followup(gid, rid, send)
        restarted = self.other()
        with patch('mini_codex_backend.goals.Thread') as worker:
            restarted.restore()
            worker.assert_not_called()
        self.assertEqual(restarted.get_run(rid).status, 'unknown')
        self.assertEqual(restarted.goal(gid)['steps'][1]['intent']['state'], 'unknown')
        self.assertEqual(restarted.consume_fixture_followup(gid, claim), rid)
        for service in (self.s, restarted):
            with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
                service.submit_fixture_followup(gid, rid, send)
        send.assert_called_once()

    def test_restart_at_submitting_boundary_preserves_uncertainty(self):
        gid, claim = self.claimed()
        rid = self.s.consume_fixture_followup(gid, claim)
        self.s.begin_followup_submission(self.s.get_run(rid), ['turn-1'])
        restarted = self.other()
        restarted.restore()
        self.assertEqual(restarted.get_run(rid).status, 'unknown')
        self.assertEqual(restarted.get_run(rid).submission_state, 'submitting')
        send = Mock()
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            restarted.submit_fixture_followup(gid, rid, send)
        send.assert_not_called()

    def test_lost_response_preserves_cancellation_from_other_connection(self):
        gid, claim = self.claimed()
        rid = self.s.consume_fixture_followup(gid, claim)
        def cancel_then_lose_response(*args, **kwargs):
            other = self.other()
            other.goal_action(
                gid, {'action': 'cancel', 'expected_revision': other.goal(gid)['revision'],
                      'request_id': 'cancel-after-submit'})
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            self.s.submit_fixture_followup(gid, rid, cancel_then_lose_response)
        stored = self.s.goal(gid)
        self.assertEqual(stored['state'], 'stopping')
        self.assertTrue(self.s.get_run(rid).cancel_requested)
        self.assertEqual(stored['steps'][-1]['intent']['state'], 'unknown')
        # Replaying the consumption on a connection with a stale Run cache
        # retrieves the original id without re-entering the cancellation path.
        stale = self.other()
        stale.runs.pop(rid)
        self.assertEqual(stale.consume_fixture_followup(gid, claim), rid)

    def test_failed_run_save_leaves_reservation_unconsumed(self):
        import sqlite3
        gid, claim = self.claimed()
        original = self.s.store._save
        def fail_after_write(*args, **kwargs):
            original(*args, **kwargs)
            raise sqlite3.OperationalError('fixture write failure')
        with patch.object(self.s.store, '_save', side_effect=fail_after_write):
            with self.assertRaises(sqlite3.OperationalError):
                self.s.consume_fixture_followup(gid, claim)
        goal = self.s.goal(gid)
        self.assertEqual(goal['auto_followup']['state'], 'reserved')
        self.assertEqual(goal['reserved'], {'steps': 1, 'inputs': 1, 'sessions': 1})
        self.assertEqual(len(self.s.store.messages(self.cid)), 1)
        rid = self.s.consume_fixture_followup(gid, claim)
        self.assertEqual(self.s.goal(gid)['steps'][1]['run_id'], rid)

    def test_dispatcher_sends_once_across_two_connections(self):
        goal = self.ready()
        generation = self.arm(goal)['generation']
        send = Mock(return_value='fixture stream')
        other = self.other()
        barrier = Barrier(2)

        def dispatch(service):
            barrier.wait(timeout=5)
            try:
                return service.dispatch_fixture_followup(goal['id'], generation, send)
            except RequestError as exc:
                self.assertIn(exc.code, ('goalAutoDisabled', 'goalConflict'))
                return None

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(dispatch, [self.s, other]), ['fixture stream', None])
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], 'session-1')
        stored = self.s.goal(goal['id'])
        self.assertEqual(stored['reserved'], {'steps': 2, 'inputs': 2, 'sessions': 1})
        self.assertEqual(stored['steps'][1]['run_id'], send.call_args.kwargs['idempotency_key'])
        self.assertFalse(self.s.goal_snapshot(self.cid)['automatic_dispatch'])

    def test_dispatcher_holds_repeated_action_and_missing_evidence(self):
        for i, (kwargs, code) in enumerate([
            ({'next_action': 'ＣＯＭＰＡＲＥ   mcp-connections!'}, 'goalRepeatedAction'),
            ({'evidence_hash': None}, 'goalNoProgress'),
        ]):
            with self.subTest(code=code):
                self.cid = self.s.create()['id']
                goal = self.ready(session=f'session-{i}', **kwargs)
                generation = self.arm(goal)['generation']
                send = Mock()
                with self.assertRaisesRegex(RequestError, code):
                    self.s.dispatch_fixture_followup(goal['id'], generation, send)
                send.assert_not_called()
                held = self.s.goal(goal['id'])
                self.assertEqual((held['state'], held['reason']), ('awaiting_user', code))
                self.assertEqual(held['auto_followup']['state'], 'disarmed')
                self.assertIsNone(held['auto_followup']['reservation'])
                self.assertEqual(len(held['steps']), 1)

    def test_dispatcher_revocation_on_other_connection_before_transmission(self):
        goal = self.ready()
        generation = self.arm(goal)['generation']
        send = Mock()
        submit = self.s.submit_fixture_followup

        def revoke_then_submit(gid, rid, transport):
            other = self.other()
            other.goal_action(gid, {'action': 'pause', 'request_id': 'revoke-fixture',
                                   'expected_revision': other.goal(gid)['revision']})
            return submit(gid, rid, transport)

        with patch.object(self.s, 'submit_fixture_followup', side_effect=revoke_then_submit):
            with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
                self.s.dispatch_fixture_followup(goal['id'], generation, send)
        send.assert_not_called()
        stored = self.s.goal(goal['id'])
        self.assertEqual(stored['state'], 'paused_user')
        self.assertEqual(stored['auto_followup']['state'], 'disarmed')

    def test_dispatcher_lost_response_and_restart_never_send_again(self):
        goal = self.ready()
        generation = self.arm(goal)['generation']
        send = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            self.s.dispatch_fixture_followup(goal['id'], generation, send)
        restarted = self.other()
        restarted.restore()
        for service in (self.s, restarted):
            with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
                service.dispatch_fixture_followup(goal['id'], generation, send)
        stored = restarted.goal(goal['id'])
        self.assertEqual(stored['steps'][1]['intent']['state'], 'unknown')
        send.assert_called_once()

    def test_dispatcher_blocks_unknown_first_turn_and_live_adapter(self):
        goal = self.ready()
        generation = self.arm(goal)['generation']
        row = self.s.get_run(goal['steps'][0]['run_id']).public()
        self.s.store.save(self.s.conversations[self.cid], {**row, 'status': 'unknown'})
        send = Mock()
        with self.assertRaisesRegex(RequestError, 'goalResultUnknown'):
            self.s.dispatch_fixture_followup(goal['id'], generation, send)
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.other(Mock()).dispatch_fixture_followup(goal['id'], generation, send)
        send.assert_not_called()
        self.assertEqual(len(self.s.goal(goal['id'])['steps']), 1)

    def test_dispatcher_retires_prepared_run_when_evidence_disappears(self):
        goal = self.ready()
        generation = self.arm(goal)['generation']
        claim = self.s.reserve_fixture_followup(goal['id'], generation)
        rid = self.s.consume_fixture_followup(goal['id'], claim['id'])
        row = self.s.get_run(goal['steps'][0]['run_id']).public()
        self.s.store.save(self.s.conversations[self.cid], {
            **row, 'mcp': {**row['mcp'], 'evidence_hash': None},
        })
        send = Mock()
        with self.assertRaisesRegex(RequestError, 'goalNoProgress'):
            self.s.dispatch_fixture_followup(goal['id'], generation, send)
        send.assert_not_called()
        held = self.s.goal(goal['id'])
        self.assertEqual((held['state'], held['reason']), ('awaiting_user', 'goalNoProgress'))
        self.assertEqual(held['auto_followup']['state'], 'disarmed')
        self.assertEqual(self.s.get_run(rid).status, 'cancelled')
        self.assertEqual(self.s.get_run(rid).submission_state, 'prepared')
        self.assertTrue(held['steps'][1]['intent']['terminal'])

    def test_opt_out_retires_consumed_fixture_run_before_submission(self):
        gid, claim = self.claimed()
        rid = self.s.consume_fixture_followup(gid, claim)
        other = self.other()
        other.goal_auto_fixture = True
        revoked = other.goal_action(gid, {'action': 'fixture_auto_revoke',
                                   'expected_revision': other.goal(gid)['revision'],
                                   'request_id': 'revoke-consumed-fixture'})
        self.assertEqual(revoked['auto_followup']['state'], 'disarmed')
        self.assertEqual(revoked['reserved'], {'steps': 2, 'inputs': 2, 'sessions': 1})
        self.assertTrue(revoked['steps'][1]['intent']['terminal'])
        self.assertEqual(other.get_run(rid).status, 'cancelled')
        send = Mock()
        with self.assertRaisesRegex(RequestError, 'goalAutoDisabled'):
            self.s.submit_fixture_followup(gid, rid, send)
        send.assert_not_called()

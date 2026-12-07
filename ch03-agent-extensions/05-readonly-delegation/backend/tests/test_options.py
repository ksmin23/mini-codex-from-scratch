import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4
from mini_codex_backend.config import Settings, ConfigError, load_settings
from mini_codex_backend.options import agent_options
from mini_codex_backend.service import Service, RequestError
from mini_codex_backend.agents import Agents
from test_lab01 import wait_run


class OptionTests(unittest.TestCase):
    def test_toml_precedence_validation_and_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.toml'
            path.write_text('model="gpt-6-astra"\nmodel_reasoning_effort="low"\nservice_tier="default"\n')
            self.assertEqual(load_settings(path, env={}), Settings('gpt-6-astra', 45, 'low', 'default'))
            env = {'MINI_CODEX_REASONING_EFFORT': 'high', 'MINI_CODEX_SERVICE_TIER': 'fast'}
            self.assertEqual(load_settings(path, env=env).model_reasoning_effort, 'high')
            self.assertEqual(load_settings(path, env=env, effort='medium', tier='auto').service_tier, 'auto')
            self.assertEqual(agent_options(load_settings(path, env=env).public())['service_tier'], 'priority')
            for text in ['model_reasoning_effort="none"', 'service_tier="SECRET_BAD_TIER"', 'model_reasoning_effort=4']:
                path.write_text(text)
                with self.assertRaises(ConfigError) as caught:
                    load_settings(path, env={})
                self.assertNotIn('SECRET_BAD_TIER', str(caught.exception))

    def test_options_are_snapshotted_and_request_conflicts_include_options(self):
        service = Service(Settings())
        cid = service.create()['id']; key = str(uuid4())
        selected = {'model': 'gpt-6.1-sol', 'model_reasoning_effort': 'high', 'service_tier': 'fast'}
        first = service.start(cid, '/markdown-stop', key, selected)
        selected['service_tier'] = 'default'
        self.assertEqual(service.get_run(first['id']).settings['service_tier'], 'fast')
        self.assertEqual(service.start(cid, '/markdown-stop', key, dict(selected, service_tier='fast'))['id'], first['id'])
        with self.assertRaises(RequestError) as caught:
            service.start(cid, '/markdown-stop', key, selected)
        self.assertEqual(caught.exception.status, 409)
        service.cancel(first['id']); wait_run(service, first['id'])

    def test_invalid_options_do_not_create_a_run(self):
        service = Service(Settings()); cid = service.create()['id']
        for options in [[], {'model': []}, {'model': 'unreviewed-model'}, {'model_reasoning_effort': 'none'},
                        {'service_tier': 'ultrafast'}, {'api_key': 'SECRET'}, {'service_tier': None}]:
            with self.subTest(options=options):
                with self.assertRaises(RequestError) as caught:
                    service.start(cid, 'prompt', str(uuid4()), options)
                self.assertEqual(caught.exception.status, 400)
        self.assertEqual(service.snapshot(cid)['runs'], [])


class AdapterOptionTests(unittest.TestCase):
    def agent(self):
        agent = object.__new__(Agents); agent.settings = Settings(); agent.api = MagicMock()
        agent.api.retrieve.return_value.to_dict.return_value = {
            'spend_control': {'limit':100,'consumed':None}, 'status': 'idle', 'agent': {'model': 'gpt-6.1-sol', 'reasoning': {'effort': 'low'}, 'service_tier': 'priority', 'compaction': {'async': True}}}
        def events(tid):
            event = MagicMock(); event.to_dict.return_value = {
                'session_id': 's1', 'turn_id': tid, 'event_id': tid, 'type': 'agent.session.turn.completed'}
            return [event]
        agent.api.create.return_value.__enter__.return_value = events('t1')
        agent.api.stream.return_value.__enter__.return_value = events('t2')
        turn = MagicMock(); turn.id = 'old'; agent.api.turns.list.return_value = [turn]
        # Avoid text recovery: this fixture checks configuration ordering, not item retrieval.
        agent.recover = lambda service, run, baseline: 'completed'
        return agent

    def test_create_and_followup_apply_then_confirm_then_input(self):
        agent = self.agent(); service = Service(Settings(), agent); cid = service.create()['id']
        values = {'model': 'gpt-6.1-sol', 'model_reasoning_effort': 'low', 'service_tier': 'fast'}
        first = service.start(cid, 'first', str(uuid4()), values); wait_run(service, first['id'])
        self.assertEqual(agent.api.create.call_args.kwargs['agent'], agent_options(service.get_run(first['id']).settings, creating=True))
        second = service.start(cid, 'next', str(uuid4()), values); run = wait_run(service, second['id'])
        calls = [c[0] for c in agent.api.mock_calls]
        self.assertLess(calls.index('update'), calls.index('stream'))
        self.assertEqual(run.settings_status, 'confirmed')
        self.assertEqual(run.confirmed_settings['service_tier'], 'priority')
        self.assertEqual(agent.api.stream.call_count, 1)

    def test_failed_update_or_mismatch_never_submits_followup(self):
        for mode in ['reject', 'mismatch', 'active']:
            with self.subTest(mode=mode):
                agent = self.agent(); service = Service(Settings(), agent); cid = service.create()['id']
                first = service.start(cid, 'first', str(uuid4())); wait_run(service, first['id'])
                if mode == 'reject': agent.api.update.side_effect = OSError('SECRET')
                if mode == 'active': agent.api.retrieve.return_value.to_dict.return_value['status'] = 'in_progress'
                second = service.start(cid, 'next', str(uuid4()))
                run = wait_run(service, second['id'])
                self.assertEqual(run.status, 'failed')
                self.assertEqual(run.error, 'settingsFailed')
                agent.api.stream.assert_not_called()
                self.assertNotIn('SECRET', json.dumps(run.public()))

    def test_cancel_during_update_does_not_submit_a_turn(self):
        agent = self.agent(); service = Service(Settings(), agent); cid = service.create()['id']
        values = {'model': 'gpt-6.1-sol', 'model_reasoning_effort': 'low', 'service_tier': 'fast'}
        first = service.start(cid, 'first', str(uuid4()), values); wait_run(service, first['id'])
        def stop_during_update(*args, **kwargs):
            rid = service.snapshot(cid)['runs'][-1]['id']
            service.get_run(rid).stop.set()
        agent.api.update.side_effect = stop_during_update
        second = service.start(cid, 'next', str(uuid4()), values)
        self.assertEqual(wait_run(service, second['id']).status, 'cancelled')
        agent.api.stream.assert_not_called()

    def test_model_defaults_are_explicitly_reset(self):
        payload = agent_options(Settings().public())
        self.assertEqual(payload['reasoning'], {'effort': None})
        self.assertEqual(payload['service_tier'], 'auto')

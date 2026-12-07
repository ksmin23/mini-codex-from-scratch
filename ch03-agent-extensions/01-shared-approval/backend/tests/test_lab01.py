import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from mini_codex_backend.config import Settings, ConfigError, load_settings, api_key
from mini_codex_backend.service import Service, RequestError, TERMINAL, ANSWER
from mini_codex_backend.agents import Agents, TurnText


def wait_run(service, rid):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        run = service.get_run(rid)
        if run.status in TERMINAL:
            return run
        time.sleep(.01)
    raise AssertionError('run did not finish')


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'config.toml'

    def test_absent_and_precedence(self):
        self.assertEqual(load_settings(self.path, env={}), Settings())
        self.path.write_text('model="file-model"\n[mini_codex]\nrequest_timeout_seconds=5\n')
        env = {'MINI_CODEX_MODEL': 'env-model', 'MINI_CODEX_REQUEST_TIMEOUT_SECONDS': '8'}
        self.assertEqual(load_settings(self.path, env={}), Settings('file-model', 5))
        self.assertEqual(load_settings(self.path, env=env), Settings('env-model', 8))
        self.assertEqual(load_settings(self.path, 'cli-model', 9, env), Settings('cli-model', 9))

    def test_invalid_values_never_echo_secret(self):
        for text in ['model = "SECRET', 'model=4', 'secret="SECRET"',
                     '[mini_codex]\nrequest_timeout_seconds=false',
                     '[mini_codex]\nrequest_timeout_seconds=0',
                     '[mini_codex]\nrequest_timeout_seconds=inf', '[mini_codex]\nunknown="SECRET"']:
            with self.subTest(text=text):
                self.path.write_text(text)
                with self.assertRaises(ConfigError) as result:
                    load_settings(self.path, env={})
                self.assertNotIn('SECRET', str(result.exception))

    def test_invalid_file_cannot_be_hidden_by_cli_overrides(self):
        self.path.write_text('model=42\n')
        with self.assertRaises(ConfigError):
            load_settings(self.path, 'valid-model', 45, env={})

    def test_override_limits(self):
        self.assertEqual(load_settings(self.path, 'x' * 128, 3600, env={}), Settings('x' * 128, 3600))
        for model, timeout in [('', 45), ('x' * 129, 45), ('ok', -1), ('ok', 3601),
                               ('ok', float('nan')), ('ok', True)]:
            with self.subTest(model_length=len(model), timeout=timeout):
                with self.assertRaises(ConfigError):
                    load_settings(self.path, model, timeout, env={})
        with self.assertRaises(ConfigError):
            load_settings(self.path, env={'MINI_CODEX_REQUEST_TIMEOUT_SECONDS': 'not-numeric'})

    def test_key_precedence(self):
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-env'}, clear=True), patch('dotenv.dotenv_values', return_value={'OPENAI_API_KEY': 'test-file'}):
            self.assertEqual(api_key(), 'test-env')
        with patch.dict(os.environ, {}, clear=True), patch('dotenv.dotenv_values', return_value={'OPENAI_API_KEY': 'test-file'}):
            self.assertEqual(api_key(), 'test-file')


class RunTests(unittest.TestCase):
    def setUp(self):
        self.service = Service(Settings())
        self.cid = self.service.create()['id']

    def test_stream_cancel_and_same_request(self):
        s = self.service
        request = str(uuid4())
        first = s.start(self.cid, 'question', request)
        self.assertEqual(first['id'], s.start(self.cid, 'question', request)['id'])
        time.sleep(.3)
        partial = s.snapshot(self.cid)['runs'][0]
        self.assertGreater(len(partial['text']), 0)
        self.assertLess(len(partial['text']), len(ANSWER))
        self.assertEqual(partial['status'], 'running')
        with self.assertRaises(RequestError):
            s.start(self.cid, 'other', str(uuid4()))
        s.cancel(first['id'])
        run = wait_run(s, first['id'])
        self.assertEqual(run.status, 'cancelled')
        self.assertEqual(s.cancel(run.id)['status'], 'cancelled')
        self.assertEqual(len(s.snapshot(self.cid)['runs']), 1)

    def test_failure_then_followup(self):
        failed = self.service.start(self.cid, '/fixture-error', str(uuid4()))
        self.assertEqual(wait_run(self.service, failed['id']).status, 'failed')
        following = self.service.start(self.cid, 'retry', str(uuid4()))
        self.service.cancel(following['id'])
        self.assertNotEqual(following['id'], failed['id'])
        self.assertEqual(following['conversation_id'], self.cid)
        wait_run(self.service, following['id'])

    def test_disconnect_does_not_cancel(self):
        first = self.service.start(self.cid, 'question', str(uuid4()))
        run = wait_run(self.service, first['id'])
        self.assertEqual(run.status, 'completed')
        self.assertEqual(run.text, ANSWER)
        self.assertEqual(self.service.snapshot(self.cid)['runs'][0]['id'], run.id)

    def test_conflicting_request_and_missing(self):
        request = str(uuid4())
        run = self.service.start(self.cid, 'question', request)
        with self.assertRaises(RequestError):
            self.service.start(self.cid, 'changed', request)
        self.service.cancel(run['id'])
        wait_run(self.service, run['id'])
        with self.assertRaises(RequestError):
            Service(Settings()).snapshot(self.cid)


class AgentTests(unittest.TestCase):
    def test_duplicate_delta_done_and_foreign_turn(self):
        text = TurnText()
        def event(eid,kind,**values):
            return dict(event_id=eid, turn_id='t1', type='agent.session.turn.'+kind,
                        output_index=0,content_index=0,**values)
        delta = event('e1','output_text.delta',delta='hello')
        text.accept(delta);text.accept(delta)
        text.accept(event('e2','output_text.done',text='hello world'))
        text.accept(event('e3','output_text.delta',delta='duplicated late fragment'))
        self.assertEqual(text.text,'hello world')
        self.assertIsNone(text.accept(dict(delta, event_id='e4',turn_id='t2')))
        self.assertEqual(text.accept(event('e5','completed')), 'completed')

    def test_completed_without_text_recovers_saved_items(self):
        from unittest.mock import MagicMock
        agent = object.__new__(Agents); agent.settings = Settings(); agent.api = MagicMock()
        event = MagicMock(); event.to_dict.return_value = dict(event_id='e', session_id='s1',
            turn_id='t1', type='agent.session.turn.completed')
        agent.api.create.return_value.__enter__.return_value = [event]
        turn = MagicMock(); turn.id = 't1'; turn.subagent_id = None; turn.status = 'completed'
        agent.api.turns.list.return_value = [turn]
        item = MagicMock(); item.to_dict.return_value = dict(turn_id='t1',role='assistant',
            content=[{'type':'output_text','text':'saved answer'}])
        agent.api.items.list.return_value = [item]
        s = Service(Settings(),agent); cid = s.create()['id']
        run = s.start(cid,'question',str(uuid4()))
        self.assertEqual(wait_run(s,run['id']).text,'saved answer')

    def test_uncertain_submission_is_not_retried_or_declared_cancelled(self):
        from unittest.mock import MagicMock
        agent = object.__new__(Agents)
        agent.settings = Settings()
        agent.api = MagicMock()
        agent.api.create.side_effect = OSError('secret provider detail')
        s = Service(Settings(), agent); cid = s.create()['id']
        run = s.start(cid, 'hello', str(uuid4()))
        deadline = time.monotonic() + 3
        while s.get_run(run['id']).status != 'unknown' and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertEqual(s.get_run(run['id']).status, 'unknown')
        self.assertEqual(s.cancel(run['id'])['status'], 'unknown')
        self.assertEqual(agent.api.create.call_count, 1)
        self.assertNotIn('secret', str(s.snapshot(cid)))
        with self.assertRaises(RequestError):
            s.start(cid, 'resubmit', str(uuid4()))

    def test_first_input_submitted_once_followup_reuses_session(self):
        from unittest.mock import MagicMock
        agent = object.__new__(Agents)
        agent.settings = Settings()
        agent.api = MagicMock()
        agent.api.retrieve.return_value.to_dict.return_value = {
            'spend_control': {'limit':100,'consumed':None}, 'status': 'idle', 'agent': {'model': 'gpt-6-astra', 'reasoning': {'effort': None}, 'service_tier': 'auto', 'compaction': {'async': True}}}
        def events(tid):
            out = []
            for eid,kind,values in [('a','output_text.delta',{'delta':'ok'}),('b','completed',{})]:
                item = MagicMock(); item.to_dict.return_value = dict(session_id='s1', turn_id=tid,
                    event_id=tid+eid, type='agent.session.turn.'+kind,output_index=0,content_index=0,**values)
                out.append(item)
            return out
        agent.api.create.return_value.__enter__.return_value = events('t1')
        agent.api.stream.return_value.__enter__.return_value = events('t2')
        old = MagicMock();old.id = 't1';agent.api.turns.list.return_value = [old]
        s = Service(Settings(),agent);cid=s.create()['id']
        first=s.start(cid,'hello',str(uuid4()));wait_run(s,first['id'])
        second=s.start(cid,'next',str(uuid4()));run=wait_run(s,second['id'])
        self.assertEqual(agent.api.create.call_count,1)
        self.assertEqual(agent.api.stream.call_count,1)
        self.assertEqual(agent.api.create.call_args.kwargs['input'][0]['content'][0]['text'],'hello')
        self.assertEqual(run.turn_id,'t2')
        self.assertEqual(run.session_id,'s1')


if __name__ == '__main__':
    unittest.main()

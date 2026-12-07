"""Managed compaction contract; no local summarization or invented trigger."""
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from mini_codex_backend.config import Settings, ConfigError, load_settings
from mini_codex_backend.options import agent_options
from mini_codex_backend.service import Service
from mini_codex_backend.storage import Store
from test_lab01 import wait_run
import test_options


class CompactionTests(unittest.TestCase):
    def test_boolean_config_default_and_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.toml'
            self.assertTrue(load_settings(path, env={}).compaction_async)
            for value in (True, False):
                path.write_text('[mini_codex.compaction]\nasync = ' + str(value).lower())
                settings = load_settings(path, env={})
                self.assertIs(settings.compaction_async, value)
                self.assertEqual(agent_options(settings.public(), creating=True)['compaction'], {'async': value})
                self.assertNotIn('compaction', agent_options(settings.public()))
            for text in ['[mini_codex.compaction]\nasync="SECRET"', '[mini_codex.compaction]\nasync=1',
                         '[mini_codex.compaction]\nasync=[]', '[mini_codex]\ncompaction=false',
                         '[mini_codex.compaction]\nthreshold=100', 'model_auto_compact_token_limit=100']:
                path.write_text(text)
                with self.assertRaises(ConfigError) as caught:
                    load_settings(path, model='valid', env={})
                self.assertNotIn('SECRET', str(caught.exception))

    def test_both_modes_confirmed_and_followup_retains_same_session(self):
        for value in (True, False):
            agent = test_options.AdapterOptionTests().agent()
            agent.api.retrieve.return_value.to_dict.return_value['agent']['compaction'] = {'async': value}
            service = Service(Settings(compaction_async=value), agent)
            cid = service.create()['id']
            opts = {'model':'gpt-6.1-sol','model_reasoning_effort':'low','service_tier':'fast'}
            first = service.start(cid, 'remember this original', str(uuid4()), opts)
            run = wait_run(service, first['id'])
            self.assertEqual(agent.api.create.call_args.kwargs['agent']['compaction'], {'async': value})
            self.assertIs(run.confirmed_settings['compaction_async'], value)
            second = service.start(cid, 'recall it', str(uuid4()), opts)
            after = wait_run(service, second['id'])
            self.assertEqual(after.settings_status, 'confirmed')
            self.assertEqual(after.session_id, run.session_id)
            self.assertNotIn('compaction', agent.api.update.call_args.kwargs['agent'])
            self.assertEqual(service.snapshot(cid)['runs'][0]['prompt'], 'remember this original')

    def test_changed_missing_or_malformed_mode_never_submits_followup(self):
        for remote in ({'async':False}, None, {'async':'true'}, {'async':1}):
            agent = test_options.AdapterOptionTests().agent()
            service = Service(Settings(), agent); cid = service.create()['id']
            first = service.start(cid, 'first', str(uuid4())); wait_run(service, first['id'])
            agent.api.retrieve.return_value.to_dict.return_value['agent']['compaction'] = remote
            second = service.start(cid, 'must not submit', str(uuid4()))
            run = wait_run(service, second['id'])
            self.assertEqual(run.status, 'failed')
            self.assertEqual(run.error, 'compactionNewSession')
            agent.api.stream.assert_not_called()
            self.assertEqual(run.submission_state, 'prepared')

    def test_history_and_mode_survive_store_reopen_and_legacy_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory); service = Service(Settings(compaction_async=False), store=store)
            cid = service.create()['id']
            first = service.start(cid, '/markdown-stop', str(uuid4()))
            service.cancel(first['id']); run = wait_run(service, first['id'])
            original = run.public()
            store.db.close()
            reopened = Store(directory); restored = Service(Settings(), store=reopened); restored.restore()
            self.assertEqual(restored.snapshot(cid)['runs'][0], original)
            # Existing checkpoints have no new setting; loading must not invent historical values.
            row = restored.get_run(run.id).public(); row['settings'].pop('compaction_async')
            reopened.save(restored.conversations[cid], row)
            legacy = Service(Settings(), store=reopened)
            self.assertNotIn('compaction_async', legacy.get_run(run.id).settings)
            reopened.db.close()

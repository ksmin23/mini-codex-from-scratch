import base64
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import sys
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from mini_codex_backend.config import Settings
from mini_codex_backend.inline_feedback import diff_rows
from mini_codex_backend.local_patches import digest
from mini_codex_backend.service import RequestError, Service
from mini_codex_backend.storage import Store


class InlineFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.home / 'source'
        self.root.mkdir()
        (self.root / 'app.py').write_bytes(b'base\n')
        self.store = Store(self.home / 'db')
        self.addCleanup(self.store.close)
        self.service = Service(Settings(), store=self.store)
        project = self.service.project('Feedback', str(self.root))
        self.cid = self.service.create(project['id'])['id']
        review = self.service.folder_review(project['id'])
        self.snapshot = self.service.confirm_snapshot(project['id'], review['id'], ['app.py'], str(uuid4()))
        self.worker = self.enterContext(patch('mini_codex_backend.service.Thread'))
        self.first = self.publish(b'first\n')
        self.note = self.service.feedback_save(self.first.id, {**self.anchor(self.first), 'text': 'Preserve the fix'})

    def publish(self, content, run=None):
        if run is None:
            result = self.service.start(self.cid, 'Fix', str(uuid4()), snapshot_id=self.snapshot['id'], coding_task=True)
            run = self.service.get_run(result['id'])
        change = {'path': 'app.py', 'before_sha256': digest(b'base\n'), 'after_sha256': digest(content)}
        self.service.save_patch_source(run, {'changes': [change], 'diff': content.decode()},
                                       {'app.py': base64.b64encode(content).decode()})
        self.service.update(run, status='completed', coding_state='passed')
        return run

    def anchor(self, run):
        view = self.service.feedback_view(run.id)
        file = view['files'][0]
        row = next(row for row in file['rows'] if row and row['kind'] == 'add')
        return {'version': view['version'], 'path': file['path'], 'side': row['side'],
                'line': row['line'], 'line_hash': row['hash']}

    def body(self, note=None):
        note = note or self.note
        return {**{key: note[key] for key in ('id', 'revision', 'version')},
                'request_id': str(uuid4()), 'prompt': 'Handle zero'}

    def test_diff_sides_and_no_final_newline(self):
        rows = diff_rows((b'one\nold', b'one\nnew'))
        self.assertEqual([(row['kind'], row['side'], row['line']) for row in rows],
                         [('context', 'old', 1), ('context', 'new', 1), ('remove', 'old', 2), ('add', 'new', 2)])
        self.assertEqual(rows[-1]['hash'], digest(b'new'))
        self.assertEqual(diff_rows((None, b'added'))[0]['side'], 'new')
        self.assertEqual(diff_rows((b'deleted', None))[0]['side'], 'old')

    def test_stale_requires_latest_reanchor_even_when_line_bytes_match(self):
        second = self.publish(b'first\n')
        self.worker.reset_mock()
        with self.assertRaises(RequestError) as stale:
            self.service.feedback_submit(self.first.id, self.body())
        self.assertEqual(stale.exception.code, 'feedbackStale')
        self.worker.assert_not_called()
        old_revision = {key: self.note[key] for key in ('id', 'revision')}
        third = self.publish(b'third\n')
        with self.assertRaises(RequestError):
            self.service.feedback_save(second.id, {**self.anchor(second), **old_revision})
        updated = self.service.feedback_save(third.id, {**self.anchor(third), **old_revision})
        with self.assertRaises(RequestError):
            self.service.feedback_save(third.id, {**self.anchor(third), **old_revision})
        self.assertEqual(updated['revision'], 2)
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM inline_feedback').fetchone()[0], 2)
        self.assertEqual(self.service.feedback_submit(third.id, self.body(updated))['inline_feedback'], updated)
        self.assertEqual((self.root / 'app.py').read_bytes(), b'base\n')

    def test_concurrent_submission_and_response_loss_reuse_id_after_restart(self):
        body = self.body()
        self.worker.reset_mock()
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.service.feedback_submit(self.first.id, body), range(2)))
        self.worker.assert_called_once()
        next_run = self.service.get_run(results[0]['id'])
        self.assertEqual(next_run.id, results[1]['id'])
        self.publish(b'follow-up\n', next_run)
        restored = Service(Settings(), store=self.store)
        self.assertEqual(restored.feedback_lookup(self.first.id, body['request_id'])['id'], next_run.id)
        self.assertEqual(restored.feedback_submit(self.first.id, body)['id'], next_run.id)
        with self.assertRaises(RequestError) as conflict:
            restored.feedback_submit(self.first.id, {**body, 'prompt': 'Other request'})
        self.assertEqual(conflict.exception.code, 'requestConflict')

    def test_saved_note_and_new_run_are_required_for_apply(self):
        source_patch = self.service.review_patch(self.first.id)
        result = self.service.feedback_submit(self.first.id, self.body())
        next_run = self.publish(b'follow-up\n', self.service.get_run(result['id']))
        self.assertEqual(self.service.feedback_seed(next_run, {'bodies': {'app.py': 'YmFzZQo='}})['app.py'][1], b'first\n')
        review = self.service.review_patch(next_run.id)
        for token, confirmed in ((review['token'], False), (source_patch['token'], True)):
            with self.assertRaises(RequestError):
                self.service.apply_patch(next_run.id, token, confirmed)
        refreshed = self.service.review_patch(next_run.id)
        with self.assertRaises(RequestError):
            self.service.apply_patch(next_run.id, review['token'], True)
        self.assertEqual((self.root / 'app.py').read_bytes(), b'base\n')
        self.assertEqual(self.service.apply_patch(next_run.id, refreshed['token'], True)['state'], 'applied')
        self.assertEqual((self.root / 'app.py').read_bytes(), b'follow-up\n')

    def test_inline_followup_has_its_own_session_input_budget(self):
        from mini_codex_backend.budgets import BudgetError
        self.first.session_id = 'prior-session'
        self.first.budget['session_policy']['max_inputs'] = 1
        self.first.budget['input_keys'] = [self.first.id]
        next_run = self.service.get_run(self.service.feedback_submit(self.first.id, self.body())['id'])
        next_run.budget['session_policy']['max_inputs'] = 1
        self.service.check_budget_history(next_run, [self.first.public()])
        next_run.inline_feedback = None
        with self.assertRaises(BudgetError) as exhausted:
            self.service.check_budget_history(next_run, [self.first.public()])
        self.assertEqual(exhausted.exception.code, 'budgetInputs')

    def test_harness_seeds_only_work_copy_after_measuring_baseline(self):
        from mini_codex_backend.coding import harness
        root = self.home / 'hosted'
        (root / 'files' / 'tests').mkdir(parents=True)
        before, after = b'ANSWER = 0\n', b'ANSWER = 1\n'
        (root / 'files' / 'app.py').write_bytes(before)
        (root / 'files' / 'tests' / 'test_app.py').write_text(
            'import unittest\nfrom app import ANSWER\n'
            'class AppTest(unittest.TestCase):\n'
            '    def test_answer(self): self.assertEqual(ANSWER, 1)\n')
        (root / 'feedback-seed-0').write_bytes(after)
        self.first.snapshot_root = str(root)
        script = root / 'coding-harness.py'
        script.write_text(harness(self.first, {'app.py': (before, after)}))
        subprocess.run([sys.executable, str(script), 'before'], check=True, capture_output=True)
        evidence = json.loads((root / ('before-' + self.first.id + '.json')).read_text())
        self.assertEqual(evidence['before']['exit_code'], 1)
        self.assertEqual((root / 'files' / 'app.py').read_bytes(), before)
        self.assertEqual((root / ('work-' + self.first.id) / 'app.py').read_bytes(), after)

    def test_harness_rejects_seed_target_replaced_by_baseline_test(self):
        from mini_codex_backend.coding import harness
        root = self.home / 'hosted'
        (root / 'files' / 'tests').mkdir(parents=True)
        before, after = b'ANSWER = 0\n', b'ANSWER = 1\n'
        outside = root / 'outside.py'
        outside.write_bytes(before)
        (root / 'files' / 'app.py').write_bytes(before)
        (root / 'files' / 'tests' / 'test_app.py').write_text(
            'from pathlib import Path\n'
            'target = Path("app.py")\n'
            'target.unlink()\n'
            f'target.symlink_to({str(outside)!r})\n'
            'raise AssertionError("synthetic baseline failure")\n')
        (root / 'feedback-seed-0').write_bytes(after)
        self.first.snapshot_root = str(root)
        script = root / 'coding-harness.py'
        script.write_text(harness(self.first, {'app.py': (before, after)}))
        result = subprocess.run([sys.executable, str(script), 'before'], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'candidate path contains a symlink', result.stderr)
        self.assertEqual(outside.read_bytes(), before)

    def test_rollback_and_tampered_anchor_never_launch(self):
        self.worker.reset_mock()
        with self.assertRaises(RequestError):
            self.service.feedback_save(self.first.id, {**self.anchor(self.first), 'line': 900, 'text': 'Invalid'})
        with patch.object(self.store, 'save', side_effect=sqlite3.OperationalError('fixture')):
            with self.assertRaises(sqlite3.OperationalError):
                self.service.feedback_submit(self.first.id, self.body())
        self.worker.assert_not_called()
        self.assertEqual(len(self.service.snapshot(self.cid)['runs']), 1)


if __name__ == '__main__':
    unittest.main()

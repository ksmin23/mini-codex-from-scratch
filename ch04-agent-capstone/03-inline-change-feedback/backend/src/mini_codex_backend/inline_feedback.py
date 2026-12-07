"""Versioned feedback on verified patch bytes, scoped to one conversation."""
import base64
from difflib import SequenceMatcher
from hashlib import sha256
import json
from uuid import UUID, uuid4

from .local_patches import MAX_FILES, MAX_TOTAL, digest, patch_path, patch_text


def reject(code='feedbackInvalid', status=409):
    from .service import RequestError
    raise RequestError(status, code)


def identity(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def checked_changes(source, baseline):
    changes = source['changes']
    if not changes or len(changes) > MAX_FILES:
        reject('feedbackUnavailable')
    result = {}
    for change in changes:
        path = change['path']
        patch_path(path)
        if path in result:
            reject('feedbackUnavailable')
        pair = tuple(base64.b64decode(files[path], validate=True) if path in files else None
                     for files in (baseline, source['bodies']))
        if tuple(map(digest, pair)) != (change['before_sha256'], change['after_sha256']) or pair[0] == pair[1]:
            reject('feedbackUnavailable')
        for value in pair:
            if value is not None:
                patch_text(value)
        result[path] = pair
    if any(sum(len(pair[side] or b'') for pair in result.values()) > MAX_TOTAL for side in (0, 1)):
        reject('feedbackUnavailable')
    return result


def diff_rows(pair):
    old, new = [value.decode('utf-8').splitlines(keepends=True) if value else [] for value in pair]
    if len(old) + len(new) > 8000:
        reject('feedbackUnavailable')
    rows = []
    for group in SequenceMatcher(None, old, new).get_grouped_opcodes():
        if rows:
            rows.append(None)
        for operation, start, end, new_start, new_end in group:
            if operation == 'equal':
                rows.extend({'side': side, 'line': number, 'text': text, 'kind': 'context'}
                            for offset, text in enumerate(old[start:end])
                            for side, number in (('old', start + offset + 1), ('new', new_start + offset + 1)))
            else:
                rows.extend({'side': 'old', 'line': n + 1, 'text': old[n], 'kind': 'remove'}
                            for n in range(start, end))
                rows.extend({'side': 'new', 'line': n + 1, 'text': new[n], 'kind': 'add'}
                            for n in range(new_start, new_end))
    for row in rows:
        if row:
            row['hash'] = digest(row['text'].encode())
    return rows


class InlineFeedback:
    def feedback_source(self, run):
        row = self.store.db.execute('SELECT data FROM patch_sources WHERE run_id=?', (run.id,)).fetchone()
        if not row or run.status != 'completed' or run.coding_state not in ('passed', 'fixture'):
            reject('feedbackUnavailable')
        source = json.loads(row[0])
        if not run.snapshot_id or source['snapshot_id'] != run.snapshot_id:
            reject('feedbackUnavailable')
        return source

    def feedback_seed(self, run, data):
        if not run.inline_feedback:
            return {}
        note = run.inline_feedback
        source_run = self.get_run(note['run_id'])
        source = self.feedback_source(source_run)
        if (source_run.conversation_id != run.conversation_id or source_run.snapshot_id != run.snapshot_id
                or identity([source_run.id, run.snapshot_id, source['changes'], source['diff']]) != note['version']):
            reject('feedbackStale')
        return checked_changes(source, data['bodies'])

    def feedback_target(self, run):
        conversation = self.conversations[run.conversation_id]
        for rid in reversed(conversation['runs']):
            candidate = self.runs[rid]
            if candidate.snapshot_id != run.snapshot_id:
                continue
            if (candidate.status == 'completed' and candidate.coding_state in ('passed', 'fixture')
                    and self.store.db.execute('SELECT 1 FROM patch_sources WHERE run_id=?', (rid,)).fetchone()):
                return candidate
        reject('feedbackUnavailable')

    def feedback_diff(self, run):
        from .snapshot_hosted import snapshot_bytes
        source = self.feedback_source(run)
        baseline = snapshot_bytes(self.store, run.snapshot_id)['bodies']
        version = identity([run.id, run.snapshot_id, source['changes'], source['diff']])
        try:
            files = [{'path': path, 'rows': diff_rows(pair)}
                     for path, pair in checked_changes(source, baseline).items()]
        except (UnicodeError, ValueError):
            reject('feedbackUnavailable')
        if sum(len(file['rows']) for file in files) > 12000:
            reject('feedbackUnavailable')
        return version, files

    def feedback_notes(self, run):
        rows = self.store.db.execute(
            '''SELECT entry.data FROM inline_feedback entry
               JOIN (SELECT id, max(revision) AS revision FROM inline_feedback
                     WHERE conversation_id=? AND snapshot_id=? GROUP BY id) latest
               ON entry.id=latest.id AND entry.revision=latest.revision ORDER BY entry.rowid''',
            (run.conversation_id, run.snapshot_id))
        return [json.loads(row[0]) for row in rows]

    def feedback_view(self, rid):
        with self.changed:
            run = self.get_run(rid)
            version, files = self.feedback_diff(run)
            return {'run_id': rid, 'snapshot_id': run.snapshot_id, 'version': version,
                    'current_run_id': self.feedback_target(run).id,
                    'files': files, 'notes': self.feedback_notes(run)}

    def feedback_save(self, rid, body):
        from .service import now
        with self.changed, self.store.db:
            run = self.get_run(rid)
            view = self.feedback_view(rid)
            if view['current_run_id'] != rid or body.get('version') != view['version']:
                reject('feedbackStale')
            path, side, line = (body.get(key) for key in ('path', 'side', 'line'))
            if type(line) is not int or line < 1 or side not in ('old', 'new'):
                reject()
            row = next((row for file in view['files'] if file['path'] == path for row in file['rows']
                        if row and row['side'] == side and row['line'] == line), None)
            if not row or row['hash'] != body.get('line_hash'):
                reject('feedbackStale')
            note_id = body.get('id')
            previous = next((note for note in view['notes'] if note['id'] == note_id), None)
            if note_id is not None:
                if (not previous or previous['path'] != path or type(body.get('revision')) is not int
                        or previous['revision'] != body['revision']):
                    reject('feedbackStale')
                text, revision = previous['text'], previous['revision'] + 1
            else:
                text, revision = body.get('text'), 1
                if not isinstance(text, str) or not text.strip() or len(text.encode()) > 4000:
                    reject('feedbackInvalid', 400)
                if len(view['notes']) >= 100:
                    reject('feedbackInvalid')
            note = {'id': note_id or str(uuid4()), 'revision': revision, 'run_id': rid, 'version': view['version'],
                    'path': path, 'side': side, 'line': line, 'line_hash': row['hash'],
                    'line_text': row['text'], 'text': text.strip(), 'updated_at': now(),
                    'created_at': previous['created_at'] if previous else now()}
            self.store.db.execute('INSERT INTO inline_feedback VALUES(?,?,?,?,?)',
                                  (note['id'], revision, run.conversation_id, run.snapshot_id, json.dumps(note)))
            return note

    def feedback_prepare(self, cid, reference):
        run = self.get_run(reference['run_id'])
        if run.conversation_id != cid or self.feedback_target(run).id != run.id:
            reject('feedbackStale')
        version, _ = self.feedback_diff(run)
        note = next((note for note in self.feedback_notes(run) if note['id'] == reference['id']), None)
        if (not note or note['revision'] != reference['revision'] or note['run_id'] != run.id
                or note['version'] != version or version != reference['version']):
            reject('feedbackStale')
        return run, note

    def feedback_submit(self, rid, body):
        try:
            key = str(UUID(body['request_id']))
            prompt = body['prompt'].strip()
            note_id = str(UUID(body['id']))
            version, revision = body['version'], body['revision']
            if not prompt or len(prompt.encode()) > 4000 or type(revision) is not int or not isinstance(version, str):
                raise ValueError()
        except (AttributeError, KeyError, TypeError, ValueError):
            reject('feedbackInvalid', 400)
        with self.changed:
            run = self.get_run(rid)
            reference = {'run_id': rid, 'id': note_id, 'revision': revision, 'version': version}
            return self.start(run.conversation_id, prompt, key, options=run.request_options,
                              snapshot_id=run.snapshot_id, coding_task=True, review=run.request_review,
                              feedback_reference=reference)

    def feedback_lookup(self, rid, key):
        with self.changed:
            run = self.get_run(rid)
            for candidate_id in self.conversations[run.conversation_id]['runs']:
                candidate = self.runs[candidate_id]
                if (candidate.request_id == key and candidate.inline_feedback
                        and candidate.inline_feedback['run_id'] == rid):
                    return candidate.public()
            reject('feedbackNotFound', 404)

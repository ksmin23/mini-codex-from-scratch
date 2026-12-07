"""SQLite is the durable boundary: commit before remote work or UI acknowledgement."""
import json
import hashlib
import sqlite3
from pathlib import Path
from uuid import uuid4


class Store:
    def __init__(self, home=None):
        if home is not None:
            directory = Path(home).expanduser()
            directory.mkdir(parents=True, exist_ok=True)
            path = str(directory / 'mini-codex.sqlite3')
        else:
            path = ':memory:'  # Explicitly isolated unit tests; server always supplies a home.
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA busy_timeout=3000')
        version = self.db.execute('PRAGMA user_version').fetchone()[0]
        if version not in (0, 1, 2, 3, 4, 5):
            raise sqlite3.DatabaseError('unsupported schema version')
        try:
            self.db.executescript('''
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id),
              request_id TEXT NOT NULL, session_id TEXT, turn_id TEXT, data TEXT NOT NULL, UNIQUE(conversation_id,request_id), UNIQUE(id,conversation_id));
            CREATE UNIQUE INDEX IF NOT EXISTS remote_turn ON runs(session_id,turn_id) WHERE session_id IS NOT NULL AND turn_id IS NOT NULL;
            CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id),
              run_id TEXT NOT NULL REFERENCES runs(id), sequence INTEGER NOT NULL, submission_key TEXT NOT NULL UNIQUE, data TEXT NOT NULL,
              UNIQUE(conversation_id,sequence), FOREIGN KEY(run_id,conversation_id) REFERENCES runs(id,conversation_id));
            CREATE TABLE IF NOT EXISTS workspace(id INTEGER PRIMARY KEY CHECK(id=1), project_id TEXT REFERENCES projects(id),
              conversation_id TEXT REFERENCES conversations(id));
            INSERT OR IGNORE INTO workspace VALUES(1,NULL,NULL);
            CREATE TABLE IF NOT EXISTS attachments(id TEXT PRIMARY KEY, run_id TEXT REFERENCES runs(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id), data TEXT NOT NULL, content BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS project_workspaces(project_id TEXT PRIMARY KEY REFERENCES projects(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS code_reviews(id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS code_snapshots(id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS local_patches(run_id TEXT PRIMARY KEY REFERENCES runs(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS patch_sources(run_id TEXT PRIMARY KEY REFERENCES runs(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS skill_bundles(hash TEXT PRIMARY KEY, data TEXT NOT NULL, content BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS inline_feedback(
              id TEXT NOT NULL, revision INTEGER NOT NULL,
              conversation_id TEXT NOT NULL REFERENCES conversations(id),
              snapshot_id TEXT NOT NULL REFERENCES code_snapshots(id), data TEXT NOT NULL,
              PRIMARY KEY(id, revision));
            CREATE TABLE IF NOT EXISTS foundation_records(
                id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('goal','intent','summary','delegation','transition','budget')),
                conversation_id TEXT NOT NULL REFERENCES conversations(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS foundation_requests(id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,result TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS foundation_meta(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL);
            INSERT OR IGNORE INTO foundation_meta VALUES(1,0);
            PRAGMA user_version=5;
            COMMIT;
            ''')
        except sqlite3.Error:
            self.db.rollback();self.db.close();raise

    def load(self):
        try:
            conversations = {r['id']: json.loads(r['data']) for r in self.db.execute('SELECT * FROM conversations')}
            runs = {r['id']: json.loads(r['data']) for r in self.db.execute('SELECT * FROM runs')}
            for cid, c in conversations.items():
                if c['id'] != cid or not isinstance(c['runs'], list) or not {'project_id','title','updated_at','revision'} <= c.keys():
                    raise ValueError()
            for rid, row in runs.items():
                if row['id'] != rid or rid not in conversations[row['conversation_id']]['runs']:
                    raise ValueError()
            return conversations, runs
        except (ValueError, KeyError, TypeError):
            raise sqlite3.DatabaseError('invalid stored state') from None

    def save(self, conversation, run=None, message=None, attachment_ids=None, skill_bundle=None):
        with self.db:
            if skill_bundle:
                existing=self.db.execute('SELECT data,content FROM skill_bundles WHERE hash=?',(skill_bundle['bundle_hash'],)).fetchone()
                if existing and (json.loads(existing[0])['zip_sha256']!=skill_bundle['zip_sha256'] or existing[1]!=skill_bundle['bytes']):raise sqlite3.IntegrityError('Skill archive mismatch')
                self.db.execute('INSERT OR IGNORE INTO skill_bundles VALUES(?,?,?)',(skill_bundle['bundle_hash'],json.dumps({k:v for k,v in skill_bundle.items() if k!='bytes'}),skill_bundle['bytes']))
            self._save(conversation, run, message)
            for aid in attachment_ids or []:
                updated=self.db.execute('UPDATE attachments SET run_id=? WHERE id=? AND run_id IS NULL',(run['id'],aid))
                if updated.rowcount!=1:raise sqlite3.IntegrityError('attachment already used')

    def _save(self, conversation, run=None, message=None):
        self.db.execute('INSERT INTO conversations VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                        (conversation['id'], conversation['project_id'], json.dumps(conversation)))
        if run:
            self.db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET session_id=excluded.session_id,turn_id=excluded.turn_id,data=excluded.data',
                            (run['id'], run['conversation_id'], run['request_id'], run['session_id'], run['turn_id'], json.dumps(run)))
            # Actual refs and delivery are independent of incorporation evidence.
            rows = self.messages(run['conversation_id'], run['id'])
            for row in rows:
                if row['intent'] == 'initial':
                    row.update(actual_run_id=run['id'] if run['submission_state'] == 'submitted' else None, actual_session_id=run['session_id'], actual_turn_id=run['turn_id'],
                               delivery_state=run['submission_state'], delivery_checked_at=run['last_checked_at'])
                    self.db.execute('UPDATE messages SET data=? WHERE id=?', (json.dumps(row), row['id']))
        if message:
            self._message(message)

    def _message(self, message):
        self.db.execute('INSERT INTO messages VALUES(?,?,?,?,?,?)',
                        (message['id'], message['conversation_id'], message['run_id'], message['sequence'],
                         message['submission_key'], json.dumps(message)))

    def add_message(self, message):
        """Insert an immutable logical message before dispatch."""
        with self.db:
            self._message(message)

    def update_message(self, conversation, message, run=None):
        # Message state, revision and optional raced Turn mapping commit atomically.
        with self.db:
            self._save(conversation, run)
            self.db.execute('UPDATE messages SET data=? WHERE id=?', (json.dumps(message), message['id']))

    def messages(self, cid, rid=None):
        query = 'SELECT data FROM messages WHERE conversation_id=?' + (' AND run_id=?' if rid else '') + ' ORDER BY sequence'
        return [json.loads(r[0]) for r in self.db.execute(query, (cid, rid) if rid else (cid,))]

    def project(self, name, link=None):
        project = {'id': str(uuid4()), 'name': name}
        with self.db:
            self.db.execute('INSERT INTO projects VALUES(?,?)', tuple(project.values()))
            if link:self.db.execute('INSERT INTO project_workspaces VALUES(?,?)',(project['id'],json.dumps({'revision':1,'connection':link})))
        return project

    def projects(self):
        return [dict(r) for r in self.db.execute('SELECT * FROM projects ORDER BY rowid')]

    def selection(self):
        return dict(self.db.execute('SELECT project_id,conversation_id FROM workspace WHERE id=1').fetchone())

    def select(self, project_id, conversation_id):
        with self.db:
            self.db.execute('UPDATE workspace SET project_id=?,conversation_id=? WHERE id=1', (project_id,conversation_id))

    def close(self):
        self.db.close()

    def stage_attachment(self,row):
        with self.db:self.db.execute('INSERT INTO attachments VALUES(?,NULL,?)',(row['id'],json.dumps(row)))

    def attachment(self,aid):
        row=self.db.execute('SELECT run_id,data FROM attachments WHERE id=?',(aid,)).fetchone()
        return {**json.loads(row['data']),'run_id':row['run_id']} if row else None

    def remove_attachment(self,aid):
        with self.db:self.db.execute('DELETE FROM attachments WHERE id=? AND run_id IS NULL',(aid,))

    def cache_artifact(self,meta,data):
        old=self.artifact(meta['id'])
        if old and old[0]!=meta:raise sqlite3.IntegrityError('immutable artifact metadata changed')
        with self.db:self.db.execute('INSERT INTO artifacts VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET content=excluded.content',
            (meta['id'],meta['run_id'],json.dumps(meta),data))

    def artifact(self,aid):
        row=self.db.execute('SELECT data,content FROM artifacts WHERE id=?',(aid,)).fetchone()
        return (json.loads(row['data']),bytes(row['content'])) if row else None

    def artifacts_for_run(self,rid):
        return [json.loads(row['data']) for row in self.db.execute('SELECT data FROM artifacts WHERE run_id=? ORDER BY rowid',(rid,))]

    def skill_bundle(self,key):
        row=self.db.execute('SELECT data,content FROM skill_bundles WHERE hash=?',(key,)).fetchone()
        if not row:raise sqlite3.DatabaseError('missing Skill bundle')
        data=json.loads(row[0])
        manifest=json.dumps(data['manifest'],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
        if hashlib.sha256(row[1]).hexdigest()!=data['zip_sha256'] or hashlib.sha256(manifest).hexdigest()!=key:raise sqlite3.DatabaseError('corrupt Skill bundle')
        return {**data,'bytes':row[1]}

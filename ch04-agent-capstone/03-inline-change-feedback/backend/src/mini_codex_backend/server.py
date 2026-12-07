"""Run from the repository root; HTTP snapshots and SSE share one in-memory service."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import sys
import sqlite3
from threading import Thread
from uuid import UUID

# Keep the README's direct-file invocation working, without duplicating modules.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mini_codex_backend.config import Settings, ConfigError, load_settings, api_key
from mini_codex_backend.options import capabilities
from mini_codex_backend.storage import Store
from mini_codex_backend.foundation import FoundationError, FakeAdapter
from mini_codex_backend.skills import available as available_skills
from mini_codex_backend.service import Service, RequestError

ORIGINS = {'http://127.0.0.1:1420', 'tauri://localhost', 'http://tauri.localhost', 'https://tauri.localhost'}


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def permitted(self):
        return self.headers.get('Host') == '127.0.0.1:8765' and self.headers.get('Origin') in ORIGINS | {None}

    def reply_headers(self, status):
        self.send_response(status)
        origin = self.headers.get('Origin')
        if origin in ORIGINS:
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type, Last-Event-ID')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Cache-Control', 'no-store')

    def reply(self, status, body):
        data = b'' if status == 204 else json.dumps(body, ensure_ascii=False).encode()
        self.reply_headers(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.reply(204 if self.permitted() else 403, {})

    def do_GET(self):
        self.handle_request('GET')

    def do_POST(self):
        self.handle_request('POST')

    def body(self,limit=32000):
        if self.headers.get_content_type() != 'application/json':
            raise RequestError(415, 'invalidInput')
        try:
            n = int(self.headers.get('Content-Length', 0))
            if not 0 < n <= limit:
                raise RequestError(413, 'invalidInput')
            value = json.loads(self.rfile.read(n))
            if not isinstance(value, dict):
                raise ValueError()
            return value
        except (ValueError, UnicodeError):
            raise RequestError(400, 'invalidInput') from None

    def handle_request(self, method):
        try:
            if not self.permitted():
                raise RequestError(403, 'accessDenied')
            if method == 'GET' and self.path == '/api/health':
                self.reply(503 if self.server.config_error else 200, {
                    'mode': self.server.mode, 'settings': self.server.service.settings.public(),
                    'error': self.server.config_error,
                    'skills':available_skills(self.server.service.settings),
                    'capabilities': capabilities(self.server.service.settings.model),
                    'workspace_fixture_picker':bool(getattr(self.server.service,'workspace_fixture_root',None))})
                return
            if self.server.config_error:
                raise RequestError(503, 'configInvalid')
            service = self.server.service
            if method == 'GET' and self.path == '/api/workspace':
                self.reply(200, service.workspace())
                return
            if method == 'POST':
                body = self.body(262144 if self.path=='/api/attachments' or self.path.endswith('/snapshots') else 32000)
                if self.path == '/api/attachments':
                    self.reply(201,service.stage_attachment(body.get('name'),body.get('text')))
                    return
                if self.path == '/api/projects':
                    self.reply(201, service.project(body.get('name'),body.get('folder')))
                    return
                if self.path == '/api/selection':
                    self.reply(200, service.select(body.get('project_id'), body.get('conversation_id')))
                    return
                if self.path == '/api/conversations':
                    self.reply(201, service.create(body.get('project_id')))
                    return
            match=re.fullmatch(r'/api/conversations/([\w-]+)/goals',self.path)
            if match:
                self.reply(200 if method=='GET' else 201,service.goal_snapshot(match[1]) if method=='GET' else service.goal_create(match[1],body));return
            match=re.fullmatch(r'/api/goals/([\w-]+)(/actions)?',self.path)
            if match:
                if method=='GET' and not match[2]:
                    with service.changed:self.reply(200,service.goal(match[1]))
                elif method=='POST' and match[2]:
                    if body.get('action') == 'fixture_auto_allow':
                        service.allow_fixture_followup(match[1], body)
                        self.reply(200, service.goal(match[1]))
                    else:
                        self.reply(200, service.goal_action(match[1],body))
                else:raise RequestError(405,'invalidInput')
                return
            match=re.fullmatch(r'/api/conversations/([\w-]+)/foundation',self.path)
            if match:
                # Fail closed independently of UI visibility, including read access in live mode.
                if self.server.mode!='fixture':raise RequestError(403,'accessDenied')
                with service.changed:
                    if method=='GET':self.reply(200,service.foundation.snapshot(match[1]))
                    else:
                        from mini_codex_backend.foundation_fixture import command
                        self.reply(200,command(service,match[1],body))
                return
            if method=='GET' and self.path=='/api/workspace/fixture-folder':
                root=getattr(service,'workspace_fixture_root',None)
                if not root:raise RequestError(409,'workspaceUnsupported')
                self.reply(200,{'path':root});return
            match=re.fullmatch(r'/api/projects/([\w-]+)/(folder|review|snapshots|execution)',self.path)
            if match:
                pid,action=match.groups()
                if method=='POST' and action=='execution':
                    self.reply(200,service.choose_execution(pid,body.get('environment')));return
                if method=='POST' and action=='folder':
                    self.reply(200,service.folder_change(pid,body.get('path'),body.get('revision')));return
                if method=='POST' and action=='review':
                    self.reply(201,service.folder_review(pid));return
                if method=='POST' and action=='snapshots':
                    self.reply(201,service.confirm_snapshot(pid,body.get('review_id'),body.get('paths'),body.get('request_id')));return
                if method=='GET' and action=='snapshots':
                    with service.changed:
                        service.check_project(pid)
                        rows=[json.loads(r[0])for r in service.store.db.execute('SELECT data FROM code_snapshots WHERE project_id=? ORDER BY rowid',(pid,))]
                    self.reply(200,[{k:v for k,v in row.items() if k!='bodies'}for row in rows]);return
            match = re.fullmatch(r'/api/conversations/([\w-]+)(/runs|/events|/steering|/mcp|/skills)?', self.path)
            if match:
                cid, suffix = match.groups()
                if method=='POST' and suffix=='/skills':
                    self.reply(200,service.skill_selection(cid,body.get('skill_id'),body.get('bundle_hash'),body.get('revision')));return
                if method=='POST' and suffix=='/mcp':
                    self.reply(200,service.mcp_selection(cid,body.get('ids')));return
                if method == 'GET' and not suffix:
                    self.reply(200, service.snapshot(cid))
                    return
                if method == 'GET' and suffix == '/events':
                    self.events(cid)
                    return
                if method == 'POST' and suffix == '/steering':
                    try:
                        key = str(UUID(body.get('submission_key', '')))
                    except (ValueError, TypeError, AttributeError):
                        raise RequestError(400, 'invalidInput') from None
                    self.reply(202, service.steer(cid, body.get('run_id'), body.get('text'), key,
                                                body.get('session_id'), body.get('turn_id')))
                    return
                if method == 'POST' and suffix == '/runs':
                    prompt = body.get('prompt')
                    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4000:
                        raise RequestError(400, 'invalidInput')
                    try:
                        request_id = str(UUID(body.get('request_id', '')))
                    except (ValueError, TypeError, AttributeError):
                        raise RequestError(400, 'invalidInput') from None
                    if 'options' in body and not isinstance(body['options'], dict):
                        raise RequestError(400, 'invalidOptions')
                    self.reply(202, service.start(cid, prompt.strip(), request_id, body.get('options'),body.get('attachment_ids'),body.get('snapshot_id'),body.get('coding_task',False),body.get('review'),body.get('local_tools',False),body.get('mcp_ids'),body.get('skill'),body.get('delegate',False)))
                    return
            match = re.fullmatch(r'/api/runs/([\w-]+)/feedback(?:/(submit|requests/([\w-]+)))?', self.path)
            if match:
                rid, action, key = match.groups()
                if method == 'GET':
                    if not action or key:
                        self.reply(200, service.feedback_lookup(rid, key) if key else service.feedback_view(rid))
                        return
                elif not action or action == 'submit':
                    self.reply(202 if action else 200,
                               service.feedback_submit(rid, body) if action else service.feedback_save(rid, body))
                    return
                raise RequestError(405, 'invalidInput')
            match=re.fullmatch(r'/api/runs/([\w-]+)/delegation/continue',self.path)
            if method=='POST' and match:
                self.reply(202,service.continue_delegation(match[1],body.get('revision')));return
            match=re.fullmatch(r'/api/runs/([\w-]+)/skills/resume',self.path)
            if method=='POST' and match:
                self.reply(202,service.resume_skill(match[1]));return
            match=re.fullmatch(r'/api/attachments/([\w-]+)/remove',self.path)
            if method=='POST' and match:
                self.reply(200,service.remove_attachment(match[1]));return
            if method=='GET' and self.path=='/api/examples/meeting-notes':
                from mini_codex_backend.documents import MEMO
                self.reply(200,{'name':'meeting-notes.txt','text':MEMO});return
            if method=='GET' and self.path=='/api/examples/sales':
                from mini_codex_backend.csv_data import SALES
                self.reply(200,{'name':'sales.csv','text':SALES});return
            match=re.fullmatch(r'/api/runs/([\w-]+)/local-actions/([\w-]+)/decision',self.path)
            if method=='POST' and match:
                self.reply(202,service.decide_local(match[1],match[2],body.get('decision'),body.get('revision')));return
            match=re.fullmatch(r'/api/runs/([\w-]+)/patch(?:/(review|apply|restore|stop))?',self.path)
            if match:
                rid,action=match.groups()
                if method=='GET' and action is None:self.reply(200,service.patch_status(rid));return
                if method=='POST' and action:
                    if action=='review':result=service.review_patch(rid)
                    elif action=='stop':result=service.stop_patch(rid)
                    else:result=service.apply_patch(rid,body.get('token'),body.get('confirmed'),restore=action=='restore')
                    self.reply(200,result);return
            match=re.fullmatch(r'/api/runs/([\w-]+)/approval/recheck',self.path)
            if method=='POST' and match:
                self.reply(202,service.refresh_approval(match[1]));return
            match=re.fullmatch(r'/api/runs/([\w-]+)/snapshot/verify',self.path)
            if method=='POST' and match:
                self.reply(202,service.refresh_snapshot(match[1]));return
            match=re.fullmatch(r'/api/runs/([\w-]+)/snapshot/resume',self.path)
            if method=='POST' and match:
                self.reply(202,service.resume_snapshot(match[1]));return
            match=re.fullmatch(r'/api/runs/([\w-]+)/progress/refresh',self.path)
            if method=='POST' and match:
                self.reply(202,service.refresh_progress(match[1]));return
            match=re.fullmatch(r'/api/runs/([\w-]+)/artifacts/refresh',self.path)
            if method=='POST' and match:
                self.reply(202,service.refresh_artifacts(match[1]));return
            match=re.fullmatch(r'/api/runs/([\w-]+)/artifacts/([\w-]+)(/download)?',self.path)
            if method=='GET' and match:
                meta,data=service.document_content(match[1],match[2])
                if match[3]:
                    self.reply_headers(200)
                    self.send_header('Content-Type',('text/csv' if meta['name'].endswith('.csv') else 'text/markdown')+'; charset=utf-8')
                    self.send_header('Content-Disposition','attachment; filename="'+meta['name']+'"')
                    self.send_header('Content-Length',str(len(data)))
                    self.end_headers();self.wfile.write(data)
                else:
                    from mini_codex_backend.csv_data import preview
                    self.reply(200,{'artifact':meta,'text':data.decode('utf-8'),'table':preview(data.decode('utf-8')) if meta['name'].endswith('.csv') else None})
                return
            match = re.fullmatch(r'/api/runs/([\w-]+)(/cancel|/recheck)?', self.path)
            if match:
                rid, suffix = match.groups()
                if method=='POST' and suffix=='/mcp':
                    self.reply(200,service.mcp_selection(cid,body.get('ids')));return
                if method == 'GET' and not suffix:
                    with service.changed:
                        self.reply(200, service.get_run(rid).public())
                    return
                if method == 'POST' and suffix == '/recheck':
                    self.reply(200, service.recheck(rid))
                    return
                if method == 'POST' and suffix == '/cancel':
                    self.reply(200, service.cancel(rid))
                    return
            raise RequestError(404, 'notFound')
        except sqlite3.Error:
            self.close_connection = True
            self.reply(503, {'error': 'storageFailed'})
        except FoundationError as exc:
            self.close_connection=True
            self.reply(409,{'error':exc.code})
        except RequestError as exc:
            # Never keep a connection with an unread rejected POST body alive.
            self.close_connection = True
            self.reply(exc.status, {'error': exc.code})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def events(self, cid):
        service = self.server.service
        service.snapshot(cid)
        self.reply_headers(200)
        self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        self.send_header('Connection', 'close')
        self.end_headers()
        revision = -1
        storage_error = False
        self.close_connection = True
        try:
            while True:
                with service.changed:
                    snap = service.snapshot(cid)
                    if snap['revision'] == revision:
                        service.changed.wait(10)
                        snap = service.snapshot(cid)
                if snap['revision'] != revision or snap.get('storage_error', False) != storage_error:
                    revision = snap['revision']
                    storage_error = snap.get('storage_error', False)
                    data = f'id: {revision}\ndata: {json.dumps(snap, ensure_ascii=False)}\n\n'
                else:
                    data = ': heartbeat\n\n'
                self.wfile.write(data.encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', action='store_true')
    parser.add_argument('--goal-auto-fixture', action='store_true', help='Enable synthetic G2 dispatcher and controls')
    parser.add_argument('--model')
    parser.add_argument('--workspace-fixture-root',type=Path,help='Fixture only: explicit synthetic browser picker directory')
    parser.add_argument('--request-timeout-seconds', type=float)
    parser.add_argument('--reasoning-effort')
    parser.add_argument('--service-tier')
    parser.add_argument('--sqlite-home')
    parser.add_argument('--config', type=Path, default=Path.home() / '.mini-codex/config.toml')
    args = parser.parse_args()
    if args.goal_auto_fixture and not args.fixture:parser.error('--goal-auto-fixture requires --fixture')
    if args.workspace_fixture_root and not args.fixture:parser.error('--workspace-fixture-root requires --fixture')
    error, runner, settings = None, None, Settings()
    try:
        settings = load_settings(args.config, args.model, args.request_timeout_seconds,
                                 effort=args.reasoning_effort, tier=args.service_tier, sqlite_home=args.sqlite_home)
        if not args.fixture:
            key = api_key()
            if not key:
                raise ConfigError('OPENAI_API_KEY: no backend credential available')
            from mini_codex_backend.agents import Agents
            runner = Agents(key, settings)
    except ConfigError as exc:
        error = str(exc)
    try:
        store = Store(settings.sqlite_home) if error is None else Store()
        service = Service(settings, runner, store)
    except (OSError, sqlite3.Error):
        error = 'sqlite_home: cannot open writable SQLite storage (directory, permissions, schema or database). Check the configured path.'
        service = Service(settings, runner, Store())
    with ThreadingHTTPServer(('127.0.0.1', 8765), Handler) as server:
        service.workspace_fixture_root=str(args.workspace_fixture_root.resolve()) if args.workspace_fixture_root else None
        service.goal_auto_fixture=args.goal_auto_fixture and not error
        service.foundation_adapter=FakeAdapter()
        server.service = service
        server.daemon_threads = True
        server.config_error = error
        server.mode = 'fixture' if args.fixture else 'agents'
        if not error:
            server.service.restore()
            server.service.start_budget_watch()
            def reconcile_pending():
                import time
                while True:
                    time.sleep(3)
                    with server.service.changed:
                        ids = [r.id for r in server.service.runs.values()
                               if r.session_id and (r.status in {'unknown', 'waiting_action', 'running', 'cancelling'} and r.recovery_state != 'current' or server.service.unsettled_steering(r))
                               or r.delegation and r.delegation.get('role')=='parent' and r.cancel_requested and r.status=='cancelling']
                    for rid in ids:
                        server.service.recheck(rid)
            Thread(target=reconcile_pending, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.service.budget_stop.set()


if __name__ == '__main__':
    main()

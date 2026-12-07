"""Serialized durable state shared by workers and HTTP/SSE observers."""
from dataclasses import dataclass, field
from copy import deepcopy
from pathlib import Path
from threading import Condition, Event, Thread
from uuid import uuid4
from datetime import datetime, timezone
import sqlite3
from .goals import Goals
from .goal_reservation import GoalReservations
from .delegation import Delegation,role as delegation_role
from .storage import Store
from .skills import Skills
from .mcp import MCP,select as select_mcp
from .options import capabilities, validate_options
from .steering import Steering
from .documents import Documents
from .progress import Progress
from .workspaces import Workspaces,connection
from .snapshot_hosted import SnapshotService,REPORT
from .approval import ApprovalService, state as approval_state
from .local_patches import LocalPatches
from .inline_feedback import InlineFeedback
from .local_tools import LocalTools
from .budgets import Budgets,new_budget
from .csv_data import CSV_OUTPUT
from .documents import OUTPUT

TERMINAL = {'completed', 'failed', 'cancelled'}
ACTIVE = {'queued', 'running', 'cancelling', 'unknown', 'waiting_action'}

def now():
    return datetime.now(timezone.utc).isoformat()
ANSWER = (Path(__file__).resolve().parents[3] / "examples/markdown/answer.md").read_text(encoding="utf-8")


class RequestError(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


@dataclass
class Run:
    id: str
    conversation_id: str
    request_id: str
    prompt: str
    settings: dict
    text: str = ''
    status: str = 'queued'
    error: str | None = None
    session_id: str | None = None
    turn_id: str | None = None
    confirmed_settings: dict | None = None
    settings_status: str = 'unconfirmed'
    cancel_requested: bool = False
    request_options: dict | None = None
    source: str = 'manual'
    sequence: int = 0
    submission_state: str = 'prepared'
    last_confirmed_status: str | None = None
    last_checked_at: str | None = None
    recovery_state: str = 'current'
    baseline_turn_ids: list = field(default_factory=list)
    environment_id: str | None = None
    artifacts: list = field(default_factory=list)
    events: list = field(default_factory=list)
    progress_state: str = 'not_observed'
    progress_truncated: bool = False
    activity_usage: dict | None = None
    expected_artifact_path: str = OUTPUT
    request_review: str | None = None
    approval_requested: str | None = None
    approval_confirmed: str | None = None
    attachments: list = field(default_factory=list)
    environment_type: str = 'none'
    previous_session_id: str | None = None
    artifact_state: str = 'not_requested'
    artifact_error: str | None = None
    attachment_upload_state: str = 'not_needed'
    snapshot_id: str | None = None
    snapshot_binding: dict | None = None
    snapshot_transfer: str = 'not_requested'
    snapshot_uploaded: int = 0
    snapshot_verification: str = 'not_requested'
    snapshot_report: dict | None = None
    snapshot_root: str | None = None
    environment_previous_id: str | None = None
    approval_evidence: dict | None = None
    approval_check: dict | None = None
    approval_generation: int = 0
    approval_state: str = 'unknown'
    approval_reason: str | None = None
    budget: dict | None = None
    mcp_selection: list = field(default_factory=list)
    mcp: dict | None = None
    goal_id: str | None = None
    goal_step_id: str | None = None
    goal_output: dict | None = None
    delegation: dict | None = None
    skill: dict | None = None
    skill_request: dict | None = None
    skill_state: str = 'not_requested'
    skill_operation: str | None = None
    skill_checked_at: str | None = None
    skill_read: dict | None = None
    local_tools: bool = False
    local_actions: list = field(default_factory=list)
    coding_task: bool | None = False
    coding_state: str = 'not_requested'
    coding_report: dict | None = None
    inline_feedback: dict | None = None
    stop: Event = field(default_factory=Event, repr=False)

    def public(self):
        row={k: v for k, v in vars(self).items() if k != 'stop'}
        row['approval_state'],row['approval_reason']=approval_state(row)
        return row


class Service(Goals, GoalReservations, Delegation, Skills, MCP, Budgets, LocalTools, LocalPatches, InlineFeedback, ApprovalService, SnapshotService, Steering, Documents, Progress, Workspaces):
    def __init__(self, settings, runner=None, store=None):
        self.settings = settings
        self.runner = runner
        self.changed = Condition()
        self.store = store or Store()
        self.conversations, rows = self.store.load()
        try:
            self.runs = {rid: Run(**({'coding_task':None,**row})) for rid, row in rows.items()}
        except (TypeError, ValueError):
            raise sqlite3.DatabaseError('invalid stored run') from None
        for run in self.runs.values():
            if run.cancel_requested:
                run.stop.set()
        self.reconciling = set()
        self.delegation_workers = set()
        from .foundation import Foundation
        self.foundation = Foundation(self.store, self.changed)
        self.storage_error = False
        self.init_patches()
        self.local_watching=set()
        self.init_local_tools()
        self.init_budgets()
        self.artifact_fetching = set()
        self.progress_fetching = set()
        # A process restart interrupts an outstanding read; historical confirmation survives.
        for run in self.runs.values():
            if run.approval_generation>(run.approval_check or {}).get('generation',0):
                from .approval import ApprovalToken
                self.finish_approval(run,ApprovalToken(run.id,run.approval_generation,run.session_id),reason='approvalLookupFailed')

    def create(self, project_id=None):
        with self.changed:
            self.check_project(project_id)
            cid = str(uuid4())
            c = {'id': cid, 'project_id': project_id, 'title': '', 'updated_at': now(), 'revision': 0, 'runs': []}
            self.store.save(c)
            self.conversations[cid] = c
            return self.snapshot(cid)

    def check_project(self, pid):
        if pid is not None and not isinstance(pid, str):
            raise RequestError(400, 'invalidSelection')
        if pid is not None and pid not in {p['id'] for p in self.store.projects()}:
            raise RequestError(404, 'projectMissing')

    def project(self, name, folder=None):
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
            raise RequestError(400, 'invalidProject')
        with self.changed:
            link=connection(folder) if folder is not None else None
            return self.project_info(self.store.project(name.strip(),link))

    def workspace(self):
        with self.changed:
            return {'projects': [self.project_info(p)for p in self.store.projects()], 'selection': self.store.selection(),
                    'conversations': sorted([{k:v for k,v in c.items() if k != 'runs'}
                                             for c in self.conversations.values() if not c.get('internal_parent_run_id')], key=lambda c:c['updated_at'], reverse=True)}

    def select(self, pid, cid):
        with self.changed:
            self.check_project(pid)
            if cid is not None:
                if not isinstance(cid, str):
                    raise RequestError(400, 'invalidSelection')
                self.snapshot(cid)
                if self.conversations[cid].get('internal_parent_run_id') or self.conversations[cid]['project_id'] != pid:
                    raise RequestError(400, 'invalidSelection')
            self.store.select(pid, cid)
            return self.store.selection()

    def snapshot(self, cid):
        with self.changed:
            if cid not in self.conversations:
                raise RequestError(404, 'conversationMissing')
            c = self.conversations[cid]
            return {**c, 'runs': [self.runs[rid].public() for rid in c['runs']],
                    'messages': self.store.messages(cid), 'storage_error': self.storage_error}

    def update(self, run, **values):
        with self.changed:
            if not self.goal_namespace(run):raise RequestError(403,'accessDenied')
            if delegation_role(run)=='child' and len(values.get('text',run.text).encode())>65536:
                values.update(text=run.text,error='delegationResult',cancel_requested=True,delegation={**run.delegation,'result_oversized':True})
                run.stop.set()
            if run.coding_task and run.coding_state=='pending' and values.get('status') in ('failed','cancelled'):
                values.setdefault('coding_state','cancelled' if values['status']=='cancelled' else 'unavailable')
            if values.get('status',run.status) in ('failed','cancelled') and run.environment_type=='openai_hosted':
                values.setdefault('artifact_state','not_requested')
                values.setdefault('artifact_error',None)
            if values.get('status') in TERMINAL and run.cancel_requested and self.unsettled_steering(run):
                values = {**values, 'last_confirmed_status': values['status'], 'status': 'unknown', 'error': 'steerCancelUnknown'}
            row = {**run.public(), **values}
            evidence=row.get('approval_evidence')
            if evidence and evidence.get('run_id')==run.id and evidence.get('session_id')==row.get('session_id') and not evidence.get('turn_id') and row.get('turn_id'):
                values['approval_evidence']={**evidence,'turn_id':row['turn_id']}
                row['approval_evidence']=values['approval_evidence']
            c = {**self.conversations[run.conversation_id]}
            c['revision'] += 1
            c['updated_at'] = now()
            try:
                self.store.save(c, row)
            except sqlite3.Error:
                self.storage_error = True
                self.changed.notify_all()
                raise
            self.storage_error = False
            for k, v in values.items():
                setattr(run, k, v)
            self.conversations[c['id']] = c
            self.changed.notify_all()
            self.delegation_parent_changed(run)
            self.goal_observe(run)

    def restore(self):
        self.restore_goals()
        for root in list(self.runs.values()):
            if delegation_role(root)=='parent':
                child=self.runs[root.delegation['child_run_id']]
                if child.status in TERMINAL:self.delegation_observe(root,child,root.delegation['child_intent_id'])
                self.delegation_parent_changed(child)
        for run in list(self.runs.values()):
            if self.goal_namespace(run):self.enforce_budget(run)
        self.restore_steering()
        # Never replay input on startup. Only query existing remote references.
        for run in list(self.runs.values()):
            if not self.goal_namespace(run) or run.status not in ACTIVE:
                continue
            if delegation_role(run):
                self.update(run,status='unknown',error='delegationUnknown',recovery_state='pending')
                continue
            if run.local_tools and run.local_actions:
                self.update(run,status='waiting_action',error=None,recovery_state='confirmed')
                self.watch_local(run)
                continue
            if not self.runner:
                for item in list(run.events):
                    if item.get('status') in ('in_progress','queued','waiting'):
                        self.record_item(run,{**item,'id':item['item_id'],'type':item['kind'],'status':'incomplete'},'fixture')
                if run.source == 'fixture_auto_continue' and run.submission_state != 'prepared':
                    self.update(run, status='unknown', error='remoteUnknown', recovery_state='pending')
                else:
                    self.update(run, status='failed', error='fixtureInterrupted', recovery_state='interrupted')
            elif run.skill and run.submission_state=='prepared':
                self.update(run,status='unknown',error='skillResumeRequired',recovery_state='pending')
                self.recheck(run.id)
            elif run.snapshot_id and run.snapshot_transfer!='prepared' and run.submission_state=='prepared':
                self.update(run,status='unknown',error='snapshotResumeRequired',recovery_state='pending')
                self.recheck(run.id)
            elif run.submission_state == 'prepared':
                self.update(run, status='failed', error='notSubmitted', recovery_state='not_submitted')
            else:
                self.update(run, status='unknown', error='remoteUnknown', recovery_state='pending')
                self.recheck(run.id)

        for run in list(self.runs.values()):
            if delegation_role(run)=='parent' and run.status in ACTIVE:self.recheck(run.id)
        self.restore_documents()
        if self.runner:
            for run in list(self.runs.values()):
                if run.status=='completed' and run.coding_task and run.coding_state=='pending':self.refresh_snapshot(run.id)
        # A crash during a read-only history refresh must not leave the UI busy forever.
        if self.runner:
            for run in list(self.runs.values()):
                if run.status in TERMINAL and run.progress_state=='refreshing' and run.session_id and run.turn_id:
                    self.refresh_progress(run.id)

    def recheck(self, rid):
        with self.changed:
            run = self.get_run(rid)
            if (run.status not in ACTIVE and not self.unsettled_steering(run)) or rid in self.reconciling or not self.runner and delegation_role(run)!='parent':
                return run.public()
            self.reconciling.add(rid)
        Thread(target=self._recheck, args=(run,), daemon=True).start()
        return run.public()

    def _recheck(self, run):
        try:
            if delegation_role(run)=='parent':
                self.recheck_delegation(run);return
            # The live worker owns output text. Steering lookup must not overwrite
            # streamed text with an older persisted assistant item snapshot.
            if run.recovery_state == 'current' and run.status not in {'unknown','waiting_action','cancelling'}:
                self.runner.reconcile_steering(self,run)
            else:
                self.runner.reconcile(self, run)
        except sqlite3.Error:
            pass  # Last committed state stays authoritative; HTTP writes report storageFailed.
        except Exception:
            # A lookup failure proves neither input failure nor run completion.
            # Keep saved state and retry only queries; provider exceptions may contain secrets.
            pass
        finally:
            with self.changed:
                self.reconciling.discard(run.id)

    def requested_settings(self, options):
        settings = {k:v for k,v in self.settings.public().items() if k not in ('sqlite_home','mcp_servers')}
        if options is None:
            return settings
        if not isinstance(options, dict) or set(options) - {'model', 'model_reasoning_effort', 'service_tier'}:
            raise RequestError(400, 'invalidOptions')
        settings.update(options)
        try:
            validate_options(settings['model'], settings['model_reasoning_effort'], settings['service_tier'])
        except ValueError:
            raise RequestError(400, 'invalidOptions') from None
        if settings['model'] not in capabilities(self.settings.model):
            raise RequestError(400, 'invalidOptions')
        return settings

    def start(self, cid, prompt, request_id, options=None, attachment_ids=None, snapshot_id=None, coding_task=False, review=None, local_tools=False, mcp_ids=None, skill=None, delegate=False, feedback_reference=None):
        with self.changed:
            self.snapshot(cid)
            c = self.conversations[cid]
            self.goal_block_general(cid)
            if review not in (None,'auto_review','none'):raise RequestError(400,'invalidReview')
            if type(local_tools)is not bool or local_tools and (not snapshot_id or coding_task):raise RequestError(400,'localNeedsSnapshot')
            ids = self.attachment_ids(attachment_ids)
            mcp_ids=[] if mcp_ids is None else mcp_ids
            if not isinstance(mcp_ids,list):raise RequestError(400,'mcpInvalidSelection')
            for rid in c['runs']:
                old = self.runs[rid]
                if old.request_id == request_id:
                    old_reference = ({k: old.inline_feedback[k] for k in ('run_id', 'id', 'revision', 'version')}
                                     if old.inline_feedback else None)
                    if old_reference != feedback_reference:
                        raise RequestError(409, 'requestConflict')
                    if (delegation_role(old)=='parent') != delegate or old.skill_request != skill or old.mcp_selection != mcp_ids or old.local_tools != local_tools or old.request_review != review or old.prompt != prompt or old.request_options != options or old.snapshot_id != snapshot_id or old.coding_task != coding_task or [a['id'] for a in old.attachments] != ids:
                        raise RequestError(409, 'requestConflict')
                    return old.public()
            self.validate_delegation(c,delegate,mcp_ids,skill,ids,snapshot_id,coding_task,local_tools)
            if any(delegation_role(self.runs[rid]) for rid in c['runs']):raise RequestError(409,'delegationConflict')
            bundle=self.prepare_skill(c,skill,mcp_ids)
            if bundle and (ids or snapshot_id or coding_task or local_tools):raise RequestError(400,'skillConflict')
            mcp_servers=select_mcp(self.settings,mcp_ids)
            if mcp_ids and (ids or snapshot_id or coding_task or local_tools):raise RequestError(400,'mcpConflict')
            settings = self.requested_settings(options)
            if self.store.db.execute('SELECT 1 FROM messages WHERE submission_key=?', (request_id,)).fetchone():
                raise RequestError(409, 'requestConflict')
            if any(self.runs[rid].status in ACTIVE or self.unsettled_steering(self.runs[rid]) for rid in c['runs']):
                raise RequestError(409, 'runActive')
            if type(coding_task) is not bool or coding_task and not snapshot_id:raise RequestError(400,'codingNeedsSnapshot')
            feedback = None
            if feedback_reference:
                _, feedback = self.feedback_prepare(cid, feedback_reference)
            binding = self.bind_snapshot(c['project_id'],snapshot_id)
            if binding and ids:raise RequestError(400,'snapshotAttachmentsConflict')
            attachments = self.prepare_attachments(ids)
            hosted = bool(bundle) or bool(binding) or bool(attachments) or any(self.runs[rid].environment_type == 'openai_hosted' and not self.runs[rid].snapshot_id for rid in c['runs'])
            legacy = next((self.runs[rid] for rid in reversed(c['runs']) if not self.runs[rid].snapshot_id),None)
            output = REPORT if binding else CSV_OUTPUT if any(a['name'].lower().endswith('.csv') for a in attachments) else OUTPUT if attachments or not legacy else legacy.expected_artifact_path
            sequence = len(self.store.messages(cid)) + 1
            run = Run(str(uuid4()), cid, request_id, prompt, settings, sequence=sequence, request_options=dict(options) if options is not None else None, attachments=attachments,
                environment_type='openai_hosted' if hosted else 'none',artifact_state='pending' if hosted and not binding else 'not_requested',expected_artifact_path=output,
                attachment_upload_state='pending' if attachments else 'not_needed', snapshot_id=snapshot_id,snapshot_binding=binding,
                snapshot_transfer='prepared' if binding else 'not_requested',snapshot_verification='pending' if binding else 'not_requested',
                snapshot_root='/workspace/mini-codex/'+snapshot_id if binding else None)
            if bundle:
                run.skill={k:v for k,v in bundle.items() if k!='bytes'};run.skill_request=deepcopy(skill);run.skill_state='requested';run.artifact_state='not_requested'
            run.mcp_selection=list(mcp_ids)
            if mcp_ids or any(self.runs[rid].mcp is not None for rid in c['runs']):run.mcp={'servers':mcp_servers,'status':'requested','checked_at':None}
            run.budget=new_budget(self.settings,fixture=not bool(self.runner))
            run.inline_feedback = feedback
            run.local_tools=local_tools
            run.coding_task=coding_task
            run.coding_state='pending' if coding_task else 'not_requested'
            run.request_review=review
            run.approval_requested=(review or 'auto_review') if coding_task or bundle else None
            c = {**c, **({'skill_selection':run.skill} if bundle else {}), 'mcp_selection':list(mcp_ids), 'runs': [*c['runs'], run.id], 'revision': c['revision'] + 1,
                 'title': c['title'] or prompt[:60], 'updated_at': now()}
            message = {'id': str(uuid4()), 'conversation_id': cid, 'run_id': run.id, 'sequence': sequence,
                       'text': prompt, 'intent': 'initial', 'submission_key': request_id,
                       'intended_run_id': run.id, 'intended_session_id': next((self.runs[rid].session_id for rid in reversed(c['runs'][:-1]) if self.runs[rid].session_id), None), 'intended_turn_id': None,
                       'actual_run_id': None, 'actual_session_id': None, 'actual_turn_id': None, 'delivery_state': 'prepared',
                       'incorporation_state': 'unconfirmed', 'incorporation_evidence': None,
                       'created_at': now(), 'delivery_checked_at': None, 'incorporation_checked_at': None}
            if delegate:self.save_delegation(c,run,message)
            else:self.store.save(c, run.public(), message, attachment_ids=ids, **({'skill_bundle':bundle} if bundle else {}))
            self.runs[run.id] = run
            if run.budget:self.arm_budget_clock(run)
            self.conversations[cid] = c
            self.changed.notify_all()
            if delegate:self.delegation_workers.add(run.id)
            Thread(target=self.work, args=(run,), daemon=True).start()
            return run.public()

    def work(self, run):
        if run.source == 'fixture_auto_continue':
            raise RequestError(409, 'goalAutoDisabled')
        try:
            self.enforce_budget(run)
            if run.stop.is_set():
                self.update(run,status='cancelled');return
            self.update(run, status='running')
            if delegation_role(run)=='parent':
                with self.changed:self.delegation_workers.add(run.id)
                self.work_delegation(run);return
            if not self.runner:self.reserve_budget_input(run,run.id)
            if self.runner:
                self.runner.run(self, run)
            elif run.goal_id:
                self.fixture_goal(run)
            elif run.skill:
                self.fixture_skill(run)
            elif run.mcp_selection:
                self.fixture_mcp(run)
            elif run.local_tools:
                self.fixture_local(run)
                self.watch_local(run)
            elif run.snapshot_id:
                self.fixture_snapshot(run)
            elif run.environment_type == 'openai_hosted':
                self.fixture_document(run)
            else:
                self.update(run, settings_status='fixture', submission_state='fixture',
                            session_id='fixture-' + run.conversation_id, turn_id='fixture-' + run.id)
                begin = 0
                if run.prompt == '/markdown-stop':
                    begin = ANSWER.index('    return') + 12
                    self.update(run, text=ANSWER[:begin])
                    if run.stop.wait(20):
                        self.update(run, status='cancelled')
                        return
                step = 16 if run.prompt == '/markdown-slow' else 48
                for i in range(begin, len(ANSWER), step):
                    if run.prompt == '/steering' and self.fixture_steered(run):
                        return
                    if run.stop.wait(.12):
                        self.update(run, status='cancelled')
                        return
                    self.update(run, text=ANSWER[:i + step])
                    if run.prompt == '/fixture-error' and i >= 48:
                        raise RuntimeError('fixture failure')
                if not self.fixture_steered(run):
                    self.update(run, status='completed')
        except sqlite3.Error:
            return  # Stop before further remote effects when durable storage fails.
        except Exception:
            if not self.runner and run.stop.is_set():
                self.update(run,status='cancelled');return
            # Exceptions from providers can contain request bodies or credentials.
            self.update(run, status='unknown' if self.runner and run.session_id else 'failed',
                        error='remoteUnknown' if self.runner and run.session_id else 'runFailed')
        finally:
            if delegation_role(run)=='parent':
                with self.changed:self.delegation_workers.discard(run.id)

    def get_run(self, rid):
        with self.changed:
            if rid not in self.runs:
                raise RequestError(404, 'runMissing')
            return self.runs[rid]

    def cancel(self, rid, reason='user'):
        with self.changed:
            run = self.get_run(rid)
            self.goal_pause_for_cancel(run,reason)
            if delegation_role(run)=='parent' and run.status in TERMINAL:return run.public()
            if run.delegation:
                self.update(run,delegation={**run.delegation,'cancel_origin':run.delegation.get('cancel_origin',reason)})
            if delegation_role(run)=='parent':return self.cancel_delegation(run,reason)
            if run.skill and run.submission_state=='prepared' and run.session_id:
                self.update(run,status='cancelled',cancel_requested=True,error=None,skill_state='preparation_cancelled');run.stop.set();return run.public()
            if run.snapshot_id and run.submission_state=='prepared' and run.status=='unknown':
                # Session creation/upload contains no agent input. Stop local preparation;
                # this does not assert deletion of a possibly created idle remote session.
                self.update(run,status='cancelled',cancel_requested=True,error=None)
                run.stop.set()
                return run.public()
            if run.status == 'unknown' and not run.session_id:
                if delegation_role(run)=='child':
                    self.update(run,cancel_requested=True);run.stop.set()
                self.update(run, error='cancelUnconfirmed')
                return run.public()
            if run.status not in TERMINAL or self.unsettled_steering(run):
                self.update(run, status='cancelling', cancel_requested=True)
                run.stop.set()
                if self.runner:
                    Thread(target=self.runner.cancel, args=(self, run), daemon=True).start()
            return run.public()

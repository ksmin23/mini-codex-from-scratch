"""Direct managed Agents API: durable text, hosted files, and public tool observations."""
import time
from .delegation import role as delegation_role,confirm as confirm_delegation,BoundedResource
from .skills import SkillAgent,SkillError
from .service import TERMINAL, now
import sqlite3
from .approval import ApprovalAgent,ApprovalApplyError,SettingsApplyError,review_parameter_error
from .options import agent_options
from .local_tools import local_agent_options,instruction
from .budgets import BudgetError
from .mcp import confirm as confirm_mcp, McpSettingsError, confirmation_error
from .hosted import HostedDocuments,HandoffError
from .progress import AgentProgress
from .snapshot_hosted import SnapshotAgent,SnapshotPending,SnapshotHandoffLimit


class CompactionSettingsError(SettingsApplyError):
    pass


class TurnText:
    def __init__(self):
        self.id = None
        self.parts = {}
        self.done = set()
        self.seen = set()

    @property
    def text(self):
        return '\n\n'.join(self.parts[k] for k in sorted(self.parts))

    def accept(self, event):
        if not event['type'].startswith('agent.session.turn.'):
            return None
        if not self.id:
            self.id = event.get('turn_id')
        if event.get('turn_id') != self.id or event['event_id'] in self.seen:
            return None
        self.seen.add(event['event_id'])
        kind = event['type'].removeprefix('agent.session.turn.')
        if kind in ('output_text.delta', 'output_text.done'):
            key = (event['output_index'], event['content_index'])
            if kind.endswith('.done'):
                self.parts[key] = event['text']
                self.done.add(key)
            elif key not in self.done:
                self.parts[key] = self.parts.get(key, '') + event['delta']
        return kind if kind in TERMINAL else None


class Agents(SkillAgent,ApprovalAgent,SnapshotAgent,HostedDocuments,AgentProgress):
    def __init__(self, key, settings):
        from openai import OpenAI
        self.client = OpenAI(api_key=key, timeout=settings.request_timeout_seconds, max_retries=0)
        self.api = self.client.beta.agents.sessions
        self.settings = settings

    def run_api(self,run,service=None):
        if run.goal_id:
            from .goals import GoalResource
            if not hasattr(self,'goal_services'):self.goal_services={}
            if service is not None:self.goal_services[run.id]=service
            owner=service or self.goal_services.get(run.id)
            if owner is None:raise RuntimeError('missing goal owner')
            return GoalResource(self.api,owner,run.goal_id)
        if not delegation_role(run):return self.api
        if service is not None:
            if not hasattr(self,'delegation_services'):self.delegation_services={}
            self.delegation_services[run.id]=service
        else:service=getattr(self,'delegation_services',{}).get(run.id)
        if service is None:raise RuntimeError('missing delegation owner')
        root=service.get_run(run.delegation['parent_run_id']) if delegation_role(run)=='child' else run
        return BoundedResource(self.api,service,root)

    def run(self, service, run):
        from openai import APIStatusError
        try:
            self.execute(service, run)
        except sqlite3.Error:
            raise
        except BudgetError as exc:
            if run.submission_state in ('submitting','submitted') and run.budget and run.budget['input_keys']:
                service.request_budget_stop(run,exc.code)
            else:service.block_budget(run,exc.code)
        except SnapshotHandoffLimit:
            service.update(run,status='failed',snapshot_transfer='failed',error='snapshotHandoffTooLarge')
        except SnapshotPending:
            service.update(run,status='cancelled' if run.stop.is_set() else 'failed' if run.snapshot_transfer in ('conflict','expired') else 'unknown',error=None if run.stop.is_set() else 'snapshotExpired' if run.snapshot_transfer=='expired' else 'snapshotResumeRequired')
        except HandoffError:
            service.update(run,status='failed',error='documentHandoffFailed')
        except SkillError:
            service.update(run,status='unknown' if run.session_id or run.skill_state=='creating' else 'failed',skill_state='unconfirmed',error='skillUnconfirmed')
        except CompactionSettingsError:
            service.update(run, status='failed', error='compactionNewSession')
        except ApprovalApplyError as exc:
            service.update(run,status='unknown' if exc.uncertain else 'failed',error=exc.code)
        except McpSettingsError:
            service.update(run,status='failed',error='mcpUnconfirmed')
        except SettingsApplyError:
            service.update(run, status='failed', error='settingsFailed')
        except APIStatusError as exc:
            body=exc.body if isinstance(exc.body,dict) else {}
            detail=body.get('error') if isinstance(body.get('error'),dict) else body
            if run.budget and exc.status_code in (400,422) and str(detail.get('param','')).startswith('spend_control'):
                service.block_budget(run,'budgetUnconfirmed');return
            # A rejected input is different from an unconfirmed submission.
            rejected = 400 <= exc.status_code < 500 and exc.status_code != 408 and not run.turn_id
            service.update(run, status='failed' if rejected else 'unknown',
                           error='runFailed' if rejected else 'remoteUnknown')
        except Exception:
            service.update(run, status='unknown', error='remoteUnknown')

    def observe_created_session(self,service,run,data=None):
        # Once creation returns a reference, a queued user stop takes priority
        # over optional settings lookups. send_cancel still validates its Turn.
        if run.stop.is_set():
            self.send_cancel(run)
            return
        self.confirm_created_settings(service,run,data=data)

    def confirm_created_settings(self,service,run,data=None):
        # Creation already included input. A failed lookup must not permit
        # unconfirmed MCP work to continue; cancellation receipt is not termination.
        try:
            # environment=none requires initial input. Prefer the authoritative
            # creation event, rather than blocking its stream on another GET.
            agent=data.get('agent') if isinstance(data,dict) else None
            complete=(isinstance(agent,dict) and data.get('id')==run.session_id
                      and all(k in agent for k in ('model','service_tier','compaction','tools'))
                      and (run.settings['model_reasoning_effort'] is None or
                           isinstance(agent.get('reasoning'),dict) and 'effort' in agent['reasoning'])
                      and (not run.budget or isinstance(data.get('spend_control'),dict)))
            if run.mcp is not None:
                service.update(run,mcp={**run.mcp,'confirmation_source':'creation_event' if complete else 'retrieve'})
            matched=self.confirm_settings(service,run,data=data) if complete else self.confirm_settings(service,run)
            if run.mcp is not None and not matched:
                service.update(run,mcp={**run.mcp,'confirmation_reason':'settings_mismatch'})
                raise McpSettingsError()
        except sqlite3.Error:raise
        except BudgetError as exc:service.request_budget_stop(run,exc.code)
        except Exception as exc:
            if run.mcp is not None:
                service.update(run,mcp={**run.mcp,'status':'unconfirmed','checked_at':now(),
                                        'confirmation_reason':run.mcp.get('confirmation_reason') or 'lookup_failed',
                                        'confirmation_error':confirmation_error(exc)},error='mcpUnconfirmed')
                service.cancel(run.id,reason='settings_unconfirmed')

    def execute(self, service, run):
        if run.source == 'validation_auto_continue' and not service.followup_validation_enabled():
            from .service import RequestError
            raise RequestError(409, 'goalAutoDisabled')
        previous = service.snapshot(run.conversation_id)['runs'][:-1]
        service.check_budget_history(run,previous)
        sid,messages,environment = service.goal_input(run) if run.goal_id else service.delegation_input(run) if delegation_role(run) else self.skill_input(service,run,previous) if run.skill else self.snapshot_input(service,run,previous) if run.snapshot_id else self.document_input(service,run,previous)
        if run.goal_id:self.run_api(run,service)
        if run.local_tools:
            messages[-1]['content'].append({'type':'input_text','text':instruction(run)})
        if run.stop.is_set():
            service.update(run, status='cancelled')
            return
        baseline = set()
        if run.source == 'validation_auto_continue':
            from .service import RequestError
            api = self.run_api(run,service)
            session = api.retrieve(sid).to_dict()
            turns = api.turns.list(sid)
            if len(turns) != 1 or turns[0].subagent_id:
                raise RequestError(409, 'goalPolicy')
            baseline = {turns[0].id}
            service.begin_followup_submission(run, baseline, confirmed_session=session)
            try:
                events = api.stream(sid, input=messages, idempotency_key=run.id)
            except Exception:
                # Only this invocation has committed the submission boundary.
                service.record_followup_submission_loss(run.goal_id, run.id)
                raise
        elif sid:
            service.update(run, session_id=sid)
            try:
                goal_session=self.run_api(run,service).retrieve(sid).to_dict() if run.goal_id else None
                if run.budget and not run.goal_id:service.confirm_budget(run,self.run_api(run,service).retrieve(sid).to_dict())
                try:
                    if not run.goal_id:self.run_api(run,service).update(sid, agent=local_agent_options(run), **({'review':run.approval_requested} if run.coding_task or run.skill else {}))
                except Exception as exc:
                    if run.coding_task or run.skill:
                        if review_parameter_error(exc):
                            token=service.begin_approval(run);service.finish_approval(run,token,reason='approvalRejected',failed=True)
                            raise ApprovalApplyError('approvalRejected') from None
                        if getattr(exc,'status_code',None) not in (400,401,403,404,422):
                            token=service.begin_approval(run);service.finish_approval(run,token,reason='approvalLookupFailed')
                            raise ApprovalApplyError('approvalUnconfirmed',True) from None
                    raise
                matched=self.confirm_settings(service,run,require_idle=True,data=goal_session) if run.goal_id else self.confirm_settings(service,run,require_idle=True)
                if not matched:
                    raise SettingsApplyError()
                self.install_attachments(service,run)
                baseline = {t.id for t in self.run_api(run,service).turns.list(sid)}
            except (sqlite3.Error, CompactionSettingsError,HandoffError,ApprovalApplyError,BudgetError,SkillError):
                raise
            except Exception:
                raise SettingsApplyError() from None
            if run.stop.is_set():
                service.update(run, status='cancelled')
                return
            # Prepared cancellation and the durable submitting boundary are atomic.
            # Once this lock is released, cancellation targets a possible remote input.
            if not service.begin_followup_submission(run,baseline):
                return
            events = self.run_api(run,service).stream(sid, input=messages, idempotency_key=run.id)
        else:
            service.authorize_budget_input(run,run.id)
            service.update(run, submission_state='submitting')
            events = self.run_api(run,service).create(agent=local_agent_options(run, creating=True),
                                     environment=environment, input=messages, stream=True, **service.budget_create_options(run))
        text = TurnText()
        status = None
        try:
            with events as stream:
                for item in stream:
                    with service.changed:
                        if (delegation_role(run) or run.goal_id) and run.status in TERMINAL and run.last_confirmed_status in TERMINAL:
                            status=run.last_confirmed_status;break
                    e = item.to_dict()
                    sid = sid or e.get('session_id') or e.get('session', {}).get('id')
                    if sid and not run.session_id:
                        service.update(run, session_id=sid)
                        self.observe_created_session(service,run,data=e.get('session'))
                    with service.changed:
                        if (delegation_role(run) or run.goal_id) and run.status in TERMINAL and run.last_confirmed_status in TERMINAL:
                            status=run.last_confirmed_status;break
                    if e.get('turn_id') in baseline:
                        continue
                    status = text.accept(e)
                    if text.id and run.environment_type=='openai_hosted' and run.attachment_upload_state=='pending':
                        service.update(run,attachment_upload_state='installed')
                    if text.id:
                        with service.changed:
                            # Creation/settings lookups above can block while a
                            # different observer confirms this managed Turn.
                            if (delegation_role(run) or run.goal_id) and run.status in TERMINAL and run.last_confirmed_status in TERMINAL:
                                status=run.last_confirmed_status;break
                            service.update(run, turn_id=text.id, text=text.text, submission_state='submitted',
                                           last_confirmed_status=status or 'running', last_checked_at=now())
                    service.observe_progress(run,e)
                    if run.stop.is_set() and run.turn_id:
                        self.send_cancel(run)
                    if status:
                        break
                    if e['type'] == 'agent.session.requires_action':
                        with service.changed:
                            if (delegation_role(run) or run.goal_id) and run.status in TERMINAL and run.last_confirmed_status in TERMINAL:
                                status=run.last_confirmed_status;break
                            if run.local_tools:
                                service.capture_actions(run,e.get('session',{}).get('required_actions',[]))
                                service.update(run,status='waiting_action',error=None if any(a.get('type')=='function_call' for a in e.get('session',{}).get('required_actions',[])) else 'actionRequired')
                                service.watch_local(run)
                                return
                            service.update(run, status='waiting_action', error='actionRequired',
                                           last_confirmed_status='waiting_action', last_checked_at=now())
                            return
        except sqlite3.Error:
            raise
        except Exception:
            # A stream error does not prove the remote work failed. Reconcile first.
            if not run.session_id:
                raise
        if not status or (status == 'completed' and not run.text):
            try:
                status = self.recover(service, run, baseline)
            except Exception:
                if run.source == 'validation_auto_continue':
                    service.record_followup_submission_loss(run.goal_id, run.id)
                raise
        self.persist_mcp_terminal(service,run,status)
        self.reconcile_steering(service,run)
        self.collect_progress(service,run)
        with service.changed:
            if (delegation_role(run) or run.goal_id) and run.status in TERMINAL and run.last_confirmed_status in TERMINAL:
                status=run.last_confirmed_status
            service.update(run, status=status, last_confirmed_status=status if status != 'unknown' else run.last_confirmed_status,
                           last_checked_at=now() if status != 'unknown' else run.last_checked_at, error='runFailed' if status == 'failed' else
                           'remoteUnknown' if status == 'unknown' else None)
        if status=='completed' and run.snapshot_id:
            self.verify_snapshot(service,run)
            if run.coding_task:self.verify_coding(service,run)
        elif status=='completed' and run.environment_type=='openai_hosted' and not run.skill:service.refresh_artifacts(run.id)

    def persist_mcp_terminal(self,service,run,status):
        # Optional history/usage backfill must not leave a known finished MCP
        # Turn active locally (and trigger a spurious deadline while reads lag).
        if run.mcp is not None and status in TERMINAL:
            service.update(run,status=status,last_confirmed_status=status,last_checked_at=now(),
                           error='runFailed' if status=='failed' else None)

    def confirm_settings(self, service, run, require_idle=False, data=None):
        if run.coding_task or run.skill:
            token=service.begin_approval(run)
            try:data=self.run_api(run,service).retrieve(run.session_id).to_dict()
            except sqlite3.Error:raise
            except Exception:
                service.finish_approval(run,token,reason='approvalLookupFailed')
                raise ApprovalApplyError('approvalUnconfirmed',True) from None
            review=self.observe_approval(service,run,token=token,preflight=require_idle,data=data)
            if review is None:raise ApprovalApplyError('approvalUnconfirmed',True)
            if review!=run.approval_requested:raise ApprovalApplyError('approvalMismatch')
        elif data is None:
            data = self.run_api(run,service).retrieve(run.session_id, **({'timeout':10 if run.goal_id else 5} if run.mcp is not None else {})).to_dict()
        service.confirm_budget(run,data)
        confirm_mcp(service,run,data)
        if delegation_role(run):
            valid=confirm_delegation(run,data)
            service.update(run,delegation={**run.delegation,'policy_status':'confirmed' if valid else 'unconfirmed'})
            if not valid:raise McpSettingsError()
        if run.goal_id and not service.confirm_goal_environment(run,data):raise McpSettingsError()
        if run.skill:self.confirm_skill(service,run,data)
        if require_idle and data.get('status') != 'idle':
            return False
        environment=data.get('environment') or {}
        if isinstance(environment,dict) and environment.get('type')=='openai_hosted':
            service.update(run,environment_type='openai_hosted',environment_id=environment.get('id'),
                           attachment_upload_state=run.attachment_upload_state)
        agent = data.get('agent', {})
        if not isinstance(agent, dict):
            return False
        reasoning = agent.get('reasoning') or {}
        observed = {'model': agent.get('model'), 'model_reasoning_effort': reasoning.get('effort'),
                    'service_tier': agent.get('service_tier')}
        compaction = agent.get('compaction') or {}
        actual_async = compaction.get('async') if isinstance(compaction, dict) else None
        observed['compaction_async'] = actual_async if type(actual_async) is bool else None
        # Store only safe, expected configuration fields, never the entire session.
        if not isinstance(observed['model'], str) or not isinstance(observed['service_tier'], str):
            return False
        requested = agent_options(run.settings)
        matches = observed['model'] == requested['model'] and observed['service_tier'] == requested['service_tier']
        effort = run.settings['model_reasoning_effort']
        matches = matches and (effort is None or observed['model_reasoning_effort'] == effort)
        compact_matches = ('compaction_async' not in run.settings or
                           type(actual_async) is bool and actual_async == run.settings['compaction_async'])
        matches = matches and compact_matches
        service.update(run, confirmed_settings=observed, settings_status='confirmed' if matches else 'mismatch')
        # The locked API only exposes the effective mode, not a compaction occurrence event/counter.
        # Never interpret a setting, token count, or successful answer as proof of compaction.
        if require_idle and not compact_matches:
            raise CompactionSettingsError()
        return matches

    def recover(self, service, run, baseline):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if (delegation_role(run) or run.goal_id) and run.last_confirmed_status in TERMINAL:
                return run.last_confirmed_status
            if run.stop.is_set():
                self.send_cancel(run)
            for turn in self.run_api(run,service).turns.list(run.session_id):
                if turn.id in baseline or turn.subagent_id or (run.turn_id and run.turn_id != turn.id):
                    continue
                service.update(run, turn_id=turn.id)
                if turn.status in TERMINAL:
                    self.persist_mcp_terminal(service,run,turn.status)
                    texts = []
                    items=[]
                    try:
                        for item in self.run_api(run,service).items.list(run.session_id, order='asc'):
                            data = item.to_dict()
                            items.append(data)
                            if data.get('turn_id') == turn.id and data.get('role') == 'assistant':
                                texts.extend(p['text'] for p in data.get('content', [])
                                             if p.get('type') == 'output_text')
                    except sqlite3.Error:raise
                    except Exception:
                        if run.mcp is None:raise
                        service.update(run,progress_state='partial' if run.events else 'unavailable')
                        return turn.status
                    if texts:
                        service.update(run, text='\n\n'.join(texts))
                    self.collect_progress(service,run,items)
                    return turn.status
            time.sleep(.5)
        return 'unknown'

    def reconcile(self, service, run):
        """Query only. An uncertain submission is never converted into a new input."""
        if run.skill and run.submission_state=='prepared':
            self.reconcile_skill(service,run);return
        if run.snapshot_id and (not run.session_id or run.submission_state=='prepared'):
            self.reconcile_snapshot(service,run)
            if run.coding_task and run.session_id:self.observe_approval(service,run)
            return
        if not run.session_id:
            service.update(run, status='unknown', error='submissionUnknown', recovery_state='unresolved')
            return
        def confirmed_delegation_terminal():
            return delegation_role(run) and run.status in TERMINAL and run.last_confirmed_status in TERMINAL
        def confirmed_goal_terminal():
            return run.goal_id and run.status in TERMINAL and run.last_confirmed_status in TERMINAL
        def observed_state():
            return (run.status,run.last_confirmed_status,run.last_checked_at,run.text)
        token=service.begin_approval(run) if run.coding_task or run.skill else None
        terminal_observed=False
        try:
            with service.changed:
                if confirmed_delegation_terminal():return
            self.reconcile_steering(service,run)
            data = self.run_api(run,service).retrieve(run.session_id).to_dict()
            if delegation_role(run):
                try:
                    if not self.confirm_settings(service,run,data=data):raise SettingsApplyError()
                except (SettingsApplyError,BudgetError):
                    with service.changed:
                        if confirmed_delegation_terminal():return
                        service.cancel(run.id,reason='settings_unconfirmed')
                        service.update(run,status=run.last_confirmed_status if run.last_confirmed_status in TERMINAL else 'unknown',error='delegationPolicy');return
            if token:self.observe_approval(service,run,token=token,data=data)
            service.observe_budget(run,data,None)
            turns = [t for t in self.run_api(run,service).turns.list(run.session_id)
                     if not t.subagent_id and (t.id == run.turn_id if run.turn_id else t.id not in run.baseline_turn_ids)]
            if len(turns) != 1:
                with service.changed:
                    if confirmed_delegation_terminal() or confirmed_goal_terminal():return
                    service.update(run, status='unknown', error='submissionUnknown', recovery_state='unresolved')
                return
            turn = turns[0]
            with service.changed:
                if confirmed_delegation_terminal():return
                terminal_observed=run.mcp is not None and turn.status in TERMINAL
                self.persist_mcp_terminal(service,run,turn.status)
                before_items=observed_state()
            texts = []
            items=[]
            for item in self.run_api(run,service).items.list(run.session_id, order='asc'):
                row = item.to_dict()
                items.append(row)
                if row.get('turn_id') == turn.id and row.get('role') == 'assistant':
                    texts.extend(p['text'] for p in row.get('content', []) if p.get('type') == 'output_text')
            waiting = data.get('status') == 'requires_action'
            if waiting and run.local_tools:
                service.capture_actions(run,data.get('required_actions',[]))
                service.watch_local(run)
            status = turn.status if turn.status in TERMINAL else 'waiting_action' if waiting else 'running'
            with service.changed:
                # Cancellation lookup may overlap the worker. A late query must
                # preserve that worker's confirmed terminal state and final text.
                if confirmed_delegation_terminal() and observed_state()!=before_items:return
                if confirmed_goal_terminal():
                    # Keep querying a finished Goal to recover late usage, but
                    # never demote finality because a stale lookup says running.
                    status=run.last_confirmed_status
                    if observed_state()!=before_items:texts=[]
                service.update(run, turn_id=turn.id, text='\n\n'.join(texts) or run.text, status=status,
                               submission_state='submitted', last_confirmed_status=status, last_checked_at=now(),
                               recovery_state='confirmed', error='actionRequired' if waiting and not run.local_tools else 'runFailed' if status == 'failed' else None)
            if run.local_tools and status in TERMINAL:
                for action in list(run.local_actions):
                    if action['state'] in ('pending','approved'):
                        service.put_action(run,action['id'],state='blocked',error='localRemoteChanged')
            self.collect_progress(service,run,items)
            if run.stop.is_set() and status not in TERMINAL:
                self.send_cancel(run)
            if status=='completed' and run.snapshot_id:
                self.verify_snapshot(service,run)
                if run.coding_task:self.verify_coding(service,run)
            elif status=='completed' and run.environment_type=='openai_hosted' and not run.skill:service.refresh_artifacts(run.id)
        except sqlite3.Error:
            raise
        except Exception as exc:
            with service.changed:
                if terminal_observed or confirmed_delegation_terminal() or confirmed_goal_terminal():
                    service.update(run,progress_state='partial' if run.events else 'unavailable')
                    return
                if token:service.finish_approval(run,token,reason='approvalLookupFailed')
                if run.snapshot_id and getattr(exc,'status_code',None)==404:
                    service.update(run,status='failed',snapshot_transfer='expired',error='snapshotExpired',recovery_state='unreachable')
                else:service.update(run, status='unknown', error='remoteUnknown', recovery_state='unreachable')

    def send_cancel(self, run):
        service=None
        if run.session_id:
            turns = list(self.run_api(run,service).turns.list(run.session_id, timeout=5))
            active = [t for t in turns if not t.subagent_id and t.status not in TERMINAL]
            if len(active) != 1:
                return False
            if run.turn_id:
                if active[0].id != run.turn_id:return False
            elif run.submission_state not in ('submitting','submitted') or active[0].id in run.baseline_turn_ids:
                # No stream Turn ID yet: only the unique post-baseline Turn of
                # an attempted input may be cancelled. Never target older work.
                return False
            self.run_api(run,service).events.create(run.session_id, events=[{'type': 'agent.session.input.cancel'}],
                                   idempotency_key=run.id + '-cancel', timeout=5)
            return True
        return False

    def cancel(self, service, run):
        try:
            accepted=self.send_cancel(run)
            service.record_budget_cancel(run,accepted is True)
            if run.session_id and run.turn_id:
                status = self.recover(service, run, set())
                with service.changed:
                    # A concurrent worker may have confirmed this Goal's Turn
                    # while cancellation/history lookup was still in flight.
                    if run.goal_id and run.status in TERMINAL and run.last_confirmed_status in TERMINAL:return
                    service.update(run, status=status, last_confirmed_status=status if status != 'unknown' else run.last_confirmed_status,
                           last_checked_at=now(), error='remoteUnknown' if status == 'unknown' else None)
            elif run.session_id and run.submission_state in ('submitting','submitted'):
                # Sending the stop must not depend on the stream delivering its
                # first Turn event; finality is then recovered by read-only lookup.
                self.reconcile(service,run)
        except Exception:
            with service.changed:
                if run.goal_id and run.status in TERMINAL and run.last_confirmed_status in TERMINAL:return
                service.update(run, error='cancelUnconfirmed')

    def steer(self, service, run, message):
        # Preflight is advisory: there is no target-Turn input field in this SDK.
        session = self.run_api(run,service).retrieve(run.session_id)
        if run.coding_task and session.to_dict().get('review','none')!=run.approval_requested:
            service.message_update(message,delivery_state='not_sent',error='approvalMismatch',delivery_checked_at=now());return
        turns = list(self.run_api(run,service).turns.list(run.session_id))
        target = next((t for t in turns if t.id == run.turn_id and not t.subagent_id), None)
        baseline = [i.id for i in self.run_api(run,service).items.list(run.session_id, order='asc') if i.id]
        service.enforce_budget(run)
        with service.changed:
            if run.status != 'running' or run.cancel_requested or session.status == 'requires_action' or not target or target.status in TERMINAL:
                service.message_update(message, delivery_state='not_sent', error='steerEnded', delivery_checked_at=now())
                return
            service.message_update(message, baseline_item_ids=baseline, delivery_state='sending',
                                   attempts=[{'at':now(), 'outcome':'started'}])
        try:
            self.run_api(run,service).events.create(run.session_id, idempotency_key=message['submission_key'], events=[{
                'type': 'agent.session.input.message',
                'input': [{'role':'user','content':[{'type':'input_text','text':message['text']}]}]}])
        except Exception as exc:
            from openai import APIStatusError
            rejected = isinstance(exc, APIStatusError) and 400 <= exc.status_code < 500 and exc.status_code != 408
            service.message_update(message, delivery_state='failed' if rejected else 'unknown',
                                   error='steerRejected' if rejected else 'steerUnknown', delivery_checked_at=now(),
                                   attempts=[{**message['attempts'][0], 'outcome':'rejected' if rejected else 'unknown'}])
            return
        service.message_update(message, delivery_state='accepted', delivery_checked_at=now(),
                               attempts=[{**message['attempts'][0], 'outcome':'accepted'}])
        self.reconcile_steering(service, run)
        if run.cancel_requested and message.get('actual_turn_id') == run.turn_id:
            self.cancel(service,run)

    def reconcile_steering(self, service, run):
        messages = [m for m in service.steering_messages(run)
                    if m['delivery_state'] in ('accepted','unknown') and not m['actual_turn_id']]
        if not messages:
            return
        items = [i.to_dict() for i in self.run_api(run,service).items.list(run.session_id, order='asc')]
        used = {m.get('actual_item_id') for m in service.snapshot(run.conversation_id)['messages']}
        for m in messages:
            matches = [i for i in items if i.get('role')=='user' and i.get('id') and
                       i['id'] not in m.get('baseline_item_ids',[]) and i['id'] not in used and
                       ''.join(p.get('text','') for p in i.get('content',[]) if p.get('type')=='input_text') == m['text']]
            # Unique post-baseline user item establishes delivery, never semantic incorporation.
            if len(matches)==1:
                service.link_steering(run,m,matches[0]); used.add(matches[0]['id'])
            else:
                service.message_update(m, delivery_checked_at=now())

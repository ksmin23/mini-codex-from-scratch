"""Direct managed Agents API. No local agent loop or sandbox for text-only Lab 01."""
import time
from .service import TERMINAL, now
import sqlite3
from .options import agent_options


class SettingsApplyError(Exception):
    pass


class TurnText:
    def __init__(self):
        self.id = None
        self.parts = {}
        self.done = set()
        self.seen = set()

    @property
    def text(self):
        return '\n'.join(self.parts[k] for k in sorted(self.parts))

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


class Agents:
    def __init__(self, key, settings):
        from openai import OpenAI
        self.client = OpenAI(api_key=key, timeout=settings.request_timeout_seconds, max_retries=0)
        self.api = self.client.beta.agents.sessions
        self.settings = settings

    def run(self, service, run):
        from openai import APIStatusError
        try:
            self.execute(service, run)
        except sqlite3.Error:
            raise
        except SettingsApplyError:
            service.update(run, status='failed', error='settingsFailed')
        except APIStatusError as exc:
            # A rejected input is different from an unconfirmed submission.
            rejected = 400 <= exc.status_code < 500 and exc.status_code != 408 and not run.turn_id
            service.update(run, status='failed' if rejected else 'unknown',
                           error='runFailed' if rejected else 'remoteUnknown')
        except Exception:
            service.update(run, status='unknown', error='remoteUnknown')

    def execute(self, service, run):
        previous = service.snapshot(run.conversation_id)['runs'][:-1]
        sid = next((r['session_id'] for r in reversed(previous) if r['session_id']), None)
        if run.stop.is_set():
            service.update(run, status='cancelled')
            return
        baseline = set()
        messages = [{'role': 'user', 'content': [{'type': 'input_text', 'text': run.prompt}]}]
        if sid:
            service.update(run, session_id=sid)
            try:
                self.api.update(sid, agent=agent_options(run.settings))
                if not self.confirm_settings(service, run, require_idle=True):
                    raise SettingsApplyError()
                baseline = {t.id for t in self.api.turns.list(sid)}
            except sqlite3.Error:
                raise
            except Exception:
                raise SettingsApplyError() from None
            if run.stop.is_set():
                service.update(run, status='cancelled')
                return
            service.update(run, baseline_turn_ids=sorted(baseline), submission_state='submitting')
            events = self.api.stream(sid, input=messages, idempotency_key=run.id)
        else:
            service.update(run, submission_state='submitting')
            events = self.api.create(agent=agent_options(run.settings),
                                     environment={'type': 'none'}, input=messages, stream=True)
        text = TurnText()
        status = None
        try:
            with events as stream:
                for item in stream:
                    e = item.to_dict()
                    sid = sid or e.get('session_id') or e.get('session', {}).get('id')
                    if sid and not run.session_id:
                        service.update(run, session_id=sid)
                        # Creation already submitted input; observation failure is not input failure.
                        try:
                            self.confirm_settings(service, run)
                        except sqlite3.Error:
                            raise
                        except Exception:
                            pass
                    if e.get('turn_id') in baseline:
                        continue
                    status = text.accept(e)
                    if text.id:
                        service.update(run, turn_id=text.id, text=text.text, submission_state='submitted',
                                       last_confirmed_status=status or 'running', last_checked_at=now())
                    if run.stop.is_set() and run.turn_id:
                        self.send_cancel(run)
                    if status:
                        break
                    if e['type'] == 'agent.session.requires_action':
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
            status = self.recover(service, run, baseline)
        service.update(run, status=status, last_confirmed_status=status if status != 'unknown' else run.last_confirmed_status,
                       last_checked_at=now() if status != 'unknown' else run.last_checked_at, error='runFailed' if status == 'failed' else
                       'remoteUnknown' if status == 'unknown' else None)

    def confirm_settings(self, service, run, require_idle=False):
        session = self.api.retrieve(run.session_id)
        data = session.to_dict()
        if require_idle and data.get('status') != 'idle':
            return False
        agent = data.get('agent', {})
        if not isinstance(agent, dict):
            return False
        reasoning = agent.get('reasoning') or {}
        observed = {'model': agent.get('model'), 'model_reasoning_effort': reasoning.get('effort'),
                    'service_tier': agent.get('service_tier')}
        # Store only safe, expected configuration fields, never the entire session.
        if not isinstance(observed['model'], str) or not isinstance(observed['service_tier'], str):
            return False
        requested = agent_options(run.settings)
        matches = observed['model'] == requested['model'] and observed['service_tier'] == requested['service_tier']
        effort = run.settings['model_reasoning_effort']
        matches = matches and (effort is None or observed['model_reasoning_effort'] == effort)
        service.update(run, confirmed_settings=observed, settings_status='confirmed' if matches else 'mismatch')
        return matches

    def recover(self, service, run, baseline):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if run.stop.is_set():
                self.send_cancel(run)
            for turn in self.api.turns.list(run.session_id):
                if turn.id in baseline or turn.subagent_id or (run.turn_id and run.turn_id != turn.id):
                    continue
                service.update(run, turn_id=turn.id)
                if turn.status in TERMINAL:
                    texts = []
                    for item in self.api.items.list(run.session_id, order='asc'):
                        data = item.to_dict()
                        if data.get('turn_id') == turn.id and data.get('role') == 'assistant':
                            texts.extend(p['text'] for p in data.get('content', [])
                                         if p.get('type') == 'output_text')
                    if texts:
                        service.update(run, text='\n'.join(texts))
                    return turn.status
            time.sleep(.5)
        return 'unknown'

    def reconcile(self, service, run):
        """Query only. An uncertain submission is never converted into a new input."""
        if not run.session_id:
            service.update(run, status='unknown', error='submissionUnknown', recovery_state='unresolved')
            return
        try:
            data = self.api.retrieve(run.session_id).to_dict()
            turns = [t for t in self.api.turns.list(run.session_id)
                     if not t.subagent_id and (t.id == run.turn_id if run.turn_id else t.id not in run.baseline_turn_ids)]
            if len(turns) != 1:
                service.update(run, status='unknown', error='submissionUnknown', recovery_state='unresolved')
                return
            turn = turns[0]
            texts = []
            for item in self.api.items.list(run.session_id, order='asc'):
                row = item.to_dict()
                if row.get('turn_id') == turn.id and row.get('role') == 'assistant':
                    texts.extend(p['text'] for p in row.get('content', []) if p.get('type') == 'output_text')
            waiting = data.get('status') == 'requires_action'
            status = turn.status if turn.status in TERMINAL else 'waiting_action' if waiting else 'running'
            service.update(run, turn_id=turn.id, text='\n'.join(texts) or run.text, status=status,
                           submission_state='submitted', last_confirmed_status=status, last_checked_at=now(),
                           recovery_state='confirmed', error='actionRequired' if waiting else 'runFailed' if status == 'failed' else None)
            if run.stop.is_set() and status not in TERMINAL:
                self.send_cancel(run)
        except sqlite3.Error:
            raise
        except Exception:
            service.update(run, status='unknown', error='remoteUnknown', recovery_state='unreachable')

    def send_cancel(self, run):
        if run.session_id and run.turn_id:
            self.api.events.create(run.session_id, events=[{'type': 'agent.session.input.cancel'}],
                                   idempotency_key=run.id + '-cancel')

    def cancel(self, service, run):
        try:
            self.send_cancel(run)
            if run.session_id and run.turn_id:
                status = self.recover(service, run, set())
                service.update(run, status=status, last_confirmed_status=status if status != 'unknown' else run.last_confirmed_status,
                       last_checked_at=now(), error='remoteUnknown' if status == 'unknown' else None)
        except Exception:
            service.update(run, error='cancelUnconfirmed')

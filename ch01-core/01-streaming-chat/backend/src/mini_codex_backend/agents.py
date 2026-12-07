"""Direct managed Agents API. No local agent loop or sandbox for text-only Lab 01."""
import time
from .service import TERMINAL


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
            baseline = {t.id for t in self.api.turns.list(sid)}
            service.update(run, session_id=sid)
            events = self.api.stream(sid, input=messages, idempotency_key=run.id)
        else:
            events = self.api.create(agent={'model': self.settings.model},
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
                    if e.get('turn_id') in baseline:
                        continue
                    status = text.accept(e)
                    if text.id:
                        service.update(run, turn_id=text.id, text=text.text)
                    if run.stop.is_set() and run.turn_id:
                        self.send_cancel(run)
                    if status:
                        break
                    if e['type'] == 'agent.session.requires_action':
                        service.update(run, status='unknown', error='actionRequired')
                        return
        except Exception:
            # A stream error does not prove the remote work failed. Reconcile first.
            if not run.session_id:
                raise
        if not status or (status == 'completed' and not run.text):
            status = self.recover(service, run, baseline)
        service.update(run, status=status, error='runFailed' if status == 'failed' else
                       'remoteUnknown' if status == 'unknown' else None)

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

    def send_cancel(self, run):
        if run.session_id and run.turn_id:
            self.api.events.create(run.session_id, events=[{'type': 'agent.session.input.cancel'}],
                                   idempotency_key=run.id + '-cancel')

    def cancel(self, service, run):
        try:
            self.send_cancel(run)
            if run.session_id and run.turn_id:
                status = self.recover(service, run, set())
                service.update(run, status=status, error='remoteUnknown' if status == 'unknown' else None)
        except Exception:
            service.update(run, error='cancelUnconfirmed')

"""In-memory runs outlive their HTTP/SSE observers. Persistence belongs to Lab 02."""
from dataclasses import dataclass, field
from pathlib import Path
from threading import Condition, Event, Thread
from uuid import uuid4
from .options import capabilities, validate_options

TERMINAL = {'completed', 'failed', 'cancelled'}
ACTIVE = {'queued', 'running', 'cancelling', 'unknown'}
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
    stop: Event = field(default_factory=Event, repr=False)

    def public(self):
        return {k: v for k, v in vars(self).items() if k != 'stop'}


class Service:
    def __init__(self, settings, runner=None):
        self.settings = settings
        self.runner = runner
        self.changed = Condition()
        self.conversations = {}
        self.runs = {}

    def create(self):
        with self.changed:
            cid = str(uuid4())
            self.conversations[cid] = {'id': cid, 'revision': 0, 'runs': []}
            return self.snapshot(cid)

    def snapshot(self, cid):
        with self.changed:
            if cid not in self.conversations:
                raise RequestError(404, 'conversationMissing')
            c = self.conversations[cid]
            return {'id': cid, 'revision': c['revision'],
                    'runs': [self.runs[rid].public() for rid in c['runs']]}

    def update(self, run, **values):
        with self.changed:
            for k, v in values.items():
                setattr(run, k, v)
            self.conversations[run.conversation_id]['revision'] += 1
            self.changed.notify_all()

    def requested_settings(self, options):
        settings = self.settings.public()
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

    def start(self, cid, prompt, request_id, options=None):
        with self.changed:
            self.snapshot(cid)
            c = self.conversations[cid]
            settings = self.requested_settings(options)
            for rid in c['runs']:
                old = self.runs[rid]
                if old.request_id == request_id:
                    if old.prompt != prompt or old.settings != settings:
                        raise RequestError(409, 'requestConflict')
                    return old.public()
            if any(self.runs[rid].status in ACTIVE for rid in c['runs']):
                raise RequestError(409, 'runActive')
            run = Run(str(uuid4()), cid, request_id, prompt, settings)
            self.runs[run.id] = run
            c['runs'].append(run.id)
            self.update(run)
            Thread(target=self.work, args=(run,), daemon=True).start()
            return run.public()

    def work(self, run):
        self.update(run, status='running')
        try:
            if self.runner:
                self.runner.run(self, run)
            else:
                self.update(run, settings_status='fixture')
                begin = 0
                if run.prompt == '/markdown-stop':
                    begin = ANSWER.index('    return') + 12
                    self.update(run, text=ANSWER[:begin])
                    if run.stop.wait(20):
                        self.update(run, status='cancelled')
                        return
                step = 16 if run.prompt == '/markdown-slow' else 48
                for i in range(begin, len(ANSWER), step):
                    if run.stop.wait(.12):
                        self.update(run, status='cancelled')
                        return
                    self.update(run, text=ANSWER[:i + step])
                    if run.prompt == '/fixture-error' and i >= 48:
                        raise RuntimeError('fixture failure')
                self.update(run, status='completed')
        except Exception:
            # Exceptions from providers can contain request bodies or credentials.
            self.update(run, status='unknown' if run.session_id else 'failed',
                        error='remoteUnknown' if run.session_id else 'runFailed')

    def get_run(self, rid):
        with self.changed:
            if rid not in self.runs:
                raise RequestError(404, 'runMissing')
            return self.runs[rid]

    def cancel(self, rid):
        with self.changed:
            run = self.get_run(rid)
            if run.status == 'unknown' and not run.session_id:
                self.update(run, error='cancelUnconfirmed')
                return run.public()
            if run.status not in TERMINAL:
                run.stop.set()
                self.update(run, status='cancelling')
                if self.runner:
                    Thread(target=self.runner.cancel, args=(self, run), daemon=True).start()
            return run.public()

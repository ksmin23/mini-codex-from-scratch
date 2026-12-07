"""Durable, serialized text steering. No automatic input replay."""
from dataclasses import replace
from threading import Thread, Event
from uuid import uuid4
import sqlite3


class Steering:
    def steering_messages(self, run):
        with self.changed:
            return [m for m in self.store.messages(run.conversation_id) if m['intent'] == 'steering' and m['intended_run_id'] == run.id]

    def unsettled_steering(self, run):
        return any(m['delivery_state'] in ('prepared', 'sending', 'unknown') or
                   (m['delivery_state'] == 'accepted' and not m['actual_turn_id']) for m in self.steering_messages(run))

    def message_update(self, message, **values):
        from .service import now
        with self.changed:
            current = next(m for m in self.store.messages(message['conversation_id']) if m['id'] == message['id'])
            row = {**current, **values}
            c = {**self.conversations[row['conversation_id']]}
            c.update(revision=c['revision'] + 1, updated_at=now())
            self.store.update_message(c, row)
            self.conversations[c['id']] = c
            message.update(row)
            self.changed.notify_all()
            return dict(row)

    def steer(self, cid, rid, text, key, sid, tid):
        from .service import RequestError, now
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            raise RequestError(400, 'invalidInput')
        if not all(isinstance(v,str) and v for v in (rid,key,sid,tid)):
            raise RequestError(400, 'invalidInput')
        text = text.strip()
        with self.changed:
            self.snapshot(cid)
            self.goal_block_general(cid)
            run = self.get_run(rid)
            if run.delegation:raise RequestError(409,'delegationConflict')
            if run.skill:raise RequestError(409,'skillSteeringUnavailable')
            if run.conversation_id != cid:
                raise RequestError(409, 'steerTarget')
            existing = self.store.db.execute('SELECT data FROM messages WHERE submission_key=?', (key,)).fetchone()
            if existing:
                import json
                m = json.loads(existing[0])
                if (m['intent'],m['conversation_id'],m['intended_run_id'],m['text'],m['intended_session_id'],m['intended_turn_id']) != ('steering',cid,rid,text,sid,tid):
                    raise RequestError(409, 'requestConflict')
                return m  # Lookup only: never resubmit, even after a lost HTTP response.
            if run.status != 'running' or run.cancel_requested or not sid or not tid or (sid,tid) != (run.session_id,run.turn_id):
                raise RequestError(409, 'steerUnavailable')
            if run.coding_task and not (run.snapshot_transfer=='installed' and (run.public()['approval_state']=='confirmed' or run.settings_status=='fixture')):
                raise RequestError(409,'steerUnavailable')
            if self.unsettled_steering(run):
                raise RequestError(409, 'steerPending')
            self.reserve_budget_input(run,key)
            m = dict(id=str(uuid4()), conversation_id=cid, run_id=rid, sequence=len(self.store.messages(cid))+1,
                     text=text, intent='steering', submission_key=key, intended_run_id=rid,
                     intended_session_id=sid, intended_turn_id=tid, actual_run_id=None,
                     actual_session_id=None, actual_turn_id=None, actual_item_id=None,
                     delivery_state='prepared', incorporation_state='unconfirmed', incorporation_evidence=None,
                     created_at=now(), delivery_checked_at=None, incorporation_checked_at=None,
                     baseline_item_ids=[], attempts=[], error=None)
            c={**self.conversations[cid]}; c.update(revision=c['revision']+1, updated_at=now())
            self.store.save(c, message=m)  # Atomic commit precedes remote effects.
            self.conversations[cid]=c
            self.changed.notify_all()
        Thread(target=self.dispatch_steering, args=(run,m), daemon=True).start()
        return dict(m)

    def dispatch_steering(self, run, m):
        from .service import now
        try:
            if self.runner:
                self.runner.steer(self, run, m)
            else:
                with self.changed:
                    if run.status != 'running' or run.cancel_requested:
                        self.message_update(m, delivery_state='not_sent', error='steerEnded')
                        return
                    self.message_update(m, delivery_state='sending')
                self.message_update(m, delivery_state='accepted', actual_run_id=run.id,
                                    actual_session_id=run.session_id, actual_turn_id=run.turn_id,
                                    actual_item_id='fixture-' + m['id'], delivery_checked_at=now())
                # The fixture worker may have observed cancellation while delivery
                # was still in flight. Once linked, preserve that known outcome.
                with self.changed:
                    if run.cancel_requested and run.status == 'unknown' and run.last_confirmed_status in {'completed','failed','cancelled'} and not self.unsettled_steering(run):
                        self.update(run, status=run.last_confirmed_status, error=None)
        except sqlite3.Error:
            with self.changed:
                self.storage_error=True; self.changed.notify_all()
        except Exception:
            # A failed observation after 202 cannot undo established acceptance.
            state = m['delivery_state']
            delivery = 'not_sent' if state == 'prepared' else 'unknown' if state == 'sending' else state
            self.message_update(m, delivery_state=delivery,
                                error='steerEnded' if delivery == 'not_sent' else 'steerUnknown', delivery_checked_at=now())

    def fixture_steered(self, run):
        from .service import now
        with self.changed:
            messages = [m for m in self.steering_messages(run) if m['delivery_state']=='accepted']
            if not messages or run.prompt != '/steering':
                return False
            # Explicit deterministic fixture contract, never used as real API evidence.
            text='| Decision | Next action |\n|---|---|\n| Use streaming | Test recovery |'
            self.update(run, text=text, status='completed')
            for m in messages:
                self.message_update(m, incorporation_state='confirmed', incorporation_checked_at=now(),
                                    incorporation_evidence='fixture: output table contains Decision and Next action')
            return True

    def restore_steering(self):
        for run in list(self.runs.values()):
            for m in self.steering_messages(run):
                if m['delivery_state']=='prepared':
                    self.message_update(m, delivery_state='not_sent', error='notSubmitted')
                elif m['delivery_state']=='sending':
                    self.message_update(m, delivery_state='unknown', error='steerUnknown')

    def link_steering(self, run, m, item):
        from .service import now
        tid=item.get('turn_id')
        if not tid or not item.get('id'):
            return
        with self.changed:
            actual=next((r for r in self.runs.values() if (r.session_id,r.turn_id)==(run.session_id,tid)),None)
            if actual is None:
                actual=replace(run, id=str(uuid4()), request_id=m['submission_key'], prompt='', text='',
                               turn_id=tid, status='unknown', error='remoteUnknown', source='manual',
                               sequence=m['sequence'], cancel_requested=False, stop=Event(),
                               last_confirmed_status=None, last_checked_at=None, recovery_state='pending',
                               submission_state='submitted', baseline_turn_ids=[],attachments=[],artifacts=[],events=[],
                               progress_state='not_observed',progress_truncated=False,activity_usage=None,
                               artifact_state='pending' if run.environment_type=='openai_hosted' and not run.snapshot_id else 'not_requested',
                               artifact_error=None,attachment_upload_state='not_needed',previous_session_id=None,
                               snapshot_verification='pending' if run.snapshot_id else 'not_requested',snapshot_report=None)
            row={**m, 'actual_run_id':actual.id, 'actual_session_id':run.session_id,
                 'actual_turn_id':tid, 'actual_item_id':item['id'], 'delivery_state':'accepted',
                 'delivery_checked_at':now(), 'error':None}
            c={**self.conversations[run.conversation_id]}
            if actual.id not in c['runs']:
                c['runs']=[*c['runs'],actual.id]
            c.update(revision=c['revision']+1, updated_at=now())
            self.store.update_message(c,row,actual.public())
            self.runs[actual.id]=actual; self.conversations[c['id']]=c; m.update(row)
            if actual.budget and actual.id not in self.budget_clocks:
                self.arm_budget_clock(actual)
                if run.id in self.budget_clocks:self.budget_clocks[actual.id]=min(self.budget_clocks[actual.id],self.budget_clocks[run.id])
            self.changed.notify_all()
        if actual.id != run.id:
            self.recheck(actual.id)  # Query the raced Turn; never cancel unrelated work.

"""Durable reservation and submission for one bounded lab follow-up."""
import re
import time
import unicodedata
from uuid import uuid4

from .goal_output import select
from .goals import error, proposal, step_decision

PROFILE = 'app-collected-official-sources'
FIXTURE_REVIEW_SECONDS = 8


def normalized_action(value):
    return ' '.join(re.findall(r'[^\W_]+', unicodedata.normalize('NFKC', value).casefold()))


def disarm(goal, reason):
    contract = goal.get('auto_followup')
    if contract and contract['state'] in ('armed', 'reserved', 'consumed'):
        contract.update(state='disarmed', reason=reason)


class GoalReservations:
    def followup_validation_enabled(self):
        return False

    def bounded_followup_allowed(self):
        return not self.runner or self.followup_validation_enabled()

    def _followup_candidate(self, goal, *, check_progress=False):
        blocked = self.goal_gate(goal)
        if blocked:
            error(blocked)
        if (goal['state'] != 'awaiting_user' or goal['recovery_state'] != 'current'
                or goal['stop_at'] or len(goal['steps']) != 1):
            error('goalPolicy')
        step = goal['steps'][0]
        decision = step_decision(goal)
        run = self.foundation._run(step['run_id'], goal['conversation_id'])
        intent = step['intent']
        if run['status'] == 'unknown':
            error('goalResultUnknown')
        if (not decision or not decision['valid'] or decision['origin'] != 'model'
                or decision['proposed_status'] != 'continue'
                or not intent['remote_ref'] or not intent['turn_id'] or run['status'] != 'completed'
                or run['session_id'] != intent['remote_ref'] or run['turn_id'] != intent['turn_id']
                or decision['session_id'] != intent['remote_ref'] or decision['turn_id'] != intent['turn_id']
                or (run.get('mcp') or {}).get('servers') != []
                or (run.get('mcp') or {}).get('evidence_profile') != PROFILE
                or goal['tokens'] > 60000):
            error('goalPolicy')
        usage = ((run.get('activity_usage') or {}).get('values') or {}).get('total_tokens')
        if type(usage) is not int or usage < 0:
            error('goalUsageUnknown')
        # The Run can be committed before the Goal observer books its usage.
        # An older Goal snapshot cannot authorize a follow-up in that window.
        if usage > goal['usage'].get(run['id'], -1):
            error('goalUsageUnknown')
        expected = 'confirmed' if self.runner else 'fixture'
        if run['settings_status'] != expected or run['mcp']['status'] != expected:
            error('goalPolicy')
        from .service import Run
        try:
            raw, source = select(Run(**run))
            values = proposal(raw)
        except (ValueError, TypeError, RecursionError):
            error('goalProposal')
        recorded = decision.get('output_source', {})
        if (source.get('selection') != 'final_answer'
                or any(source.get(k) != recorded.get(k) for k in ('selection', 'item_id', 'text_hash'))
                or any(decision[k] != value for k, value in values.items())):
            error('goalProposal')
        action = normalized_action(values['next_action'])
        evidence = run['mcp'].get('evidence_hash')
        if check_progress:
            if not action or action == normalized_action(goal['objective']):
                error('goalRepeatedAction')
            if not isinstance(evidence, str) or not re.fullmatch('[0-9a-f]{64}', evidence):
                error('goalNoProgress')
        return {
            'action': action, 'evidence_hash': evidence,
            'session_id': intent['remote_ref'], 'source_turn_id': intent['turn_id'],
            'source_run_id': run['id'], 'decision_version': decision['version'],
            'source_item_id': source['item_id'], 'source_hash': source['text_hash'],
        }

    def prepare_fixture_followup(self, gid, expected_revision, *, user_opt_in):
        """Arm the bounded lab contract. Production cannot grant this permission."""
        if not self.bounded_followup_allowed() or user_opt_in is not True:
            error('goalAutoDisabled')
        with self.changed, self.foundation.transaction():
            goal = self.goal(gid)
            if type(expected_revision) is not int or goal['revision'] != expected_revision or goal.get('auto_followup'):
                error()
            binding = self._followup_candidate(goal)
            active = self.store.db.execute(
                """SELECT 1 FROM foundation_records WHERE kind='goal'
                   AND json_extract(data, '$.auto_followup.state') IN ('armed','reserved','consumed','submitting') LIMIT 1"""
            ).fetchone()
            if active:
                error('goalAutoDisabled')
            goal['auto_followup'] = {
                'version': 1, 'profile': PROFILE, 'state': 'armed',
                'generation': str(uuid4()), 'max_followups': 1,
                'opt_in_revision': expected_revision, 'eligible_revision': expected_revision + 1,
                'deadline_at': goal['deadline_at'], 'limits': dict(goal['limits']),
                'binding': binding, 'reservation': None,
                'not_before': time.time() + FIXTURE_REVIEW_SECONDS if self.goal_auto_fixture or self.followup_validation_enabled() else None,
            }
            self.goal_save(goal, preserve_followup=True)
            return goal['auto_followup']

    def reserve_fixture_followup(self, gid, generation):
        """Claim step two once. A reservation cannot submit a model input."""
        if not self.bounded_followup_allowed():
            error('goalAutoDisabled')
        with self.changed, self.foundation.transaction():
            goal = self.goal(gid)
            contract = goal.get('auto_followup')
            if (not contract or contract.get('version') != 1 or contract.get('profile') != PROFILE
                    or contract.get('max_followups') != 1 or contract.get('state') != 'armed'
                    or contract.get('reservation') is not None or contract.get('generation') != generation
                    or not isinstance(generation, str)):
                error('goalAutoDisabled')
            binding = self._followup_candidate(goal, check_progress=True)
            if (goal['revision'] != contract['eligible_revision'] or binding != contract['binding']
                    or goal['deadline_at'] != contract['deadline_at'] or goal['limits'] != contract['limits']):
                error()
            # The Run and its input slot are saved when the claim is consumed.
            reservation = {'id': str(uuid4()), 'sequence': 2, 'at': time.time(), **binding}
            contract.update(state='reserved', reservation=reservation, eligible_revision=goal['revision'] + 1)
            self.goal_save(goal, preserve_followup=True)
            return reservation

    def validate_fixture_reservation(self, goal, reservation_id):
        contract = goal.get('auto_followup') or {}
        reservation = contract.get('reservation') or {}
        if (contract.get('state') != 'reserved' or reservation.get('id') != reservation_id
                or goal['revision'] != contract.get('eligible_revision')):
            error('goalAutoDisabled')
        if self._followup_candidate(goal, check_progress=True) != contract['binding']:
            error('goalProposal')

    def consume_fixture_followup(self, gid, reservation_id):
        """Use the common Goal action transaction without starting a worker."""
        if not self.bounded_followup_allowed():
            error('goalAutoDisabled')
        with self.changed:
            goal = self.goal(gid)
            contract = goal.get('auto_followup') or {}
            reservation = contract.get('reservation') or {}
            if not isinstance(reservation_id, str) or reservation.get('id') != reservation_id:
                error('goalAutoDisabled')
            # A stable action payload lets simultaneous consumers safely replay
            # the saved response while the SQL transaction creates only one Run.
            body = {'action': 'continue', 'expected_revision': contract['eligible_revision'],
                    'decision_version': reservation['decision_version'], 'request_id': reservation_id}
            result = self.goal_action(gid, body, fixture_reservation=reservation_id)
            return result['steps'][-1]['run_id']

    def begin_bounded_submission(self, run, baseline, *, confirmed_session=None):
        """Revalidate and commit the one-way submission fence under SQLite's write lock."""
        if not self.bounded_followup_allowed():
            error('goalAutoDisabled')
        with self.foundation.transaction():
            goal = self.goal(run.goal_id)
            contract = goal.get('auto_followup') or {}
            row = self.foundation._run(run.id, goal['conversation_id'])
            if (contract.get('state') != 'consumed' or contract.get('run_id') != run.id
                    or goal['state'] != 'running' or goal['recovery_state'] != 'current'
                    or row['source'] != ('validation_auto_continue' if self.runner else 'fixture_auto_continue')
                    or row['status'] != 'queued'
                    or row['submission_state'] != 'prepared'
                    or row['cancel_requested'] or run.stop.is_set()):
                error('goalAutoDisabled')
            step = goal['steps'][-1]
            if (len(goal['steps']) != 2 or step['run_id'] != run.id
                    or step['intent']['remote_ref'] != contract['binding']['session_id']
                    or goal['deadline_at'] != contract['deadline_at'] or goal['limits'] != contract['limits']):
                error('goalPolicy')
            # The first-step gate checks capacity for step two. It has already
            # been reserved here, so evaluate it with only the earlier slot.
            prior = {**goal, 'state': 'awaiting_user', 'steps': goal['steps'][:1],
                     'reserved': {**goal['reserved'], 'steps': goal['reserved']['steps'] - 1,
                                  'inputs': goal['reserved']['inputs'] - 1}}
            if self._followup_candidate(prior, check_progress=True) != contract['binding']:
                error('goalProposal')
            fields = {'status': 'running', 'submission_state': 'submitting',
                      'baseline_turn_ids': sorted(baseline)}
            if self.runner:
                first = self.foundation._run(contract['binding']['source_run_id'], goal['conversation_id'])
                budget, prior_budget = row.get('budget'), first.get('budget')
                policy = (budget or {}).get('session_policy')
                settings, spend = self.check_validation_session(run, confirmed_session, contract['binding']['session_id'])
                if (not budget or not prior_budget or not policy
                        or policy != prior_budget.get('session_policy')
                        or prior_budget['confirmation'] != 'confirmed' or type(spend.get('limit')) is not int
                        or spend['limit'] != policy['spend_limit_cents']
                        or budget['reason'] or prior_budget['reason'] or budget['input_keys']
                        or set(baseline) != {contract['binding']['source_turn_id']}
                        or time.time() >= budget['deadline_at']):
                    error('goalPolicy')
                keys = set(prior_budget['input_keys'])
                if (len(keys) != 1 or len(keys) >= policy['max_inputs']
                        or goal['tokens'] >= policy['token_limit']
                        or any(b['session_tokens'] is not None and b['session_tokens'] >= policy['token_limit']
                               or b['consumed_cents'] is not None and b['consumed_cents'] >= policy['spend_limit_cents']
                               for b in (budget, prior_budget))):
                    error('goalLimit')
                from .budgets import token_total
                consumed = spend.get('consumed')
                total = token_total(confirmed_session.get('usage'))
                if (type(consumed) is int and consumed >= policy['spend_limit_cents']
                        or type(total) is int and total >= policy['token_limit']):
                    error('goalLimit')
                observed_budget = {'checked_at':time.time()}
                for key, value in [('session_tokens', total), ('consumed_cents', consumed)]:
                    known = [v for v in (budget[key], prior_budget[key], value) if type(v) is int and v >= 0]
                    if known:
                        observed_budget[key] = max(known)
                fields.update(session_id=contract['binding']['session_id'], confirmed_settings=settings,
                              settings_status='confirmed', mcp={**row['mcp'], 'status':'confirmed'},
                              budget={**budget, **observed_budget, 'confirmation':'confirmed', 'input_keys':[run.id],
                                      'session_inputs':len(keys) + 1})
            conversation = self.foundation._conversation(goal['conversation_id'])
            conversation['revision'] += 1
            self.store._save(conversation, {**row, **fields})
            step['intent']['state'] = 'submitting'
            contract['state'] = 'submitting'
            self.goal_save(goal, preserve_followup=True)
        for key, value in fields.items():
            setattr(run, key, value)
        self.conversations[conversation['id']] = conversation
        self.changed.notify_all()

    def check_validation_session(self, run, session, session_id):
        from .options import agent_options
        if not isinstance(session, dict) or session.get('id') != session_id or session.get('status') != 'idle':
            error('goalPolicy')
        agent = session.get('agent') or {}
        if not isinstance(agent, dict):
            error('goalPolicy')
        requested = agent_options(run.settings)
        reasoning = agent.get('reasoning')
        effort = reasoning.get('effort') if isinstance(reasoning, dict) else None
        compaction = agent.get('compaction')
        async_compaction = compaction.get('async') if isinstance(compaction, dict) else None
        if type(async_compaction) is not bool:
            async_compaction = None
        if (not self.confirm_goal_environment(run, session)
                or agent.get('model') != requested['model']
                or agent.get('service_tier') != requested['service_tier']
                or run.settings['model_reasoning_effort'] is not None and effort != run.settings['model_reasoning_effort']
                or 'compaction_async' in run.settings and async_compaction != run.settings['compaction_async']):
            error('goalPolicy')
        spend = session.get('spend_control')
        if not isinstance(spend, dict):
            error('goalPolicy')
        return {'model':agent['model'], 'service_tier':agent['service_tier'],
                'model_reasoning_effort':effort, 'compaction_async':async_compaction}, spend

    def submit_fixture_followup(self, gid, run_id, send):
        """Drive the same submission boundary with an injected fixture transport."""
        from .service import Run
        with self.changed:
            goal = self.goal(gid)
            if self.runner or (goal.get('auto_followup') or {}).get('run_id') != run_id:
                error('goalAutoDisabled')
            run = Run(**self.foundation._run(run_id, goal['conversation_id']))
            binding = goal['auto_followup']['binding']
            self.begin_followup_submission(run, [binding['source_turn_id']])
            self.runs[run.id] = run
        try:
            return send(binding['session_id'], run.prompt, idempotency_key=run.id)
        except Exception:
            self.record_followup_submission_loss(gid, run_id)
            raise

    def record_followup_submission_loss(self, gid, run_id):
        # A second connection may have cancelled or recovered this Run while
        # the transport was in flight. Merge with persisted state, not its copy.
        from .service import Run, now
        with self.changed:
            with self.foundation.transaction():
                goal = self.goal(gid)
                row = self.foundation._run(run_id, goal['conversation_id'])
                if row['status'] not in ('running', 'cancelling') or row['submission_state'] != 'submitting':
                    return
                conversation = self.foundation._conversation(goal['conversation_id'])
                conversation['revision'] += 1
                conversation['updated_at'] = now()
                row.update(status='unknown', error='remoteUnknown', recovery_state='pending')
                self.store._save(conversation, row)
                goal['steps'][-1]['intent']['state'] = 'unknown'
                if goal['state'] == 'running':
                    goal.update(state='awaiting_user', reason='goalResultUnknown')
                self.goal_save(goal)
            self.runs[run_id] = Run(**row)
            self.conversations[conversation['id']] = conversation
            self.changed.notify_all()

    def dispatch_fixture_followup(self, gid, generation, send):
        return self.dispatch_bounded_followup(gid, generation, lambda rid: self.submit_fixture_followup(gid, rid, send))

    def dispatch_bounded_followup(self, gid, generation, submit):
        """Advance an explicitly armed lab Goal once through the durable phases."""
        from .service import RequestError
        if not self.bounded_followup_allowed():
            error('goalAutoDisabled')
        try:
            with self.changed:
                goal = self.goal(gid)
                contract = goal.get('auto_followup') or {}
                state = contract.get('state')
                if contract.get('generation') != generation or state not in ('armed', 'reserved', 'consumed'):
                    error('goalAutoDisabled')
                if state == 'armed':
                    self.reserve_fixture_followup(gid, generation)
                    contract = self.goal(gid)['auto_followup']
                run_id = self.consume_fixture_followup(gid, contract['reservation']['id'])
            return submit(run_id)
        except RequestError as exc:
            if exc.code in ('goalRepeatedAction', 'goalNoProgress', 'goalResultUnknown', 'goalProposal'):
                self.hold_fixture_followup(gid, generation, exc.code)
            raise

    def retire_prepared_fixture_run(self, goal, reason):
        """Update a consumed claim's queued Run inside the caller's transaction."""
        from .service import Run, now
        contract = goal['auto_followup']
        row = self.foundation._run(contract['run_id'], goal['conversation_id'])
        if row['status'] != 'queued' or row['submission_state'] != 'prepared':
            error('goalAutoDisabled')
        conversation = self.foundation._conversation(goal['conversation_id'])
        conversation['revision'] += 1
        conversation['updated_at'] = now()
        row.update(status='cancelled', error=reason)
        self.store._save(conversation, row)
        goal['steps'][-1]['intent']['terminal'] = True
        return Run(**row), conversation

    def hold_fixture_followup(self, gid, generation, reason):
        """Retire an invalid, unsubmitted claim without changing its reservation history."""
        with self.changed:
            retired = None
            with self.foundation.transaction():
                goal = self.goal(gid)
                contract = goal.get('auto_followup') or {}
                if (contract.get('generation') != generation
                        or contract.get('state') not in ('armed', 'reserved', 'consumed')):
                    return
                if contract['state'] == 'consumed':
                    retired = self.retire_prepared_fixture_run(goal, reason)
                disarm(goal, reason)
                goal.update(state='awaiting_user', reason=reason)
                self.goal_save(goal)
            if retired is not None:
                run, conversation = retired
                self.runs[run.id] = run
                self.conversations[conversation['id']] = conversation
            self.changed.notify_all()

    def allow_fixture_followup(self, gid, body):
        if not (self.goal_auto_fixture or self.followup_validation_enabled()) or body.get('user_opt_in') is not True:
            error('goalAutoDisabled')
        return self.prepare_fixture_followup(gid, body.get('expected_revision'), user_opt_in=True)

    def tick_fixture_followups(self):
        from .service import RequestError
        if not self.goal_auto_fixture or self.runner:
            return
        with self.changed:
            due = [
                (goal['id'], contract['generation'])
                for cid in self.conversations
                for goal in self.goal_rows(cid)
                if (contract := goal.get('auto_followup')) and contract.get('not_before') is not None
                and contract['not_before'] <= time.time()
                and contract['state'] in ('armed', 'reserved', 'consumed')
            ]
        for gid, generation in due:
            try:
                self.dispatch_fixture_followup(gid, generation, self.send_fixture_goal_followup)
            except RequestError:
                # A concurrent action can revoke, consume, or hold this claim.
                continue

    def send_fixture_goal_followup(self, session_id, prompt, *, idempotency_key):
        run = self.get_run(idempotency_key)
        self.update(run, session_id=session_id)
        self.fixture_goal(run)

"""G1 durable, user-driven goals. No autonomous dispatcher or hidden planner.

One versioned goal JSON owns steps, intents, proposals and usage; the existing
SQLite transaction commits it with the Run and message before starting a worker.
"""
from copy import deepcopy
import hashlib
import json
import time
import sqlite3
from threading import Thread
from uuid import uuid4
from .foundation import encoded
from .mcp import select, digest, tools
from .budgets import new_budget

DEFAULTS={'steps':2,'inputs':2,'sessions':1,'tokens':120000,'seconds':600,'reads':40,'subscriptions':4}
TERMINAL={'completed','failed','cancelled'}


def error(code='goalConflict', status=409):
    from .service import RequestError
    raise RequestError(status,code)


def text(value, maximum=4000):
    if not isinstance(value,str) or not value.strip() or len(value)>maximum:error('goalInvalid',400)
    return value.strip()


def limits(value):
    if not isinstance(value,dict) or set(value)!=set(DEFAULTS):error('goalInvalid',400)
    if any(type(v)is not int or not 1<=v<=DEFAULTS[k] for k,v in value.items()) or value['reads']<9:error('goalInvalid',400)
    return deepcopy(value)


def step_decision(g,run_id=None):
    rid=run_id or (g['steps'][-1]['run_id'] if g['steps'] else None)
    return next((d for d in reversed(g['decisions']) if d['source_run_id']==rid),None)


def history_conflict(g):
    return any((d:=step_decision(g,s['run_id'])) is not None and not d['valid'] for s in g['steps'][:-1])


def proposal(raw):
    if not isinstance(raw,str) or len(raw.encode())>16384:raise ValueError()
    value=json.loads(raw)
    if not isinstance(value,dict) or set(value)!={'summary','proposed_status','next_action','expected_outcome'}:raise ValueError()
    if value['proposed_status'] not in {'continue','review_complete','needs_user'}:raise ValueError()
    for k in ('summary','next_action','expected_outcome'):
        if not isinstance(value[k],str) or len(value[k])>4000:raise ValueError()
    if not value['summary'].strip() or value['proposed_status']=='continue' and not value['next_action'].strip():raise ValueError()
    return value


class Goals:
    goal_auto_fixture = False

    def goal_rows(self,cid):
        rows=self.foundation.rows(cid,'goal')
        selected=[g for g in rows if g.get('origin')=='user-g1' and g.get('adapter_kind')==('live' if self.runner else 'fixture-g1')]
        if any(g.get('record_version')!=1 for g in selected):raise sqlite3.DatabaseError('unsupported goal record version')
        return selected

    def goal(self,gid):
        g=self.foundation.read(gid,'goal')
        if g.get('origin')!='user-g1' or g.get('record_version')!=1 or g.get('adapter_kind')!=('live' if self.runner else 'fixture-g1'):error('goalMissing',404)
        return g

    def goal_namespace(self,run):
        if not run.goal_id:return True
        with self.changed:g=self.foundation.read(run.goal_id,'goal')
        return g.get('record_version')==1 and g.get('origin')=='user-g1' and g.get('adapter_kind')==('live' if self.runner else 'fixture-g1')

    def goal_snapshot(self,cid):
        with self.changed:
            self.snapshot(cid)
            return {'goals':self.goal_rows(cid),'automatic_dispatch':False,'fixture_auto_followup':bool(self.goal_auto_fixture and not self.runner),'validation_auto_followup':self.followup_validation_enabled(),'defaults':DEFAULTS,'fixture':not bool(self.runner)}

    def goal_save(self,g, *, preserve_followup=False):
        from .goal_reservation import disarm
        if not preserve_followup:disarm(g, 'goal_changed')
        g['revision']+=1;g['last_clock']=max(g['last_clock'],time.time())
        self.foundation.put('goal',g)

    def goal_block_general(self,cid):
        if any(g.get('origin')=='user-g1' and g['state'] not in TERMINAL for g in self.foundation.rows(cid,'goal')):error('goalManaged')

    def goal_create(self,cid,body):
        payload=['g1-create',cid,body]
        def op():
            c=self.foundation._conversation(cid)
            if c['runs'] or c.get('internal_parent_run_id') or any(g.get('origin')=='user-g1' for g in self.foundation.rows(cid,'goal')):error('goalNewConversation')
            if body.get('mode','manual')!='manual':error('goalAutoDisabled')
            selected=select(self.settings,['openai_docs'])
            cap=limits(body.get('limits',DEFAULTS))
            if self.settings.budget_max_session_inputs<2:error('goalPolicy')
            now=time.time()
            g={'id':str(uuid4()),'conversation_id':cid,'project_id':c['project_id'],'origin':'user-g1','record_version':1,
               'adapter_kind':'live' if self.runner else 'fixture-g1','fixture':not bool(self.runner),'mode':'manual',
               'objective':text(body.get('objective')),'completion_criteria':text(body.get('completion_criteria')),
               'constraints':text(body.get('constraints')),'state':'draft','reason':None,'revision':0,'definition_revision':1,
               'policy':{'settings':self.requested_settings(None),'mcp':selected,'environment':'none','multi_agent':False},
               'created_at':now,'deadline_at':now+cap['seconds'],'last_clock':now,'limits':cap,'tokens':0,
               'reserved':{'steps':0,'inputs':0,'sessions':0},'reads':0,'subscriptions':0,'cancel_attempts':0,'stop_at':None,
               'steps':[],'decisions':[],'usage':{},'audit':[],'recovery_state':'current'}
            self.foundation.put('goal',g);return g
        with self.changed:return self.foundation._request(body.get('request_id'),payload,op)

    def goal_gate(self,g,dispatch=True):
        if g['record_version']!=1:return 'goalPolicy'
        if self.clock_backwards(g):return 'goalClock'
        for step in g['steps']:
            i=step['intent']
            if i['state'] in ('prepared','submitting','unknown') or not i['terminal']:return 'goalResultUnknown'
            if not i['usage_known']:return 'goalUsageUnknown'
        if history_conflict(g):return 'goalHistoryConflict'
        # A Run save may commit just before its Goal observer/version update.
        # Read every prior model source from the transaction's durable rows too.
        from .service import RequestError
        for step in g['steps'][:-1]:
            d=step_decision(g,step['run_id'])
            if d:
                try:self.goal_validate_decision(g,d)
                except RequestError:return 'goalHistoryConflict'
        if select(self.settings,['openai_docs'])!=g['policy']['mcp'] or self.requested_settings(None)!=g['policy']['settings']:return 'goalPolicy'
        if not dispatch:return None
        if time.time()>=g['deadline_at']:return 'goalDeadline'
        if g['tokens']>=g['limits']['tokens'] or g['reads']>=g['limits']['reads']-8 or g['subscriptions']>=g['limits']['subscriptions']:return 'goalLimit'
        if any(g['reserved'][k]>=g['limits'][k] for k in ('steps','inputs')):return 'goalLimit'
        if not g['steps'] and g['reserved']['sessions']>=g['limits']['sessions']:return 'goalLimit'
        return None

    def clock_backwards(self,g):
        anchor=self.foundation.anchor
        return time.time()+1<max(g['last_clock'],anchor[0]+time.monotonic()-anchor[1])

    def goal_action(self,gid,body, *, fixture_reservation=None):
        from .service import Run,now
        launch=[];cancel=[];retired=[]
        if fixture_reservation is not None and (not self.bounded_followup_allowed() or body.get('action') != 'continue'):
            error('goalAutoDisabled')
        def op():
            g=self.goal(gid)
            if type(body.get('expected_revision'))is not int or body['expected_revision']!=g['revision']:error()
            a=body.get('action')
            if g['state'] in TERMINAL:error()
            if a=='update_draft':
                if g['state']!='draft':error()
                for key in ('objective','completion_criteria','constraints'):g[key]=text(body.get(key))
                g['definition_revision']+=1
            elif a in ('start','continue'):
                if fixture_reservation is not None:
                    self.validate_fixture_reservation(g, fixture_reservation)
                if a=='start' and g['state']!='draft' or a=='continue' and g['state'] not in ('awaiting_user','paused_user','paused_budget'):error()
                blocked=self.goal_gate(g)
                if blocked:
                    g.update(state='awaiting_user' if blocked in ('goalResultUnknown','goalHistoryConflict') else 'paused_budget',reason=blocked)
                    self.goal_save(g);return g
                decision=None
                if a=='continue':
                    decision=step_decision(g)
                    if decision:self.goal_validate_decision(g,decision)
                    if not decision or body.get('decision_version')!=decision['version'] or not decision['valid'] or decision['proposed_status']!='continue':error('goalProposal')
                c=self.foundation._conversation(g['conversation_id'])
                # The DB, not an in-memory Run list, is the concurrency authority.
                if any(json.loads(r[0])['status'] not in TERMINAL for r in self.store.db.execute('SELECT data FROM runs WHERE conversation_id=?',(c['id'],))):error('runActive')
                sid=g['steps'][-1]['intent']['remote_ref'] if g['steps'] else None
                if g['steps'] and not sid:error('goalResultUnknown')
                prompt=decision['next_action'] if decision else g['objective']
                seq=len(g['steps'])+1;step_id=str(uuid4())
                tool_instruction = ('Use the saved official evidence in this Session without search or other tools. '
                                    if fixture_reservation is not None else 'Perform only this step using OpenAI Docs search. ')
                instruction=('G1 user-managed goal. '+tool_instruction+'Never delegate, execute code or change scope. '
                    'Goal data: '+encoded({k:g[k] for k in ('objective','completion_criteria','constraints')})+
                    '\nStep '+str(seq)+': '+prompt+'\nReturn ONLY JSON, no fences: {"summary":"facts with official source URLs",'
                    '"proposed_status":"continue or review_complete or needs_user","next_action":"one next prompt, empty if complete",'
                    '"expected_outcome":"what the next step achieves"}. First step should propose a necessary follow-up; do not declare whole goal complete prematurely.')
                run=Run(str(uuid4()),c['id'],body['request_id'],instruction,deepcopy(g['policy']['settings']),
                        source='user_start' if a=='start' else 'user_continue',sequence=len(self.store.messages(c['id']))+1,
                        goal_id=g['id'],goal_step_id=step_id,
                        goal_output={'version':1,'messages':{},'conflict':False} if self.runner else None)
                if fixture_reservation is not None:
                    run.source='validation_auto_continue' if self.runner else 'fixture_auto_continue'
                run.mcp_selection=['openai_docs'];run.mcp={'servers':deepcopy(g['policy']['mcp']),'status':'requested','checked_at':None}
                if fixture_reservation is not None:
                    run.mcp_selection=[]
                    run.mcp['servers']=[]
                    g['auto_followup'].update(state='consumed', run_id=run.id)
                run.budget=new_budget(self.settings,fixture=not bool(self.runner))
                if run.budget:
                    run.budget['deadline_at']=min(run.budget['deadline_at'],g['deadline_at'],time.time()+120)
                    run.budget['limits']['run_token_limit']=min(run.budget['limits']['run_token_limit'],80000,g['limits']['tokens']-g['tokens'])
                intent={'id':str(uuid4()),'state':'prepared','remote_ref':sid,'turn_id':None,'terminal':False,'usage_known':False,'request_id':body['request_id']}
                step={'id':step_id,'sequence':seq,'run_id':run.id,'decision_version':decision['version'] if decision else None,
                      'source':run.source,'created_at':time.time(),'intent':intent}
                if g['steps']:g['steps'][-1]['stop_at']=g['stop_at']
                g['stop_at']=None
                g['steps'].append(step)
                for k in ('steps','inputs'):g['reserved'][k]+=1
                if not sid:g['reserved']['sessions']+=1
                g.update(state='running',reason=None,recovery_state='current')
                c.update(runs=[*c['runs'],run.id],revision=c['revision']+1,updated_at=now(),title=c['title'] or g['objective'][:60],mcp_selection=['openai_docs'])
                message={'id':str(uuid4()),'conversation_id':c['id'],'run_id':run.id,'sequence':run.sequence,'text':prompt,
                         'intent':'goal','submission_key':body['request_id'],'source':run.source,'goal_id':gid,'goal_step_id':step_id,
                         'intended_run_id':run.id,'intended_session_id':sid,'intended_turn_id':None,'actual_run_id':None,'actual_session_id':None,
                         'actual_turn_id':None,'delivery_state':'prepared','incorporation_state':'unconfirmed','incorporation_evidence':None,
                         'created_at':now(),'delivery_checked_at':None,'incorporation_checked_at':None}
                self.store._save(c,run.public(),message)
                launch.append((run,c))
            elif a=='retry_prepared':
                # Only a definitely unsent existing step can be adopted. No new
                # reservation or intent, and never a submitting/unknown replay.
                if not g['steps'] or g['state'] in TERMINAL:error()
                step=g['steps'][-1];row=self.foundation._run(step['run_id'],g['conversation_id']);run=Run(**row)
                if run.source in ('fixture_auto_continue','validation_auto_continue'):error('goalAutoDisabled')
                if run.status not in ('failed','cancelled') or run.submission_state!='prepared' or step['intent']['state']!='prepared' or run.turn_id or (run.budget or {}).get('input_keys'):error('goalResultUnknown')
                if g['tokens']>=g['limits']['tokens'] or g['reads']>=g['limits']['reads']-8 or any(not x['intent']['terminal'] or not x['intent']['usage_known'] for x in g['steps'][:-1]) or time.time()>=g['deadline_at'] or self.clock_backwards(g) or self.requested_settings(None)!=g['policy']['settings'] or select(self.settings,['openai_docs'])!=g['policy']['mcp']:error('goalPolicy')
                run.budget=new_budget(self.settings,fixture=not bool(self.runner))
                if run.budget:
                    run.budget['deadline_at']=min(run.budget['deadline_at'],g['deadline_at'],time.time()+120)
                    run.budget['limits']['run_token_limit']=min(run.budget['limits']['run_token_limit'],80000,g['limits']['tokens']-g['tokens'])
                run.status='queued';run.error=None;run.cancel_requested=False;run.recovery_state='current'
                step['intent']['terminal']=False
                step['previous_stop_at']=g['stop_at'];g['stop_at']=None
                c=self.foundation._conversation(g['conversation_id']);c['revision']+=1
                self.store._save(c,run.public());g.update(state='running',reason=None);launch.append((run,c))
            elif a=='fixture_auto_revoke':
                if not (self.goal_auto_fixture and not self.runner or self.followup_validation_enabled()):error('goalAutoDisabled')
                contract=g.get('auto_followup') or {}
                if contract.get('state') not in ('armed','reserved','consumed'):error('goalAutoDisabled')
                if contract['state']=='consumed':
                    retired.append(self.retire_prepared_fixture_run(g, 'goalAutoRevoked'))
                g.update(state='paused_user',reason='goalAutoRevoked')
            elif a in ('pause','cancel'):

                g.update(state='paused_user' if a=='pause' else 'stopping',reason='goalPaused' if a=='pause' else 'goalCancelled')
                if a=='cancel':
                    g['stop_at']=g['stop_at'] or time.time()
                    if not g['steps']:g['state']='cancelled'
                    else:cancel.append(g['steps'][-1]['run_id'])
            elif a in ('revise_proposal','confirm_complete'):
                if g['state'] not in ('awaiting_user','paused_user','paused_budget'):error()
                blocked=self.goal_gate(g,False)
                if blocked:error(blocked)
                if a=='revise_proposal':
                    old=step_decision(g)
                    if not old:error('goalProposal')
                    if body.get('decision_version')!=old['version']:error('goalProposal')
                    try:value=proposal(encoded(body.get('proposal')))
                    except (ValueError,TypeError,RecursionError):error('goalInvalid',400)
                    self.goal_decision(g,Run(**self.foundation._run(old['source_run_id'],g['conversation_id'])),value,'user_review')
                    g.update(state='awaiting_user',reason='goalContinue')
                else:
                    d=step_decision(g)
                    if d:self.goal_validate_decision(g,d)
                    if not d or not d['valid'] or d['proposed_status']!='review_complete' or body.get('decision_version')!=d['version']:error('goalProposal')
                    g.update(state='completed',reason=None)
            elif a=='update_limits':
                if g['state'] not in ('paused_user','paused_budget'):error()
                value=limits(body.get('limits'))
                # Definition deadline remains anchored to creation, never to this request.
                g['limits']=value;g['deadline_at']=g['created_at']+value['seconds']
            else:error('goalInvalid',400)
            g['audit'].append({'action':a,'request_id':body['request_id'],'at':time.time()})
            self.goal_save(g,preserve_followup=fixture_reservation is not None);return g
        with self.changed:
            result=self.foundation._request(body.get('request_id'),['g1-action',gid,body,fixture_reservation] if fixture_reservation is not None else ['g1-action',gid,body],op)
            for run,c in launch:
                self.runs[run.id]=run;self.conversations[c['id']]=c
                if run.budget:self.arm_budget_clock(run)
            for run,c in retired:
                self.runs[run.id]=run;self.conversations[c['id']]=c
            self.changed.notify_all()
        if fixture_reservation is not None:
            return result
        for run,c in launch:Thread(target=self.work,args=(run,),daemon=True).start()
        with self.changed:
            durable=self.goal(gid)
            if durable['state']=='stopping' and durable['steps']:cancel.append(durable['steps'][-1]['run_id'])
        for rid in set(cancel):self.cancel(rid,reason='goal_cancel');self.goal_observe(self.runs[rid])
        return result

    def begin_followup_submission(self, run, baseline, *, confirmed_session=None):
        """Persist the submitting boundary before calling the continuation transport."""
        with self.changed:
            if run.source in ('fixture_auto_continue', 'validation_auto_continue'):
                self.begin_bounded_submission(run, baseline, confirmed_session=confirmed_session)
            else:
                if run.stop.is_set():
                    self.update(run, status='cancelled')
                    return False
                self.authorize_budget_input(run, run.id)
                self.update(run, baseline_turn_ids=sorted(baseline), submission_state='submitting')
        return True

    def goal_validate_decision(self,g,d):
        if d['origin']!='model':return
        from .service import Run
        from .goal_output import select
        run=Run(**self.foundation._run(d['source_run_id'],g['conversation_id']))
        if run.goal_output is not None:
            try:
                raw,source=select(run);proposal(raw)
                if source.get('text_hash')!=d.get('output_source',{}).get('text_hash'):error('goalProposal')
            except (ValueError,TypeError,RecursionError):error('goalProposal')

    def goal_proposal(self,run):
        from .goal_output import select
        raw,_=select(run)
        return proposal(raw)

    def goal_decision(self,g,run,value,origin='model'):
        d={**value,'id':str(uuid4()),'version':len(g['decisions'])+1,'definition_revision':g['definition_revision'],'origin':origin,
           'source_run_id':run.id,'session_id':run.session_id,'turn_id':run.turn_id,'raw_hash':hashlib.sha256(run.text.encode()).hexdigest(),
           'valid':True,'at':time.time()}
        if origin=='model':
            from .goal_output import select
            try:_,d['output_source']=select(run)
            except ValueError:d['output_source']={'selection':'unavailable'}
        g['decisions'].append(d)

    def goal_observe(self,run):
        if not run.goal_id:return
        with self.changed,self.foundation.transaction():
            g=self.goal(run.goal_id);step=next(s for s in g['steps'] if s['id']==run.goal_step_id);i=step['intent']
            old=encoded(g)
            submitted=run.submission_state in ('submitting','submitted')
            i.update(state='submitted' if run.session_id and run.turn_id else 'unknown' if run.status=='unknown' or submitted else 'prepared',
                     remote_ref=run.session_id or i['remote_ref'],turn_id=run.turn_id,terminal=run.status in TERMINAL)
            n=(run.activity_usage or {}).get('values',{}).get('total_tokens')
            if type(n)is int and n>=0:
                g['usage'][run.id]=max(n,g['usage'].get(run.id,0));g['tokens']=sum(g['usage'].values());i['usage_known']=True
            output_ready=run.goal_output is None or any(m.get('phase')=='final_answer' for m in run.goal_output.get('messages',{}).values()) or run.goal_output.get('conflict',False)
            if output_ready and run.status=='completed' and i['usage_known'] and run.settings_status==('confirmed' if self.runner else 'fixture') and (run.mcp or {}).get('status')==('confirmed' if self.runner else 'fixture') and not any(d['source_run_id']==run.id for d in g['decisions']):
                try:self.goal_decision(g,run,self.goal_proposal(run))
                except (ValueError,TypeError,RecursionError):
                    self.goal_decision(g,run,{'summary':'','proposed_status':'needs_user','next_action':'','expected_outcome':''});g['decisions'][-1]['valid']=False
            prior=next((d for d in reversed(g['decisions']) if d['source_run_id']==run.id),None)
            if prior and prior['valid'] and prior['origin']=='model' and run.goal_output is not None:
                try:self.goal_proposal(run)
                except (ValueError,TypeError,RecursionError):
                    # Preserve the earlier version, but supersede it with an
                    # explicit hold if late history makes its source ambiguous.
                    self.goal_decision(g,run,{'summary':'','proposed_status':'needs_user','next_action':'','expected_outcome':''})
                    g['decisions'][-1]['valid']=False
            if g['steps'][-1]['run_id']==run.id:
                unsent=run.status in ('failed','cancelled') and run.submission_state=='prepared' and not run.turn_id and not (run.budget or {}).get('input_keys')
                if g['state']=='stopping':
                    if i['terminal'] and (run.session_id and run.turn_id or not submitted):g['state']='cancelled'
                elif unsent and g['state'] not in TERMINAL|{'paused_user'} and time.time()<g['deadline_at']:g.update(state='awaiting_user',reason='goalNotSubmitted')
                elif g['state'] not in TERMINAL and g['state']!='paused_user' and not (g['state']=='paused_budget' and g['reason'] in ('goalDeadline','goalLimit')):
                    if run.status=='failed' and run.submission_state=='prepared' and not run.turn_id:g.update(state='awaiting_user',reason='goalNotSubmitted')
                    elif run.status=='unknown':g.update(state='awaiting_user',reason='goalResultUnknown')
                    elif run.status in TERMINAL:
                        if not i['usage_known']:g.update(state='paused_budget',reason='goalUsageUnknown')
                        elif run.status!='completed':g.update(state='failed',reason='goalRunFailed')
                        elif run.settings_status!=('confirmed' if self.runner else 'fixture') or (run.mcp or {}).get('status')!=('confirmed' if self.runner else 'fixture'):g.update(state='paused_budget',reason='goalPolicy')
                        else:
                            existing=next((d for d in reversed(g['decisions']) if d['source_run_id']==run.id),None)
                            if not existing and output_ready:
                                try:self.goal_decision(g,run,self.goal_proposal(run))
                                except (ValueError,TypeError,RecursionError):
                                    self.goal_decision(g,run,{'summary':'','proposed_status':'needs_user','next_action':'','expected_outcome':''});g['decisions'][-1]['valid']=False
                            d=existing or (g['decisions'][-1] if output_ready else {'valid':False});g.update(state='awaiting_user',reason='goalCompleteReview' if d['valid'] and d['proposed_status']=='review_complete' else 'goalContinue' if d['valid'] and d['proposed_status']=='continue' else 'goalProposal')
            if g['state']=='awaiting_user' and history_conflict(g):g['reason']='goalHistoryConflict'
            contract=g.get('auto_followup') or {}
            if contract.get('state')=='submitting' and contract.get('run_id')==run.id and i['terminal']:
                contract['state']='settled'
            if encoded(g)!=old:self.goal_save(g)

    def confirm_goal_environment(self,run,data):
        from .delegation import confirm
        return confirm(run,data)

    def goal_input(self,run):
        with self.changed:
            g=self.goal(run.goal_id);index=next(i for i,s in enumerate(g['steps']) if s['id']==run.goal_step_id)
            if self.clock_backwards(g) or time.time()>=g['deadline_at'] or select(self.settings,['openai_docs'])!=g['policy']['mcp']:error('goalPolicy')
            sid=g['steps'][index-1]['intent']['remote_ref'] if index else None
            if index and not sid:error('goalResultUnknown')
            return sid,[{'role':'user','content':[{'type':'input_text','text':run.prompt}]}],{'type':'none'}

    def fixture_goal(self,run):
        self.update(run,session_id=run.session_id or 'fixture-goal-'+run.goal_id,turn_id='fixture-'+run.id,submission_state='submitted',settings_status='fixture',mcp={**run.mcp,'status':'fixture'})
        for _ in range(12):
            if run.stop.wait(.1):self.update(run,status='cancelled');return
        with self.changed:
            g=self.goal(run.goal_id);seq=next(s['sequence'] for s in g['steps'] if s['id']==run.goal_step_id)
        value={'summary':'OpenAI Docs: https://developers.openai.com/api/docs/guides/agents-api/overview · verified step '+str(seq),
               'proposed_status':'continue' if seq==1 else 'review_complete','next_action':'Compare the findings in a checklist.' if seq==1 else '',
               'expected_outcome':'A source-linked checklist.' if seq==1 else 'Goal criteria satisfied.'}
        if self.goal_auto_fixture:
            from .goal_reservation import PROFILE
            evidence='Fixture · OpenAI Docs https://developers.openai.com/api/docs/guides/agents-api/overview'
            self.update(run, goal_output={'version':1,'messages':{},'conflict':False}, mcp={
                **run.mcp,'servers':[], 'evidence_profile':PROFILE,
                'evidence_hash':hashlib.sha256(evidence.encode()).hexdigest()})
            self.observe_goal_message(run, {'id':'final-'+run.id,'type':'message','role':'assistant',
                'turn_id':run.turn_id,'status':'completed','phase':'final_answer',
                'content':[{'type':'output_text','text':encoded(value)}]}, 'fixture')
        self.record_usage(run,{'total_tokens':100*seq},'fixture.usage')
        self.update(run,text=encoded(value),status='completed',last_confirmed_status='completed')

    def goal_tick(self):
        with self.changed:
            for c in self.conversations.values():
                for g in self.goal_rows(c['id']):
                    if g['state'] in TERMINAL or not g['steps']:continue
                    run=self.runs.get(g['steps'][-1]['run_id'])
                    if not run:continue
                    if g['state']=='stopping':
                        if run.status not in TERMINAL and not run.cancel_requested:self.cancel(run.id,reason='goal_cancel')
                        continue
                    if (self.clock_backwards(g) or time.time()>=g['deadline_at'] or g['tokens']>=g['limits']['tokens'] or g['reads']>=g['limits']['reads']-8):
                        if g['state']=='paused_budget' and g['reason'] in ('goalDeadline','goalLimit'):
                            if run.status not in TERMINAL and not run.cancel_requested:self.cancel(run.id,reason='goal_budget')
                            continue
                        with self.foundation.transaction():
                            latest=self.goal(g['id']);latest.update(state='paused_budget',reason='goalDeadline' if time.time()>=g['deadline_at'] else 'goalLimit');latest['stop_at']=latest['stop_at'] or time.time();self.goal_save(latest)
                        if run.status not in TERMINAL and not run.cancel_requested:self.cancel(run.id,reason='goal_budget')

    def goal_pause_for_cancel(self,run,reason):
        if not run.goal_id or run.status in TERMINAL:return
        with self.foundation.transaction():
            g=self.goal(run.goal_id)
            if g['state'] not in TERMINAL:
                g.update(state='stopping' if reason=='goal_cancel' or g['state']=='stopping' else 'paused_budget' if reason=='goal_budget' else 'paused_user',reason='goalCancelled' if reason=='goal_cancel' else g['reason'] if reason=='goal_budget' else 'goalPaused')
                g['stop_at']=g['stop_at'] or time.time();self.goal_save(g)

    def restore_goals(self):
        with self.changed:
            for c in self.conversations.values():
                for g in self.goal_rows(c['id']):
                    if g['state'] in TERMINAL:continue
                    with self.foundation.transaction():
                        # Reload under SQLite's write lock before revoking an armed claim.
                        g=self.goal(g['id'])
                        if g['state'] in TERMINAL:continue
                        from .goal_reservation import disarm
                        disarm(g, 'restart_review')
                        g.update(recovery_state='restart_review')
                        if g['state'] not in ('draft','stopping','paused_user','paused_budget'):g.update(state='awaiting_user',reason='goalRecovered')
                        self.goal_save(g)
                    for s in g['steps']:
                        run=self.runs.get(s['run_id'])
                        if run:self.goal_observe(run)
                    if g['state']=='stopping' and g['steps']:
                        self.cancel(g['steps'][-1]['run_id'],reason='goal_cancel')


class GoalResource:
    """Count every SDK operation before I/O. Never transparently auto-page."""
    def __init__(self,resource,service,gid):self.resource,self.service,self.gid=resource,service,gid
    def __getattr__(self,name):
        value=getattr(self.resource,name)
        if not callable(value):return GoalResource(value,self.service,self.gid)
        def invoke(*args,**kwargs):
            s=self.service
            with s.changed,s.foundation.transaction():
                g=s.goal(self.gid);now=time.time();cleanup=bool(g['stop_at']) or now>=g['deadline_at']
                read=name in ('retrieve','list') or name=='create' and any(e.get('type')=='agent.session.input.cancel' for e in kwargs.get('events',[]))
                cancel=name=='create' and bool(kwargs.get('events'))
                if cleanup:
                    g['stop_at']=g['stop_at'] or now
                    if now>=g['stop_at']+60 or not read:error('goalLimit')
                if read:
                    if g['reads']>=(g['limits']['reads'] if cleanup else g['limits']['reads']-8):error('goalLimit')
                    if cancel:
                        if g['cancel_attempts']>=3:error('goalLimit')
                        g['cancel_attempts']+=1
                    g['reads']+=1
                    # Normal metadata often takes >5s; cleanup stays short. Never
                    # grant a request more time than the durable remaining window.
                    remaining=(g['stop_at']+60 if cleanup else g['deadline_at'])-now
                    kwargs['timeout']=min(kwargs.get('timeout',10),5 if cleanup else 10,remaining)
                elif name in ('stream','create'):
                    if g['subscriptions']>=g['limits']['subscriptions']:error('goalLimit')
                    g['subscriptions']+=1
                keep_preflight=(read and not cleanup and not cancel and s.followup_validation_enabled()
                                and (g.get('auto_followup') or {}).get('state')=='consumed')
                s.goal_save(g,preserve_followup=keep_preflight)
            result=value(*args,**kwargs)
            if name=='list':
                if getattr(result,'has_more',False):error('goalResultUnknown')
                return result.data
            return result
        return invoke

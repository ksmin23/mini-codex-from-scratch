"""Durable orchestration primitives. No Agents client or automatic dispatcher.

All HTTP access is fixture-only. Internal primitives can read persisted records;
there is no production dispatcher in this module. SQL transaction precedes every adapter call.
"""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
import sqlite3
from threading import RLock
import time
from uuid import uuid4


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


class FoundationError(Exception):
    def __init__(self, code='foundationConflict'):
        self.code = code


class FakeAdapter:
    """An explicit, non-network test double. Never receives application credentials."""
    def __init__(self):
        self.calls = []
        self.remote = {}

    def submit(self, intent):
        self.calls.append(('submit', intent['id']))
        ref = 'fixture-' + intent['id']
        self.remote[ref] = {'ref': ref, 'terminal': False, 'tokens': None, 'scope': 'exclusive'}
        return ref

    def lookup(self, ref):
        self.calls.append(('lookup', ref))
        return deepcopy(self.remote.get(ref))

    def cancel(self, ref):
        self.calls.append(('cancel', ref))
        # Deliberately asynchronous: only a later observation proves termination.


class Foundation:
    def __init__(self, store, lock=None, clock=time.time, monotonic=time.monotonic):
        self.db = store.db
        self.lock = lock or RLock()
        self.clock, self.monotonic = clock, monotonic
        self.anchor = (clock(), monotonic())
        self.recover()

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                yield
                self.db.commit()
            except BaseException:
                self.db.rollback()
                raise

    def read(self, rid, kind=None):
        if not isinstance(rid,str) or not 1<=len(rid)<=100:raise FoundationError('foundationInvalid')
        row = self.db.execute('SELECT kind,data FROM foundation_records WHERE id=?', (rid,)).fetchone()
        if not row or kind and row['kind'] != kind:
            raise FoundationError('foundationMissing')
        return json.loads(row['data'])

    def rows(self, cid, kind=None):
        sql = 'SELECT data FROM foundation_records WHERE conversation_id=?'
        args = [cid]
        if kind:
            sql += ' AND kind=?'; args.append(kind)
        return [json.loads(r[0]) for r in self.db.execute(sql + ' ORDER BY rowid', args)]

    def put(self, kind, row):
        self.db.execute('INSERT INTO foundation_records VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                        (row['id'], kind, row['conversation_id'], encoded(row)))
        self.db.execute('UPDATE foundation_meta SET revision=revision+1 WHERE id=1')

    def _conversation(self, cid):
        row = self.db.execute('SELECT data FROM conversations WHERE id=?', (cid,)).fetchone()
        if not row: raise FoundationError('foundationMissing')
        return json.loads(row[0])

    def _run(self, rid, cid):
        row = self.db.execute('SELECT data FROM runs WHERE id=? AND conversation_id=?', (rid, cid)).fetchone()
        if not row: raise FoundationError('foundationRelation')
        return json.loads(row[0])

    def _request(self, request_id, payload, operation):
        if not isinstance(request_id, str) or not 1 <= len(request_id) <= 100:
            raise FoundationError('foundationInvalid')
        digest = hashlib.sha256(encoded(payload).encode()).hexdigest()
        with self.transaction():
            old = self.db.execute('SELECT payload_hash,result FROM foundation_requests WHERE id=?', (request_id,)).fetchone()
            if old:
                if old[0] != digest: raise FoundationError()
                return json.loads(old[1])
            result = operation()
            self.db.execute('INSERT INTO foundation_requests VALUES(?,?,?)', (request_id, digest, encoded(result)))
            return result

    def _revision(self, goal, revision):
        if type(revision) is not int or goal['revision'] != revision: raise FoundationError()

    def create(self, cid, title, constraints, limits, request_id):
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or not isinstance(constraints, list) or len(constraints) > 20 or any(not isinstance(c, str) or len(c)>500 for c in constraints):
            raise FoundationError('foundationInvalid')
        keys = {'inputs', 'sessions', 'runs', 'tokens', 'seconds'}
        if not isinstance(limits, dict) or set(limits) != keys or any(type(n) is not int or not 1 <= n <= 1000000 for n in limits.values()):
            raise FoundationError('foundationInvalid')
        def op():
            self._conversation(cid)
            row = {'id': str(uuid4()), 'conversation_id': cid, 'title': title.strip(), 'constraints': constraints,
                   'revision': 0, 'state': 'draft', 'reason': None, 'created_at': self.clock(),
                   'deadline_at': self.clock()+limits['seconds'], 'last_clock': self.clock(), 'limits': limits,
                   'reserved': {'inputs': 0, 'sessions': 0, 'runs': 0}, 'tokens': 0, 'usage': {},
                   'approval_pending': False, 'audit': [], 'fixture': True, 'source_request_id':request_id, 'origin':'explicit-fixture-request'}
            self.put('goal', row); return row
        return self._request(request_id, ['create', cid, title, constraints, limits], op)

    def run_budget(self, rid, limits, request_id):
        def op():
            row=self.db.execute('SELECT conversation_id FROM runs WHERE id=?',(rid,)).fetchone()
            if not row:raise FoundationError('foundationRelation')
            if not isinstance(limits,dict) or set(limits)!={'inputs','sessions','runs','tokens','seconds'} or any(type(n) is not int or not 1<=n<=1000000 for n in limits.values()):raise FoundationError('foundationInvalid')
            if any(b.get('owner_run_id')==rid for b in self.rows(row[0],'budget')):raise FoundationError()
            b={'id':str(uuid4()),'conversation_id':row[0],'owner_run_id':rid,'budget_only':True,
               'state':'running','revision':0,'last_clock':self.clock(),'deadline_at':self.clock()+limits['seconds'],
               'limits':limits,'reserved':{'inputs':0,'sessions':0,'runs':0},'tokens':0,'usage':{},'approval_pending':False,'reason':None}
            self.put('budget',b);return b
        return self._request(request_id,['run-budget',rid,limits],op)

    def intents(self, gid):
        g = self.read(gid)
        return [r for r in self.rows(g['conversation_id'], 'intent') if r.get('budget_owner') == gid]

    def unsettled(self, gid):
        return [i for i in self.intents(gid) if i['state'] in {'prepared','submitting','unknown'} or i['state']=='submitted' and not i['terminal']]

    def active_children(self, gid):
        g=self.read(gid)
        return [d for d in self.rows(g['conversation_id'],'delegation') if d['goal_id']==gid and d['state']=='active']

    def _gate(self, g):
        elapsed = self.monotonic()-self.anchor[1]
        now = max(self.clock(), self.anchor[0]+elapsed)
        if self.clock()+1 < g['last_clock'] or self.clock()+1 < self.anchor[0]+elapsed:
            return 'foundationClock'
        if now >= g['deadline_at']: return 'foundationExpired'
        if g['tokens'] >= g['limits']['tokens']: return 'foundationLimit'
        if any(i['state']=='unknown' or i['state']=='submitted' and i['terminal'] and not i['usage_known'] for i in self.intents(g['id'])):
            return 'foundationUnknown'
        if g['approval_pending']: return 'foundationApproval'
        return None

    def _save_goal(self, g, reason=None):
        g['revision'] += 1
        g['last_clock'] = max(g['last_clock'], self.clock())
        if reason: g['reason'] = reason
        self.put('budget' if g.get('budget_only') else 'goal', g)
        return g

    def action(self, gid, action, revision, request_id):
        def op():
            g = self.read(gid, 'goal'); self._revision(g, revision)
            state = g['state']; pending = self.unsettled(gid)+self.active_children(gid)
            if state in {'completed','cancelled'}: raise FoundationError()
            if action == 'ready' and state == 'draft': g['state'] = 'ready'
            elif action == 'start' and state == 'ready':
                reason = self._gate(g)
                g['state'] = 'paused_budget' if reason else 'running'; g['reason'] = reason
            elif action == 'pause' and state in {'running','ready'}: g['state'] = 'paused_user'
            elif action == 'resume' and state in {'paused_user','awaiting_user','paused_budget','failed'}:
                if pending or self._gate(g): raise FoundationError('foundationBlocked')
                g['state'] = 'ready'; g['reason'] = None
            elif action == 'cancel':
                # Prepared inputs provably never reached a remote transport.
                for i in pending:
                    if i['state']=='prepared':
                        i['state']='cancelled_before_submit';self.put('intent',i)
                        for key in g['reserved']:g['reserved'][key]-=i['reservation'][key]
                for child in self.active_children(gid):
                    child['cancel_requested']=True;self.put('delegation',child)
                g['state'] = 'stopping' if self.unsettled(gid) or self.active_children(gid) else 'cancelled'
            elif action == 'complete' and state == 'running' and not pending and not self._gate(g): g['state']='completed'
            elif action in {'await','fail'} and state=='running': g['state']='awaiting_user' if action=='await' else 'failed'
            elif action == 'check':
                reason=self._gate(g)
                if reason and state not in {'stopping','paused_user'}:g['state']='paused_budget';g['reason']=reason
                if state=='stopping' and not pending:g['state']='cancelled'
            else: raise FoundationError()
            if g['state'] in {'ready','completed','cancelled'} and (self.unsettled(gid) or self.active_children(gid) or g['approval_pending']):raise FoundationError('foundationBlocked')
            g['audit'].append({'action':action,'at':self.clock()})
            return self._save_goal(g)
        return self._request(request_id, ['action',gid,action], op)

    def reserve(self, gid, revision, request_id, policy):
        if not isinstance(policy, dict) or not policy or len(encoded(policy))>4000:raise FoundationError('foundationInvalid')
        def op():
            g=self.read(gid);self._revision(g,revision)
            if g.get('budget_only') is not True and g.get('goal_id') is None and 'constraints' not in g:raise FoundationError('foundationRelation')
            if g['state']!='running' or self.unsettled(gid) or self.active_children(gid) or self._gate(g):raise FoundationError('foundationBlocked')
            reservation={'inputs':1,'sessions':1,'runs':1}
            if any(g['reserved'][k]+n>g['limits'][k] for k,n in reservation.items()):raise FoundationError('foundationLimit')
            for key,n in reservation.items():g['reserved'][key]+=n
            i={'id':str(uuid4()),'conversation_id':g['conversation_id'],'goal_id':None if g.get('budget_only') else gid,'budget_owner':gid,
               'policy':deepcopy(policy),'payload_hash':hashlib.sha256(encoded(policy).encode()).hexdigest(),
               'state':'prepared','remote_ref':None,'terminal':False,'usage_known':False,'reservation':reservation,
               'created_at':self.clock(),'cancel_requested':False,
               'spend':{'state':'fixture_not_observed','limit_cents':None,'consumed_cents':None}}
            self.put('intent',i);self._save_goal(g);return i
        return self._request(request_id,['reserve',gid,policy],op)

    def submit(self, iid, adapter):
        if not isinstance(adapter, FakeAdapter):raise FoundationError('foundationInvalid')
        with self.transaction():
            i=self.read(iid,'intent');g=self.read(i['budget_owner'])
            if i['state']!='prepared' or g['state']!='running' or self._gate(g):raise FoundationError('foundationBlocked')
            i['state']='submitting';self.put('intent',i)
        try:
            ref=adapter.submit(deepcopy(i))
        except Exception:
            with self.transaction():
                i=self.read(iid,'intent');i['state']='unknown';self.put('intent',i)
            return self.read(iid)
        with self.transaction():
            i=self.read(iid,'intent');i.update(state='submitted',remote_ref=ref);self.put('intent',i)
        if not g.get('budget_only'):self.cancel_remote(i['budget_owner'],adapter)
        return i

    def observe(self, iid, adapter):
        if not isinstance(adapter, FakeAdapter):raise FoundationError('foundationInvalid')
        with self.lock:
            i=self.read(iid,'intent')
            ref=i['remote_ref']
        # Unknown without a stable reference stays unknown: no heuristic replay.
        observation=adapter.lookup(ref) if ref else None
        if not observation:return i
        with self.transaction():
            i=self.read(iid,'intent');g=self.read(i['budget_owner'])
            tokens=observation.get('tokens');known=type(tokens) is int and tokens>=0 and observation.get('scope')=='exclusive'
            i.update(state='submitted',terminal=i['terminal'] or bool(observation.get('terminal')),usage_known=known or i['usage_known'] and observation.get('scope')=='exclusive')
            key=ref
            if known:g['usage'][key]=max(g['usage'].get(key,0),tokens);g['tokens']=sum(g['usage'].values())
            self.put('intent',i)
            if g['state']=='stopping' and not self.unsettled(g['id']) and not self.active_children(g['id']):g['state']='cancelled'
            reason=self._gate(g)
            if reason and g['state']=='running':g['state']='paused_budget';g['reason']=reason
            self._save_goal(g)
        return i

    def cancel_remote(self, gid, adapter):
        if not isinstance(adapter, FakeAdapter):raise FoundationError('foundationInvalid')
        with self.lock:
            if self.read(gid,'goal')['state']!='stopping':return
            intents=self.unsettled(gid)
        for i in intents:
            if i['remote_ref'] and not i.get('cancel_requested'):
                with self.transaction():
                    current=self.read(i['id'],'intent')
                    if current.get('cancel_requested'):continue
                    current['cancel_requested']=True;current['cancel_state']='requested';self.put('intent',current)
                try:adapter.cancel(i['remote_ref'])
                except Exception:
                    with self.transaction():
                        current=self.read(i['id'],'intent');current['cancel_state']='unknown';self.put('intent',current)


    def summary(self, gid, sources, decisions, files, request_id):
        def op():
            g=self.read(gid,'goal')
            if not isinstance(sources,list) or not 1<=len(sources)<=50 or any(not isinstance(x,str) for x in sources):raise FoundationError('foundationRelation')
            runs=[self._run(rid,g['conversation_id']) for rid in sources]
            if any(r['status'] not in {'completed','cancelled','failed'} for r in runs):raise FoundationError('foundationBlocked')
            if not isinstance(decisions,list) or any(not isinstance(x,str) or len(x)>1000 for x in decisions) or len(decisions)>20:raise FoundationError('foundationInvalid')
            if not isinstance(files,list) or len(files)>20:raise FoundationError('foundationInvalid')
            # Only immutable code snapshot entries are accepted as verified file provenance.
            checked=[]
            for f in files:
                if not isinstance(f,dict) or set(f)!={'snapshot_id','path','sha256'}:raise FoundationError('foundationRelation')
                snap=self.db.execute('SELECT project_id,data FROM code_snapshots WHERE id=?',(f['snapshot_id'],)).fetchone()
                if not snap or snap['project_id']!=self._conversation(g['conversation_id'])['project_id']:raise FoundationError('foundationRelation')
                entries=json.loads(snap['data']).get('entries',[])
                matched=any(e['path']==f['path'] and e['sha256']==f['sha256'] for e in entries)
                if not matched:raise FoundationError('foundationRelation')
                checked.append(f)
            versions=[r['version'] for r in self.rows(g['conversation_id'],'summary') if r['goal_id']==gid]
            row={'id':str(uuid4()),'conversation_id':g['conversation_id'],'goal_id':gid,'version':max(versions,default=0)+1,
                 'source_run_ids':sources,'covered_sequence':max((r.get('sequence',0) for r in runs),default=0),
                 'constraints':deepcopy(g['constraints']),'decisions':decisions,'files':checked,'origin':'fixture','created_at':self.clock()}
            self.put('summary',row);return row
        return self._request(request_id,['summary',gid,sources,decisions,files],op)

    def delegation(self, parent_run_id, child_run_id, role, goal_id, request_id):
        def op():
            row=self.db.execute('SELECT conversation_id FROM runs WHERE id=?',(parent_run_id,)).fetchone()
            if not row:raise FoundationError('foundationRelation')
            cid=row[0];parent=self._run(parent_run_id,cid)
            childrow=self.db.execute('SELECT conversation_id FROM runs WHERE id=?',(child_run_id,)).fetchone()
            if not childrow or childrow[0]==cid:raise FoundationError('foundationRelation')
            child=self._run(child_run_id,childrow[0]);cc=self._conversation(childrow[0]);root=self._conversation(cid)
            if cc.get('internal_parent_run_id')!=parent_run_id or cc['project_id']!=root['project_id'] or root.get('internal_parent_run_id') or parent.get('session_id') and parent['session_id']==child.get('session_id'):raise FoundationError('foundationRelation')
            if goal_id and self.read(goal_id,'goal')['conversation_id']!=cid:raise FoundationError('foundationRelation')
            if role not in {'research','review'}:raise FoundationError('foundationInvalid')
            if any(r['child_run_id']==child_run_id or r['parent_run_id']==parent_run_id and r['state']=='active' for r in self.rows(cid,'delegation')):raise FoundationError()
            row={'id':str(uuid4()),'conversation_id':cid,'goal_id':goal_id,'budget_owner':goal_id or parent_run_id,
                 'parent_run_id':parent_run_id,'child_run_id':child_run_id,'child_conversation_id':childrow[0],
                 'role':role,'state':'active','result':None,'scope':'fixture-read-only'}
            self.put('delegation',row);return row
        return self._request(request_id,['delegation',parent_run_id,child_run_id,role,goal_id],op)

    def delegation_result(self, did, request_id):
        def op():
            d=self.read(did,'delegation')
            if d['state']!='active':return d
            child=self._run(d['child_run_id'],d['child_conversation_id'])
            if child['status'] not in {'completed','failed','cancelled'}:raise FoundationError('foundationBlocked')
            d['state']='completed' if child['status']=='completed' else 'partial_failure'
            d['result']={'source_run_id':child['id'],'status':child['status'],'text':child.get('text','')}
            self.put('delegation',d);return d
        return self._request(request_id,['delegation-result',did],op)

    def references_valid(self, summary):
        """Recheck immutable provenance without replacing or deleting old evidence."""
        try:
            cid=summary['conversation_id']
            for rid in summary['source_run_ids']:self._run(rid,cid)
            for item in summary['files']:
                row=self.db.execute('SELECT project_id,data FROM code_snapshots WHERE id=?',(item['snapshot_id'],)).fetchone()
                if not row or row['project_id']!=self._conversation(cid)['project_id']:
                    return False
                if not any(e['path']==item['path'] and e['sha256']==item['sha256'] for e in json.loads(row['data']).get('entries',[])):
                    return False
            return True
        except FoundationError:
            return False

    def root_unsettled(self, cid):
        for row in self.db.execute('SELECT data FROM runs WHERE conversation_id=?',(cid,)):
            if json.loads(row[0])['status'] not in {'completed','failed','cancelled'}:
                return True
        for row in self.db.execute('SELECT data FROM messages WHERE conversation_id=?',(cid,)):
            message=json.loads(row[0])
            if message.get('intent')=='steering' and (message.get('delivery_state') in {'prepared','sending','unknown'} or message.get('delivery_state')=='accepted' and not message.get('actual_turn_id')):
                return True
        return False

    def transition(self, gid, summary_id, previous, following, request_id):
        def op():
            g=self.read(gid,'goal');summary=self.read(summary_id,'summary')
            if summary['goal_id']!=gid or not self.references_valid(summary) or self.root_unsettled(g['conversation_id']) or self.unsettled(gid) or g['approval_pending'] or not previous or not following or previous==following:raise FoundationError('foundationBlocked')
            if any(d['goal_id']==gid and d['state']=='active' for d in self.rows(g['conversation_id'],'delegation')):raise FoundationError('foundationBlocked')
            if any(t['goal_id']==gid and t['previous_session_id']==previous for t in self.rows(g['conversation_id'],'transition')):raise FoundationError()
            row={'id':str(uuid4()),'conversation_id':g['conversation_id'],'goal_id':gid,'summary_id':summary_id,
                 'summary_version':summary['version'],'previous_session_id':previous,'next_session_id':following,
                 'state':'fixture-record-only','files_verified_remote':False}
            self.put('transition',row);return row
        return self._request(request_id,['transition',gid,summary_id,previous,following],op)

    def recover(self):
        with self.transaction():
            for row in self.db.execute("SELECT data FROM foundation_records WHERE kind='intent'").fetchall():
                i=json.loads(row[0])
                if i['state']=='submitting':i['state']='unknown';self.put('intent',i)
            # No adapter calls, no replay, no resetting reservations/deadlines.

    def snapshot(self,cid):
        with self.lock:
            self._conversation(cid)
            records=[r for r in self.rows(cid) if r.get('origin')!='user-g1']
            for r in records:
                if 'source_run_ids' in r:
                    r['references_valid']=self.references_valid(r)
            return {'fixture':True,'goals':[g for g in self.rows(cid,'goal') if g.get('fixture') is True and g.get('origin')!='user-g1'],
                    'records':records,'last_checked_at':self.clock(),'revision':self.db.execute('SELECT revision FROM foundation_meta WHERE id=1').fetchone()[0],'automatic_dispatch':False}

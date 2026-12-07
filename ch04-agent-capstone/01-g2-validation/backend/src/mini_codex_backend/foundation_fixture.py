"""Explicit UI simulator. Not imported by the Agents runner."""
from uuid import uuid4
from .foundation import FakeAdapter, FoundationError


def command(service, cid, body):
    f=service.foundation
    action=body.get('action');key=body.get('request_id');gid=body.get('goal_id');revision=body.get('revision')
    if not isinstance(action,str) or not isinstance(key,str) or not 1<=len(key)<=100:raise FoundationError('foundationInvalid')
    if gid is not None and not isinstance(gid,str):raise FoundationError('foundationInvalid')
    replay=f.db.execute('SELECT 1 FROM foundation_requests WHERE id=?',(key,)).fetchone() is not None
    service.snapshot(cid)
    if gid and (f.read(gid,'goal')['conversation_id']!=cid or f.read(gid,'goal').get('origin')=='user-g1'):raise FoundationError('foundationRelation')
    if action=='create':
        f.create(cid,'Context and file reference demo',['Read only','Preserve source references'],
                 {'inputs':3,'sessions':3,'runs':3,'tokens':1000,'seconds':600},key)
    elif action in {'ready','start','pause','resume','cancel','complete','check','await','fail'}:
        f.action(gid,action,revision,key)
        if action=='cancel' and not replay:f.cancel_remote(gid,service.foundation_adapter)
    elif action=='dispatch':
        i=f.reserve(gid,revision,key,{'tools':'fixture-read-only','review':'auto_review','source':'manual-fixture'})
        if not replay and f.read(i['id'],'intent')['state']=='prepared':f.submit(i['id'],service.foundation_adapter)
    elif action in {'settle','missing','lookup','expire'}:
        def op():
            g=f.read(gid,'goal');f._revision(g,revision)
            if g['state'] in {'completed','cancelled'}:raise FoundationError()
            if action=='expire':g['deadline_at']=f.clock()-1;f._save_goal(g);return {'expired':True}
            candidates=f.intents(gid)
            if not candidates:raise FoundationError('foundationMissing')
            i=candidates[-1]
            if action=='missing':
                i['state']='unknown';f.put('intent',i);return i
            if action=='settle':
                if not i['remote_ref']:raise FoundationError('foundationMissing')
                # Fake remote observation is saved so lookup after backend restart is deterministic.
                i['fixture_observation']={'ref':i['remote_ref'],'terminal':True,'tokens':42,'scope':'exclusive'};f.put('intent',i)
            return i
        f._request(key,['fixture-event',gid,action],op)
        if not replay and action in {'lookup','settle'}:
            for i in f.intents(gid):
                if i.get('fixture_observation'):service.foundation_adapter.remote[i['remote_ref']]=i['fixture_observation']
                f.observe(i['id'],service.foundation_adapter)
        current=f.read(gid,'goal')
        if not replay and current['state'] not in {'cancelled','completed'}:
            f.action(gid,'check',current['revision'],str(uuid4()))
    elif action=='summary':
        runs=service.snapshot(cid)['runs']
        sources=[r['id'] for r in runs if r['status'] in {'completed','failed','cancelled'}]
        f.summary(gid,sources,['Fixture result recorded; user constraints unchanged'],[],key)
    else:raise FoundationError('foundationInvalid')
    service.changed.notify_all()
    return f.snapshot(cid)

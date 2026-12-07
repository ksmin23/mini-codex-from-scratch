"""Acceptance check against a running Lab 01 server. --live makes real API calls."""
import argparse
import http.client
import json
from pathlib import Path
import time
from uuid import uuid4

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--live', action='store_true')
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
BASE = '127.0.0.1'


def call(method, path, body=None, expected=200, headers=None):
    connection = http.client.HTTPConnection(BASE, 8765, timeout=15)
    data = None if body is None else json.dumps(body).encode()
    h = {'Origin': 'http://127.0.0.1:1420', 'Content-Type': 'application/json'}
    h.update(headers or {})
    connection.request(method, '/api' + path, body=data, headers=h)
    response = connection.getresponse()
    raw = response.read()
    assert response.status == expected, (path, expected, response.status)
    connection.close()
    return json.loads(raw) if raw else None


def wait(rid, predicate):
    deadline = time.monotonic() + 110
    while time.monotonic() < deadline:
        r = call('GET', '/runs/' + rid)
        if predicate(r):
            return r
        assert r['status'] not in {'failed', 'unknown'}, r['status']
        time.sleep(.1)
    raise AssertionError('Deadline while waiting for run')

health = call('GET', '/health')
assert health['mode'] == ('agents' if args.live else 'fixture')
cid = call('POST', '/conversations', {}, 201)['id']
prompt = '코딩 에이전트의 역할을 한국어로 세 문장으로 설명해줘.'
request = {'prompt': prompt, 'request_id': str(uuid4())}
first = call('POST', f'/conversations/{cid}/runs', request, 202)
assert call('POST', f'/conversations/{cid}/runs', request, 202)['id'] == first['id']
call('POST', f'/conversations/{cid}/runs', dict(request,prompt='different'), 409)
# A real SSE observer disconnects after receiving initial text; work must continue.
connection = http.client.HTTPConnection(BASE,8765,timeout=110)
connection.request('GET',f'/api/conversations/{cid}/events')
response = connection.getresponse()
assert response.status == 200
partial = None
while True:
    line = response.readline().decode()
    if line.startswith('data: '):
        snapshot = json.loads(line[6:])
        if snapshot['runs'] and snapshot['runs'][0]['text']:
            partial = snapshot['runs'][0]
            break
response.close()
connection.close()
final = wait(first['id'], lambda r:r['status']=='completed')
assert final['text'].startswith(partial['text'])
assert len(call('GET',f'/conversations/{cid}')['runs'])==1
assert call('POST','/runs/'+first['id']+'/cancel',{})['status']=='completed'
second = call('POST',f'/conversations/{cid}/runs',{
    'prompt':'앞 내용을 이어서 코딩 에이전트의 작업 과정을 50개 항목으로 길게 설명해줘.',
    'request_id':str(uuid4())},202)
second_partial = wait(second['id'],lambda r:bool(r['text']))
call('POST','/runs/'+second['id']+'/cancel',{})
stopped = wait(second['id'],lambda r:r['status']=='cancelled')
assert stopped['text']
assert len(call('GET',f'/conversations/{cid}')['runs'])==2
if args.live:
    assert final['session_id']==stopped['session_id']
    assert final['turn_id']!=stopped['turn_id']
else:
    failure = call('POST',f'/conversations/{cid}/runs',{
        'prompt':'/fixture-error','request_id':str(uuid4())},202)
    failure = wait(failure['id'], lambda r:r['status']=='failed')
    assert failure['text']
    for body,expected in [({'prompt':' ','request_id':str(uuid4())},400),
                          ({'prompt':'x'*4001,'request_id':str(uuid4())},400),
                          ({'prompt':'x','request_id':'bad'},400),([],400)]:
        call('POST',f'/conversations/{cid}/runs',body,expected)
    call('POST','/conversations',{},403,{'Origin':'https://example.com'})
    call('GET','/health',expected=403,headers={'Host':'example.com'})
    call('OPTIONS','/conversations',{},204)
report = {'mode':health['mode'],'model':health['settings']['model'],'conversation_id':cid,
          'partial_status':partial['status'],'partial_chars':len(partial['text']),
          'final_status':final['status'],'final_chars':len(final['text']),
          'stop_partial_chars':len(second_partial['text']),'stop_status':stopped['status'],
          'stop_chars':len(stopped['text']),'session_id':final['session_id'],
          'turn_ids':[final['turn_id'],stopped['turn_id']],
          'deduplication':True,'observer_disconnect':True}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))

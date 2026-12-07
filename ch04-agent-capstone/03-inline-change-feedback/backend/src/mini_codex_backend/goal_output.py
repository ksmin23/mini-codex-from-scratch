"""Select a Goal proposal by the public assistant-message phase, never by JSON search.

Raw Run.text remains unchanged. Only completed items from the owning Turn are
eligible; absent/ambiguous evidence fails closed and can be reconciled later.
"""
from copy import deepcopy
import hashlib

def observe(state, item, turn_id, source):
    if item.get('type') != 'message' or item.get('role') != 'assistant' or item.get('turn_id') != turn_id:
        return state
    if item.get('status') != 'completed':
        return state
    result = deepcopy(state)
    messages = result['messages']
    ident = item.get('id')
    if not isinstance(ident, str) or not ident or len(messages) >= 16 and ident not in messages:
        result['conflict'] = True
        return result
    content = item.get('content', [])
    raw = ''.join(p.get('text', '') for p in content if p.get('type') == 'output_text')
    value = {'turn_id': turn_id, 'phase': item.get('phase'), 'text': raw[:16385],
             'hash': hashlib.sha256(raw.encode()).hexdigest(), 'oversize': len(raw.encode()) > 16384}
    previous = messages.get(ident)
    if previous and any(previous.get(k) != v for k, v in value.items()):
        result['conflict'] = True
    else:
        messages[ident] = {**value, 'source': source}
    return result

def select(run):
    state = run.goal_output
    if state is None:
        # Historical rows/fixture adapters retain their strict single-JSON contract.
        return run.text, {'selection': 'legacy_raw'}
    if state.get('version') != 1 or state.get('conflict'):
        raise ValueError('ambiguous Goal output')
    candidates = [(i, m) for i, m in state['messages'].items() if m['phase'] == 'final_answer']
    if len(candidates) != 1:
        raise ValueError('exactly one final answer required')
    ident, message = candidates[0]
    if message['turn_id'] != run.turn_id or message['oversize']:
        raise ValueError('invalid final answer')
    return message['text'], {'selection': 'final_answer', 'item_id': ident,
                             'text_hash': message['hash'], 'source': message['source']}

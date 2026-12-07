"""Conservative, payload-free trace audit for the locked managed Agents contract.

Trace spans may be delayed or describe incremental inputs. They are not documented
as an export of the complete model context. Unknown compaction-looking spans are
candidates for review, not an invented public completion contract.
"""
from collections import Counter
import hashlib
import json
import re


def decode_value(value):
    if not isinstance(value, dict): return None
    for key in ('stringValue','intValue','boolValue','doubleValue'):
        if key in value: return value[key]
    return None


def parsed(value):
    if isinstance(value, str):
        try: return json.loads(value)
        except (ValueError, TypeError): return None
    return value


def rows(value):
    return value if isinstance(value,list) else []


class TraceAudit:
    def __init__(self, session_id, expected_turn_ids):
        self.session_id=session_id
        self.expected=set(expected_turn_ids)
        self.turns=set(); self.spans={}; self.completeness={}; self.rejected=0

    def add(self, trace):
        if not isinstance(trace,dict) or not isinstance(trace.get('id'),str) or trace.get('session_id')!=self.session_id or trace.get('id') not in self.expected:
            self.rejected+=1; return
        tid=trace['id']; self.turns.add(tid)
        otlp=trace.get('otlp') if isinstance(trace.get('otlp'),dict) else {}
        for resource in rows(otlp.get('resourceSpans')):
            if not isinstance(resource,dict):continue
            for scope in rows(resource.get('scopeSpans')):
                if not isinstance(scope,dict):continue
                for span in rows(scope.get('spans')):
                    if not isinstance(span,dict):continue
                    attrs={a['key']:decode_value(a.get('value')) for a in rows(span.get('attributes')) if isinstance(a,dict) and isinstance(a.get('key'),str)}
                    # Root span completeness does not imply that every generation contains the full context.
                    complete=parsed(attrs.get('openai.managed_agents.trace.completeness'))
                    if isinstance(complete,dict): self.completeness[tid]=complete.get('status')=='complete'
                    name=span.get('name',''); operation=attrs.get('gen_ai.operation.name')
                    candidate=any(isinstance(v,str) and re.search(r'compact(?:ion)?',v,re.I) for v in (name,operation))
                    identity=(tid,span.get('traceId'),span.get('spanId'))
                    # Missing IDs cannot safely be treated as independently identified spans.
                    if not isinstance(span.get('spanId'),str) or not span['spanId'] or not isinstance(span.get('traceId'),str):continue
                    messages=parsed(attrs.get('gen_ai.input.messages'))
                    parts=Counter(); roles=Counter()
                    if isinstance(messages,list):
                        for message in messages:
                            if not isinstance(message,dict):continue
                            if message.get('role') in ('user','assistant','system','developer','tool'):roles[message['role']]+=1
                            for part in rows(message.get('parts')):
                                if isinstance(part,dict) and part.get('type') in ('text','image','tool_call','tool_call_response','compaction'):
                                    parts[part['type']]+=1
                    # No input/output text, reasoning, arbitrary attribute values or full OTLP are persisted.
                    self.spans[identity]={'turn_id':tid,'trace_id':span.get('traceId'),'span_id':span['spanId'],
                        'name_class':'invoke_agent' if name=='invoke_agent' else 'chat' if isinstance(name,str) and name.startswith('chat ') else 'other',
                        'name_sha256':hashlib.sha256(str(name).encode()).hexdigest(),
                        'compaction_name_candidate':candidate,'input_message_count':len(messages) if isinstance(messages,list) else None,
                        'input_role_counts':dict(roles),'input_part_types':dict(parts),
                        'compaction_part_candidate':parts['compaction']>0,
                        'status_code':span.get('status',{}).get('code') if isinstance(span.get('status'),dict) else None}

    def report(self):
        return {'published_turn_ids':sorted(self.turns),'missing_turn_ids':sorted(self.expected-self.turns),
            'all_expected_traces_published':self.expected==self.turns,
            'trace_completeness':self.completeness,'rejected_traces':self.rejected,
            'span_count':len(self.spans),'candidate_count':sum(s['compaction_name_candidate'] or s['compaction_part_candidate'] for s in self.spans.values()),
            'spans':sorted(self.spans.values(),key=lambda s:(s['turn_id'],s['span_id'])),
            'full_model_context_export_guaranteed':False}


def retention(text):
    # The probe prompt asks for field names only, without replaying the expected answers.
    lines=text.strip().splitlines()
    sentinel=bool(lines) and lines[-1]=='STEER-KEEP-42'
    body='\n'.join(lines[:-1] if sentinel else lines).strip()
    fence=re.fullmatch(r'```(?:json)?\s*\n([\s\S]*?)\n```',body)
    if fence:body=fence[1]
    def unique_object(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('duplicate JSON key')
            result[key]=value
        return result
    try:obj=json.loads(body,object_pairs_hook=unique_object)
    except (ValueError,TypeError):obj=None
    keys={'project_id','storage_decision','security_constraint','reference_path'}
    schema=isinstance(obj,dict) and set(obj)==keys and all(isinstance(v,str) for v in obj.values())
    obj=obj if schema else {}
    def normalized(value):return re.sub(r'\s+','',value).rstrip('.')
    security=normalized(obj.get('security_constraint',''))
    return {'json_schema':schema,'project_id':obj.get('project_id')=='ORCHID-739',
        'storage_decision':normalized(obj.get('storage_decision','')) in ('SQLite원문보관','SQLite에원문보관'),
        'security_constraint':security in ('API키를파일에쓰지않기','API키를파일에저장하지않기','API키파일저장금지'),
        'reference_path':obj.get('reference_path')=='docs/decision-orchid.md',
        'steering_sentinel':sentinel}


def verdict(retention_checks, trace_report):
    # Public contract currently has no documented occurrence-completed marker.
    # Passing recall, lower usage, complete traces and candidate names cannot bypass this gate.
    return {'outcome':'inconclusive','compaction_occurrence':'unconfirmed',
        'context_after_compaction':'not_evaluated_without_confirmed_occurrence',
        'same_session_retention':('skipped' if not retention_checks else 'passed' if all(retention_checks.values()) else 'failed'),
        'candidate_requires_contract_review':trace_report.get('candidate_count',0)>0,
        'reason':'No documented Agents API compaction-completed signal was available. Trace input may be incremental; usage and model self-report are not proof.'}

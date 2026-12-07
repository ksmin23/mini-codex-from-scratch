"""Strict bounded retention and identity checks. Usage never proves compaction."""
import hashlib,json
from datetime import datetime

def unique(pairs):
 result={}
 for key,value in pairs:
  if key in result:raise ValueError('duplicate JSON key')
  result[key]=value
 return result

def retained(text,expected):
 # Public assistant messages may precede the final answer. Require one matching
 # object with exactly the expected keys, never a substring or a coerced boolean.
 decoder=json.JSONDecoder(object_pairs_hook=unique);matches=[];at=0
 while at<len(text):
  at=text.find('{',at)
  if at<0:break
  try:value,end=decoder.raw_decode(text[at:])
  except ValueError:
   # Duplicate keys in a candidate must not be accepted via a nested object.
   if text[at:].lstrip().startswith('{') and any('"'+k+'"' in text[at:at+300] for k in expected):raise ValueError('invalid retention object')
   at+=1;continue
  if isinstance(value,dict) and set(value)==set(expected):matches.append(value)
  at+=end
 if len(matches)!=1:raise ValueError('expected one exact retention object')
 result=matches[0]
 for key,value in expected.items():
  actual=result[key]
  if type(actual) is not type(value):raise ValueError('retention type mismatch')
  if key in ('file_refs','allowed_paths'):
   if any(type(x) is not str for x in actual) or len(set(actual))!=len(actual) or set(actual)!=set(value):raise ValueError('file scope mismatch')
  elif actual!=value:raise ValueError('retention mismatch')
 return {'passed':True,'fields':len(expected),'values':result}

def same_run(before,after):
 for key in ('id','request_id','session_id','turn_id','snapshot_id'):
  if not isinstance(before.get(key),str) or not before[key] or not isinstance(after.get(key),str) or not after[key]:raise ValueError('missing recovery identity: '+key)
 for key in ('id','request_id','session_id','turn_id','snapshot_id','approval_evidence'):
  if before.get(key)!=after.get(key):raise ValueError('recovery identity changed: '+key)
 old={e['item_id'] for e in before.get('events',[])};new=[e['item_id'] for e in after.get('events',[])]
 if len(new)!=len(set(new)) or not old<=set(new):raise ValueError('progress duplicate or lost item')
 return True

def sum_usage(runs):
 seen=set();totals={k:0 for k in ('input_tokens','output_tokens','total_tokens')};missing=[]
 for run in runs:
  key=(run.get('session_id'),run.get('turn_id'))
  if not all(key) or key in seen:raise ValueError('missing or duplicate remote identity')
  seen.add(key);usage=(run.get('activity_usage') or {}).get('values',{})
  for name in totals:
   value=usage.get(name)
   if type(value) is not int or value<0:missing.append({'run_id':run['id'],'field':name})
   else:totals[name]+=value
 return {'known_turn_sums':totals,'missing':missing,'complete':not missing,'basis':'distinct root Turn observed usage; not current context, compaction proof, or billing total'}

def latency(start,end):
 value=(datetime.fromisoformat(end.replace('Z','+00:00'))-datetime.fromisoformat(start.replace('Z','+00:00'))).total_seconds()
 if value<0:raise ValueError('clock order')
 return round(value,3)


def command_output(row):
 """Unknown/missing output is distinct from a known zero-byte string."""
 output=row.get('output')
 present=isinstance(output,str)
 raw=output.encode() if present else None
 return {'observed_output_bytes':len(raw) if present else None,
         'output_sha256':hashlib.sha256(raw).hexdigest() if present else None,
         'output_field_present':present,
         'output_is_complete':'not inferred from field length'}

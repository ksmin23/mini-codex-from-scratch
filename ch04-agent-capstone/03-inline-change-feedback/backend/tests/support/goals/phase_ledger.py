"""POSIX process-shared, atomic ledger writes for the macOS phase-validation tools."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import tempfile
from threading import RLock

_lock=RLock()

@contextmanager
def locked(path):
 import fcntl
 # Keep transient lock files out of tracked evidence; all processes resolve the
 # same absolute ledger path, even when launched from different directories.
 token=hashlib.sha256(str(Path(path).resolve()).encode()).hexdigest()
 with _lock,open(Path(tempfile.gettempdir())/('mini-phase-ledger-'+token+'.lock'),'a') as handle:
  fcntl.flock(handle,fcntl.LOCK_EX)
  try:yield
  finally:fcntl.flock(handle,fcntl.LOCK_UN)

def change(path,limits,fn):
 path=Path(path)
 with locked(path):
  data=json.loads(path.read_text()) if path.exists() else {'limits':limits,'started_at':None,'inputs':0,'sessions':0,'reads':0,'subscriptions':0,'usage':{},'calls':[],'closed':False}
  result=fn(data)
  temporary=None
  try:
   with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='.ledger-',suffix='.tmp',delete=False) as handle:
    temporary=Path(handle.name);json.dump(data,handle,ensure_ascii=False,indent=2);handle.write('\n');handle.flush();os.fsync(handle.fileno())
   os.replace(temporary,path)
  finally:
   if temporary is not None:temporary.unlink(missing_ok=True)
  return result

def claim_cleanup(path,limits,at):
 def reserve(data):
  if data['closed'] or data['started_at'] is None or at-data['started_at']>=limits['seconds']-20:
   raise RuntimeError('No cleanup window')
  if data.get('cleanup_probe_claimed_at') is not None:raise RuntimeError('Cleanup already claimed; no replay')
  data.update(cleanup_probe_claimed_at=at,inputs_closed=True)
 change(path,limits,reserve)

"""Explicit local writes from verified bytes, with a durable recoverable journal.

No shell commands, automatic replay, symlink traversal or blind rollback.
"""
import base64
import hashlib
import json
import os
import re
import stat
from pathlib import PurePosixPath
from threading import Event, RLock
from uuid import uuid4
from pathspec import GitIgnoreSpec
from .workspaces import root_fd, read_at, secret, SKIP_DIRS, TEXT_SUFFIXES, MAX_FILE, MAX_TOTAL, MAX_FILES, fail


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def decode(value):
    return None if value is None else base64.b64decode(value, validate=True)


def ignored_path(root,parts,overrides=None):
    ignored=False;overrides=overrides or {}
    for depth in range(len(parts)):
        prefix='/'.join(parts[:depth]);rule=(prefix+'/' if prefix else '')+'.gitignore'
        if rule in overrides:raw=overrides[rule]
        else:
            try:raw=read_at(root,rule)
            except FileNotFoundError:continue
        if raw is None:continue
        result=GitIgnoreSpec.from_lines(raw.decode('utf-8').splitlines()).check_file('/'.join(parts[depth:]))
        if result.include is not None:ignored=result.include
    return ignored


def patch_path(path):
    parts=PurePosixPath(path).parts
    if (not parts or str(PurePosixPath(path))!=path or PurePosixPath(path).is_absolute() or
        any(p in ('.','..') or secret(p) or p in SKIP_DIRS for p in parts) or '\\' in path or
        any(ord(c)<32 for c in path) or len(path)>1024):
        fail('patchUnsafe',409)
    if PurePosixPath(path).suffix.lower() not in TEXT_SUFFIXES and parts[-1] not in ('.gitignore','Dockerfile','Makefile','LICENSE'):
        fail('patchUnsafe',409)
    return parts


def patch_text(raw):
    if len(raw)>MAX_FILE or b'\0' in raw:fail('patchUnsafe',409)
    text = raw.decode('utf-8')
    if re.search(rb'sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',raw):
        fail('patchUnsafe',409)
    return text


def parent_fd(root, path,check_ignore=True):
    parts = patch_path(path)
    if check_ignore and ignored_path(root,parts):fail('patchUnsafe',409)
    fd=os.dup(root)
    try:
        for part in parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=child
        return fd,parts[-1]
    except BaseException:
        os.close(fd);raise


def current(root,path):
    fd,name=parent_fd(root,path)
    try:
        try:os.stat(name,dir_fd=fd,follow_symlinks=False)
        except FileNotFoundError:return None
        return read_at(root,path)
    finally:os.close(fd)


def writable(parent,name):
    if not os.fstat(parent).st_mode & 0o222:fail('patchConflict',409)
    try:info=os.stat(name,dir_fd=parent,follow_symlinks=False)
    except FileNotFoundError:return
    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or not info.st_mode & 0o222:fail('patchConflict',409)


def replace_file(root,path,expected,value,temp_name=None):
    """Per-file atomic publication, checked before publish; never truncates a target."""
    fd,name=parent_fd(root,path);tmp=temp_name or '.mini-codex-'+str(uuid4())
    if '/' in tmp or not tmp.startswith('.mini-codex-'):os.close(fd);fail('patchUnsafe',409)
    try:
        if current(root,path)!=expected:fail('patchConflict',409)
        writable(fd,name)
        mode=stat.S_IMODE(os.stat(name,dir_fd=fd,follow_symlinks=False).st_mode)&0o777 if expected is not None else 0o644
        if value is not None:
            out=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode,dir_fd=fd)
            with os.fdopen(out,'wb') as stream:
                os.fchmod(stream.fileno(),mode)
                stream.write(value);stream.flush();os.fsync(stream.fileno())
        if current(root,path)!=expected:fail('patchConflict',409)
        checked,_=parent_fd(root,path)
        try:
            if (os.fstat(checked).st_dev,os.fstat(checked).st_ino)!=(os.fstat(fd).st_dev,os.fstat(fd).st_ino):fail('patchConflict',409)
        finally:os.close(checked)
        writable(fd,name)
        if value is None:os.unlink(name,dir_fd=fd)
        elif expected is None:
            # No-clobber atomic creation. A concurrently created target is never overwritten.
            os.link(tmp,name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False);os.unlink(tmp,dir_fd=fd)
        else:os.replace(tmp,name,src_dir_fd=fd,dst_dir_fd=fd)
        os.fsync(fd)
        if current(root,path)!=value:fail('patchConflict',409)
    finally:
        try:os.unlink(tmp,dir_fd=fd)
        except FileNotFoundError:pass
        os.close(fd)


class LocalPatches:
    def init_patches(self):
        self.patch_lock=RLock();self.patch_stops={}
        with self.changed:
            for row in self.store.db.execute('SELECT run_id,data FROM local_patches').fetchall():
                p=json.loads(row['data'])
                if p['state'] in ('applying','restoring'):
                    p.update(state='recovery_required',error='patchInterrupted');self._save_patch(p)

    def _save_patch(self,p):
        from .service import now
        p['updated_at']=now()
        with self.changed,self.store.db:
            self.store.db.execute('INSERT INTO local_patches VALUES(?,?) ON CONFLICT(run_id) DO UPDATE SET data=excluded.data',(p['run_id'],json.dumps(p)))

    def save_patch_source(self,run,result,bodies):
        """Called only after report validation; immutable bytes are never parsed from Markdown."""
        value={'snapshot_id':run.snapshot_id,'changes':result['changes'],'diff':result['diff'],'bodies':bodies}
        with self.changed,self.store.db:
            self.store.db.execute('INSERT OR IGNORE INTO patch_sources VALUES(?,?)',(run.id,json.dumps(value)))

    def _load_patch(self,rid):
        with self.changed:
            self.get_run(rid)
            row=self.store.db.execute('SELECT data FROM local_patches WHERE run_id=?',(rid,)).fetchone()
            return json.loads(row[0]) if row else None

    def patch_status(self,rid):
        p=self._load_patch(rid)
        if not p:return {'run_id':rid,'state':'not_reviewed'}
        return {k:v for k,v in p.items() if k!='files'}

    def _bound_root(self,p):
        from .snapshot_hosted import snapshot_bytes
        with self.changed:
            run=self.get_run(p['run_id']);data=snapshot_bytes(self.store,run.snapshot_id)
            project=self.project_info(next(x for x in self.store.projects() if x['id']==data['project_id']))
            if project['folder']!=data['connection'] or project['folder_revision']!=data['folder_revision'] or project['folder_status']!='folderConnected':
                fail('patchTargetChanged',409)
            link=data['connection']
        fd=root_fd(link['path'])
        st=os.fstat(fd)
        if (st.st_dev,st.st_ino)!=(link['device'],link['inode']):os.close(fd);fail('patchTargetChanged',409)
        return fd

    def _check(self,p,restoring=False):
        root=self._bound_root(p)
        try:
            if not restoring:
                rules={}
                for change in p['files']:
                    if PurePosixPath(change['path']).name=='.gitignore':
                        rules[change['path']]=decode(change['after'])
                        # Every intermediate rule state must permit verification/rollback.
                        if any(ignored_path(root,PurePosixPath(f['path']).parts,rules) for f in p['files']):fail('patchUnsafe',409)
            for f in p['files']:
                parent,name=parent_fd(root,f['path'])
                try:
                    writable(parent,name)
                finally:os.close(parent)
                actual=current(root,f['path']);old=decode(f['before']);new=decode(f['after'])
                if actual!=old and (not restoring or actual!=new):fail('patchConflict',409)
        finally:os.close(root)

    def review_patch(self,rid):
        from .snapshot_hosted import snapshot_bytes
        with self.patch_lock:
            old=self._load_patch(rid)
            if old and old['state'] in ('applied','applying','restoring','recovery_required'):return self.patch_status(rid)
            with self.changed:
                run=self.get_run(rid)
                if run.status!='completed' or run.coding_state not in ('passed','fixture'):fail('patchUnavailable',409)
                source=self.store.db.execute('SELECT data FROM patch_sources WHERE run_id=?',(rid,)).fetchone()
                if not source:fail('patchUnavailable',409)
                data=snapshot_bytes(self.store,run.snapshot_id);source=json.loads(source[0])
                if source['snapshot_id']!=run.snapshot_id:fail('patchUnavailable',409)
                project=next(x for x in self.store.projects() if x['id']==data['project_id'])
            files=[];totals=[0,0]
            if not 0<len(source['changes'])<=MAX_FILES:fail('patchUnsafe',409)
            for change in source['changes']:
                path=change['path'];before=data['bodies'].get(path);after=source['bodies'].get(path)
                a,b=decode(before),decode(after)
                if digest(a)!=change['before_sha256'] or digest(b)!=change['after_sha256'] or a==b:fail('patchUnsafe',409)
                for side,raw in enumerate((a,b)):
                    if raw is None:continue
                    totals[side]+=len(raw)
                    patch_text(raw)
                files.append({'path':path,'before':before,'after':after})
            if max(totals)>MAX_TOTAL or len({f['path'] for f in files})!=len(files):fail('patchUnsafe',409)
            p={'run_id':rid,'token':str(uuid4()),'snapshot_id':run.snapshot_id,'project_id':data['project_id'],'project_name':project['name'],
               'local_path':data['connection']['path'],'state':'reviewed','error':None,'fixture':run.settings_status=='fixture',
               'changes':source['changes'],'diff':source['diff'],'files':files,'completed':[]}
            try:self._check(p)
            except Exception as exc:
                # Only predefined error codes leave the boundary.
                p.update(state='conflict',error=getattr(exc,'code',None) or 'patchConflict')
            self._save_patch(p);return self.patch_status(rid)

    def _clean_temps(self,p):
        """Explicit recovery may remove only journal-owned, byte-verified temporary links."""
        root=self._bound_root(p)
        try:
            for f in p['files']:
                parent,name=parent_fd(root,f['path'],check_ignore=False)
                try:
                    for key,expected in (('apply_temp',decode(f['after'])),('restore_temp',decode(f['before']))):
                        temp=f.get(key)
                        if not temp or expected is None:continue
                        if '/' in temp or not temp.startswith('.mini-codex-'+p['token']+'-'):fail('patchUnsafe',409)
                        try:fd=os.open(temp,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
                        except FileNotFoundError:continue
                        try:
                            info=os.fstat(fd)
                            if not stat.S_ISREG(info.st_mode) or info.st_size>MAX_FILE or info.st_nlink not in (1,2):fail('patchConflict',409)
                            raw=b''
                            while len(raw)<=MAX_FILE:
                                chunk=os.read(fd,min(65536,MAX_FILE+1-len(raw)))
                                if not chunk:break
                                raw+=chunk
                            after=os.fstat(fd)
                            fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_nlink')
                            if any(getattr(after,k)!=getattr(info,k) for k in fields):fail('patchConflict',409)
                            if raw!=expected:
                                if info.st_nlink!=1 or not expected.startswith(raw):fail('patchConflict',409)
                                try:target_bytes=read_at(root,f['path'])
                                except FileNotFoundError:target_bytes=None
                                baseline=decode(f['before'] if key=='apply_temp' else f['after'])
                                if target_bytes!=baseline:fail('patchConflict',409)
                            if info.st_nlink==2:
                                target=os.stat(name,dir_fd=parent,follow_symlinks=False)
                                if (target.st_dev,target.st_ino)!=(info.st_dev,info.st_ino):fail('patchConflict',409)
                        finally:os.close(fd)
                        os.unlink(temp,dir_fd=parent);os.fsync(parent)
                finally:os.close(parent)
        finally:os.close(root)

    def stop_patch(self,rid):
        # Independent of the journal lock, so a write worker cannot block cancellation.
        event=self.patch_stops.get(rid)
        if event:event.set()
        return self.patch_status(rid)

    def apply_patch(self,rid,token,confirmed,restore=False):
        if confirmed is not True:fail('patchConfirmation',400)
        with self.patch_lock:
            p=self._load_patch(rid)
            if not p or token!=p['token']:fail('patchStale',409)
            target='rolled_back' if restore else 'applied'
            if p['state']==target:return self.patch_status(rid)
            if p['state'] not in (('recovery_required','applied') if restore else ('reviewed',)):fail('patchUnavailable',409)
            try:
                if restore:self._clean_temps(p)
                self._check(p,restoring=restore)
            except Exception:
                if not restore:p.update(state='conflict',error='patchConflict');self._save_patch(p)
                fail('patchConflict',409)
            stop=Event();self.patch_stops[rid]=stop
            for index,f in enumerate(p['files']):
                f.setdefault('apply_temp','.mini-codex-'+p['token']+'-'+str(index)+'-apply')
                f.setdefault('restore_temp','.mini-codex-'+p['token']+'-'+str(index)+'-restore')
            p.update(state='restoring' if restore else 'applying',error=None);self._save_patch(p)
            try:
                for f in reversed(p['files']) if restore else p['files']:
                    if stop.is_set():raise InterruptedError()
                    # Serialize application-owned folder changes with each file publication.
                    with self.changed:
                        root=self._bound_root(p)
                        try:
                            old,new=decode(f['before']),decode(f['after']);actual=current(root,f['path'])
                            if restore:
                                if actual==old:continue
                                if actual!=new:fail('patchConflict',409)
                                replace_file(root,f['path'],new,old,f['restore_temp'])
                            else:replace_file(root,f['path'],old,new,f['apply_temp'])
                        finally:os.close(root)
                    p['completed'].append(('restore:' if restore else '')+f['path']);self._save_patch(p)
                root=self._bound_root(p)
                try:
                    for f in p['files']:
                        if current(root,f['path'])!=decode(f['before'] if restore else f['after']):fail('patchConflict',409)
                finally:os.close(root)
                p['state']=target
            except Exception:
                p.update(state='recovery_required',error='patchInterrupted')
            finally:
                self.patch_stops.pop(rid,None);self._save_patch(p)
            return self.patch_status(rid)

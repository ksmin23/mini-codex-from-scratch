"""Local project inputs: bounded reads, durable reviews, immutable selected snapshots.

No upload, shell execution or modification of the linked source folder occurs here.
"""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
from uuid import uuid4
from pathspec import GitIgnoreSpec

MAX_FILE=262144
MAX_TOTAL=2097152
MAX_FILES=200
MAX_ENTRIES=2000
MAX_REVIEW=8388608
TEXT_SUFFIXES={'.py','.ts','.tsx','.js','.jsx','.json','.toml','.md','.txt','.yaml','.yml','.css','.html','.sh','.sql','.csv','.rs','.ini','.cfg','.xml','.gitignore'}
SKIP_DIRS={'.git','.hg','.svn','node_modules','.venv','venv','__pycache__','target','dist','.next','.ssh','.aws','.azure'}
SECRET_NAMES={'.npmrc','.pypirc','.netrc','credentials','credentials.json','token.json','id_rsa','id_ed25519','secrets.toml','secrets.json'}

def fail(code='folderUnavailable',status=422):
    from .service import RequestError
    raise RequestError(status,code)

def secret(name):
    n=name.lower()
    return n.startswith('.env') or n in SECRET_NAMES or n.endswith(('.pem','.key','.p12','.pfx','.keystore')) or any(s in n for s in ('credential','secret','private_key'))

def root_fd(path):
    # Walk every component without following links, including ancestors of the root.
    if os.name!='posix':fail('workspaceUnsupported')
    if not isinstance(path,str) or not Path(path).is_absolute() or '\0' in path:fail('folderUnavailable')
    fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
    try:
        for component in Path(path).parts[1:]:
            if component in ('.','..'):fail('folderUnavailable')
            next_fd=os.open(component,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=next_fd
        return fd
    except BaseException:
        os.close(fd);raise

def connection(path):
    try:
        if not isinstance(path,str) or not path or len(path)>4096:fail()
        canonical=str(Path(path).expanduser().resolve(strict=True))
        fd=root_fd(canonical)
        try:
            st=os.fstat(fd)
            if not st.st_mode & 0o444 or not st.st_mode & 0o111:fail()
            with os.scandir(fd) as iterator:next(iterator,None)
            return {'id':str(uuid4()),'path':canonical,'device':st.st_dev,'inode':st.st_ino}
        finally:os.close(fd)
    except (OSError,ValueError,RuntimeError):fail()

def read_at(root,path):
    parts=PurePosixPath(path).parts
    if not parts or PurePosixPath(path).is_absolute() or any(p in ('..','.') for p in parts) or '\\' in path:fail('snapshotChanged')
    fd=os.dup(root)
    try:
        for part in parts[:-1]:
            n=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);os.close(fd);fd=n
        f=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        try:
            before=os.fstat(f)
            if not stat.S_ISREG(before.st_mode) or not before.st_mode & 0o444:fail('folderUnavailable')
            if before.st_nlink>1:fail('snapshotChanged')
            if before.st_size>MAX_FILE:fail('workspaceLimits')
            data=b''
            while len(data)<=MAX_FILE:
                chunk=os.read(f,min(65536,MAX_FILE+1-len(data)))
                if not chunk:break
                data+=chunk
            after=os.fstat(f)
            if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):fail('snapshotChanged')
            if len(data)>MAX_FILE:fail('workspaceLimits')
            return data
        finally:os.close(f)
    finally:os.close(fd)

def scan(link):
    fd=root_fd(link['path']);entries=[];bodies={};rules=[];total=0;visited=0;rule_bytes=0
    try:
        st=os.fstat(fd)
        if (st.st_dev,st.st_ino)!=(link['device'],link['inode']):fail('folderUnavailable')
        def walk(directory,relative='',parents=()):
            nonlocal total,visited,rule_bytes
            names=[]
            with os.scandir(directory) as iterator:
                for entry in iterator:
                    names.append(entry.name)
                    if len(names)>MAX_ENTRIES:fail('workspaceLimits')
            names.sort()
            if relative.count('/')>32:fail('workspaceLimits')
            if '.gitignore' in names and stat.S_ISREG(os.stat('.gitignore',dir_fd=directory,follow_symlinks=False).st_mode):
                try:
                    raw=read_at(fd,relative+'.gitignore')
                    rule_bytes+=len(raw)
                    if rule_bytes>MAX_FILE:fail('workspaceLimits')
                    rules.append((relative+'.gitignore',hashlib.sha256(raw).hexdigest()))
                    parents=(*parents,(relative,GitIgnoreSpec.from_lines(raw.decode('utf-8').splitlines())))
                except UnicodeError:fail('ignoreRulesInvalid')
                except ValueError:fail('ignoreRulesInvalid')
                except OSError:fail('folderUnavailable')
            for name in names:
                visited+=1
                if visited>MAX_ENTRIES:fail('workspaceLimits')
                path=relative+name
                if len(path)>1024 or any(ord(c)<32 for c in path) or '\\' in path:fail('workspaceLimits')
                st=os.stat(name,dir_fd=directory,follow_symlinks=False)
                reason=None
                if stat.S_ISLNK(st.st_mode):reason='excludedLink'
                elif secret(name):reason='excludedSecret'
                elif name in SKIP_DIRS:reason='excludedInternal'
                elif not stat.S_ISREG(st.st_mode) and not stat.S_ISDIR(st.st_mode):reason='excludedType'
                elif st.st_nlink>1 and stat.S_ISREG(st.st_mode):reason='excludedLink'
                is_dir=stat.S_ISDIR(st.st_mode)
                if not reason:
                    ignored=False
                    for prefix,spec in parents:
                        result=spec.check_file(path[len(prefix):]+('/' if is_dir else ''))
                        if result.include is not None:ignored=result.include
                    if ignored:reason='excludedIgnore'
                if is_dir and not reason:
                    n=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
                    try:walk(n,path+'/',parents)
                    finally:os.close(n)
                    continue
                row={'path':path,'size':st.st_size if not is_dir else 0,'reason':reason}
                if not reason:
                    if st.st_size>MAX_FILE:row['reason']='excludedSize'
                    elif Path(name).suffix.lower() not in TEXT_SUFFIXES and name not in ('.gitignore','Dockerfile','Makefile','LICENSE'):row['reason']='excludedType'
                    else:
                        data=read_at(fd,path)
                        row['size']=len(data)
                        try:
                            data.decode('utf-8')
                            if b'\0' in data:raise UnicodeError()
                        except UnicodeError:row['reason']='excludedType'
                        else:
                            # Never persist likely credentials even in a misnamed text file.
                            import re
                            if re.search(rb'sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',data):row['reason']='excludedSecret'
                            else:
                                total+=len(data)
                                if total>MAX_REVIEW:fail('workspaceLimits')
                                row['sha256']=hashlib.sha256(data).hexdigest();bodies[path]=base64.b64encode(data).decode()
                entries.append(row)
        walk(fd)
        # Re-read eligible bytes/rules so a changing scan cannot become a confirmed review.
        for row in entries:
            if not row['reason'] and hashlib.sha256(read_at(fd,row['path'])).hexdigest()!=row['sha256']:fail('snapshotChanged')
        for path,digest in rules:
            if hashlib.sha256(read_at(fd,path)).hexdigest()!=digest:fail('snapshotChanged')
        fingerprint=hashlib.sha256(json.dumps({'entries':entries,'rules':rules},sort_keys=True).encode()).hexdigest()
        return {'entries':entries,'bodies':bodies,'fingerprint':fingerprint,'rules':rules}
    finally:os.close(fd)

class Workspaces:
    def project_info(self,p):
        state=self.store.db.execute('SELECT data FROM project_workspaces WHERE project_id=?',(p['id'],)).fetchone()
        state=json.loads(state[0]) if state else {'revision':0,'connection':None}
        link=state['connection'];status='folderDisconnected'
        if link:
            try:
                fd=root_fd(link['path'])
                try:
                    st=os.fstat(fd)
                    if not st.st_mode & 0o444 or not st.st_mode & 0o111 or (st.st_dev,st.st_ino)!=(link['device'],link['inode']):fail()
                    with os.scandir(fd) as iterator:next(iterator,None)
                finally:os.close(fd)
                status='folderConnected'
            except Exception:status='folderUnavailable'
        latest=self.store.db.execute('SELECT data FROM code_snapshots WHERE project_id=? ORDER BY rowid DESC LIMIT 1',(p['id'],)).fetchone()
        latest=json.loads(latest[0]) if latest else None
        return {**p,'folder_revision':state['revision'],'folder':link,'folder_status':status,
                'execution_environment':state.get('execution_environment',self.settings.execution_environment),
                'snapshot':{k:v for k,v in latest.items() if k!='bodies'} if latest else None}

    def folder_change(self,pid,path,revision):
        with self.changed:
            self.check_project(pid)
            p=self.project_info(next(p for p in self.store.projects() if p['id']==pid))
            if type(revision)is not int or revision!=p['folder_revision']:fail('folderConflict',409)
            link=connection(path) if path is not None else None
            state={'revision':revision+1,'connection':link,'execution_environment':p['execution_environment']}
            with self.store.db:self.store.db.execute('INSERT INTO project_workspaces VALUES(?,?) ON CONFLICT(project_id) DO UPDATE SET data=excluded.data',(pid,json.dumps(state)))
            return self.project_info({'id':pid,'name':p['name']})

    def folder_review(self,pid):
        from .service import now
        with self.changed:
            self.check_project(pid);p=self.project_info(next(p for p in self.store.projects() if p['id']==pid))
            if p['folder_status']!='folderConnected':fail()
            try:data=scan(p['folder'])
            except OSError:fail()
            review={'id':str(uuid4()),'project_id':pid,'connection':p['folder'],'folder_revision':p['folder_revision'],'created_at':now(),**data}
            with self.store.db:self.store.db.execute('INSERT INTO code_reviews VALUES(?,?,?)',(review['id'],pid,json.dumps(review)))
            return {k:v for k,v in review.items() if k!='bodies'}

    def confirm_snapshot(self,pid,review_id,paths,request_id):
        from .service import now
        from uuid import UUID
        try:
            request_id=str(UUID(request_id));review_id=str(UUID(review_id))
        except (ValueError,TypeError,AttributeError):fail('invalidInput',400)
        if not isinstance(paths,list) or not paths or len(paths)>MAX_FILES or any(not isinstance(p,str) for p in paths) or len(set(paths))!=len(paths):fail('workspaceLimits')
        with self.changed:
            self.check_project(pid)
            old=self.store.db.execute('SELECT data FROM code_snapshots WHERE id=?',(request_id,)).fetchone()
            if old:
                result=json.loads(old[0])
                if result['project_id']!=pid or result['review_id']!=review_id or sorted(paths)!=[e['path']for e in result['entries']]:fail('folderConflict',409)
                return {k:v for k,v in result.items() if k!='bodies'}
            row=self.store.db.execute('SELECT data FROM code_reviews WHERE id=? AND project_id=?',(review_id,pid)).fetchone()
            if not row:fail('snapshotChanged',409)
            review=json.loads(row[0]);p=self.project_info(next(p for p in self.store.projects() if p['id']==pid))
            if p['folder_revision']!=review['folder_revision'] or p['folder']!=review['connection']:fail('snapshotChanged',409)
            allowed={e['path']:e for e in review['entries'] if not e['reason']}
            if any(path not in allowed for path in paths):fail('snapshotChanged',409)
            entries=[allowed[path] for path in sorted(paths)]
            if sum(e['size']for e in entries)>MAX_TOTAL:fail('workspaceLimits')
            try:current=scan(p['folder'])
            except OSError:fail()
            if current['fingerprint']!=review['fingerprint']:fail('snapshotChanged',409)
            result={'id':request_id,'project_id':pid,'review_id':review_id,'connection':review['connection'],'folder_revision':review['folder_revision'],
                    'created_at':now(),'entries':entries,'total_bytes':sum(e['size']for e in entries),'bodies':{path:review['bodies'][path]for path in sorted(paths)}}
            with self.store.db:self.store.db.execute('INSERT INTO code_snapshots VALUES(?,?,?)',(request_id,pid,json.dumps(result)))
            return {k:v for k,v in result.items() if k!='bodies'}

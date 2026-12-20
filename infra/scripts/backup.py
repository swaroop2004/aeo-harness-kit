"""Client-only ZIP backups with a SHA-256 manifest. Backup and restore default to dry-run."""
import argparse, hashlib, json, os, pathlib, re, shutil, stat, tempfile, zipfile
import common

DEFAULT_LIMIT = 2 * 1024 * 1024 * 1024
MAX_FILES = 100000
MAX_MANIFEST = 16 * 1024 * 1024
AREAS = ('knowledge', 'output', 'input')
RESERVED = {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}


def digest(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def relative_path(name):
    if not isinstance(name,str) or not name or '\\' in name or '\x00' in name:
        raise ValueError('Invalid archive path')
    parts=name.split('/')
    if any(not p or p in ('.','..') or ':' in p or p.endswith((' ','.')) or
           p.split('.')[0].upper() in RESERVED for p in parts):
        raise ValueError('Unsafe archive path: '+name)
    if parts[0] not in AREAS and not (len(parts)==1 and parts[0]=='README.md'):
        raise ValueError('Archive path is outside client data areas: '+name)
    return pathlib.PurePosixPath(name)


def secret_path(rel):
    return any(p=='.harness' or p=='.env' or p.startswith('.env.') or p.endswith('.credentials.json')
               or 'service-account' in p.lower() for p in rel.parts)


def checked_path(base, rel):
    target=base.joinpath(*relative_path(str(rel)).parts)
    common.within(base,target)
    current=base
    for part in target.relative_to(base).parts:
        current=current/part
        if current.is_symlink() or (getattr(current,'is_junction',lambda:False)()):
            raise ValueError('Symlinks and junctions are not allowed: '+str(current))
    return target


def backup(slug, archive=None, apply=False, max_bytes=DEFAULT_LIMIT):
    if type(max_bytes) is not int or max_bytes<1: raise ValueError('Byte limit must be positive')
    base=common.client_dir(slug)
    raw=common.CLIENTS/slug
    if raw.is_symlink() or getattr(raw,'is_junction',lambda:False)(): raise ValueError('Linked client root is not allowed')
    stamp=common.now().replace(':','-').replace('+','_')
    archive=pathlib.Path(archive).resolve() if archive else common.STATE/'backups'/f'{slug}-{stamp}.zip'
    archive=archive.resolve()
    if archive.is_relative_to(base): raise ValueError('Backup destination must be outside the client folder')
    if archive.exists(): raise ValueError('Archive already exists; choose another destination')
    files=[]; excluded=[]; total=0
    candidates=[]
    for area in AREAS:
        directory=base/area
        if directory.exists():
            if directory.is_symlink() or getattr(directory,'is_junction',lambda:False)(): raise ValueError('Linked client area is not allowed')
            candidates.extend(directory.rglob('*'))
    if (base/'README.md').is_file(): candidates.append(base/'README.md')
    for p in sorted(candidates,key=lambda p:str(p)):
        rel=p.relative_to(base)
        if secret_path(rel):
            if p.is_file(): excluded.append(rel.as_posix())
            continue
        p=checked_path(base,rel.as_posix())
        if not p.is_file(): continue
        size=p.stat().st_size; total+=size
        if total>max_bytes: raise ValueError('Client backup exceeds uncompressed byte limit')
        if len(files)>=MAX_FILES: raise ValueError('Client backup exceeds file limit')
        files.append({'path':rel.as_posix(),'size':size,'sha256':digest(p)})
    manifest={'schema_version':1,'client':slug,'created_at':common.now(),'total_bytes':total,'files':files,'excluded_secrets':excluded}
    report={'client':slug,'archive':str(archive),'apply':apply,'files':len(files),'total_bytes':total,'excluded_secrets':excluded}
    if not apply: return report
    archive.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=archive.name+'.',suffix='.tmp',dir=archive.parent); os.close(fd)
    tmp=pathlib.Path(tmp)
    created=False
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,allowZip64=True) as z:
            z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,sort_keys=True))
            for item in files:
                p=checked_path(base,item['path'])
                if p.stat().st_size!=item['size'] or digest(p)!=item['sha256']:
                    raise ValueError('Client file changed during backup: '+item['path'])
                z.write(p,'files/'+item['path'])
        # Validate bytes actually archived before exposing the backup.
        preflight(slug,tmp,max_bytes=max_bytes,check_existing=False)
        with archive.open('xb') as out:
            created=True
            with tmp.open('rb') as source: shutil.copyfileobj(source,out)
    except Exception:
        # Only remove an archive created by this invocation, never an existing destination.
        if created: archive.unlink(missing_ok=True)
        raise
    finally: tmp.unlink(missing_ok=True)
    return report


def preflight(slug, archive, max_bytes=DEFAULT_LIMIT, check_existing=True):
    if not isinstance(slug,str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,60}',slug): raise ValueError('Invalid client slug')
    if type(max_bytes) is not int or max_bytes<1: raise ValueError('Byte limit must be positive')
    raw=common.CLIENTS/slug
    if raw.is_symlink() or getattr(raw,'is_junction',lambda:False)(): raise ValueError('Linked client root is not allowed')
    base=common.within(common.CLIENTS,raw)
    archive=pathlib.Path(archive).resolve()
    if not archive.is_file() or archive.stat().st_size>max_bytes+MAX_MANIFEST:
        raise ValueError('Archive missing or exceeds compressed byte limit')
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        if len(infos)>MAX_FILES+1: raise ValueError('Archive exceeds file count limit')
        names=[i.filename for i in infos]
        if len({n.casefold() for n in names})!=len(names): raise ValueError('Duplicate archive entries')
        for info in infos:
            if info.flag_bits & 1: raise ValueError('Encrypted archives are not supported')
            if info.is_dir() or stat.S_ISLNK(info.external_attr>>16): raise ValueError('Directory/symlink archive entries are not allowed')
            mode=stat.S_IFMT(info.external_attr>>16)
            if mode not in (0,stat.S_IFREG): raise ValueError('Special archive entries are not allowed')
        try: mi=z.getinfo('manifest.json')
        except KeyError: raise ValueError('Archive manifest missing')
        if mi.file_size>MAX_MANIFEST: raise ValueError('Manifest exceeds size limit')
        manifest=json.loads(z.read(mi))
        if not isinstance(manifest,dict) or manifest.get('schema_version')!=1 or manifest.get('client')!=slug:
            raise ValueError('Archive schema or client mismatch')
        entries=manifest.get('files')
        if not isinstance(entries,list) or len(entries)>MAX_FILES: raise ValueError('Invalid manifest files')
        expected={'manifest.json'}; paths=set(); total=0; targets=[]
        for item in entries:
            if not isinstance(item,dict): raise ValueError('Invalid manifest entry')
            rel=relative_path(item.get('path'))
            if secret_path(rel): raise ValueError('Archive contains excluded secrets/runtime state')
            if str(rel).casefold() in paths: raise ValueError('Duplicate manifest path')
            paths.add(str(rel).casefold())
            size=item.get('size'); sha=item.get('sha256')
            if type(size) is not int or size<0 or not isinstance(sha,str) or not re.fullmatch('[a-f0-9]{64}',sha): raise ValueError('Invalid manifest size/hash')
            total+=size
            if total>max_bytes: raise ValueError('Archive exceeds uncompressed byte limit')
            name='files/'+str(rel); expected.add(name)
            try: info=z.getinfo(name)
            except KeyError: raise ValueError('Manifest file absent from archive: '+str(rel))
            if info.file_size!=size: raise ValueError('Manifest size mismatch: '+str(rel))
            h=hashlib.sha256(); read=0
            with z.open(info) as src:
                for chunk in iter(lambda:src.read(1024*1024),b''):
                    read+=len(chunk)
                    if read>size or read>max_bytes: raise ValueError('Decompression limit exceeded')
                    h.update(chunk)
            if read!=size or h.hexdigest()!=sha: raise ValueError('Archive checksum mismatch: '+str(rel))
            target=checked_path(base,str(rel))
            if check_existing:
                for parent in target.parents:
                    if parent==base.parent: break
                    if parent.exists() and not parent.is_dir(): raise ValueError('Restore parent is not a directory: '+str(parent))
                if target.exists() and (not target.is_file() or target.stat().st_size!=size or digest(target)!=sha):
                    raise ValueError('Restore would overwrite an existing different file: '+str(rel))
            targets.append((item,target))
        if set(names)!=expected: raise ValueError('Unmanifested or unexpected archive entry')
        for path in paths:
            parts=path.split('/')
            if any('/'.join(parts[:i]) in paths for i in range(1,len(parts))):
                raise ValueError('Archive file conflicts with another file parent directory')
        if manifest.get('total_bytes')!=total: raise ValueError('Manifest total size mismatch')
        return manifest,targets


def restore(slug, archive, apply=False, max_bytes=DEFAULT_LIMIT):
    archive=pathlib.Path(archive).resolve()
    manifest,targets=preflight(slug,archive,max_bytes=max_bytes)
    new=[(item,target) for item,target in targets if not target.exists()]
    report={'client':slug,'archive':str(archive),'apply':apply,'files':len(targets),'new_files':len(new),
            'identical_files':len(targets)-len(new),'total_bytes':manifest['total_bytes']}
    if not apply: return report
    # Entire archive and destination plan were validated before any filesystem writes.
    common.STATE.mkdir(parents=True,exist_ok=True)
    created=[]; created_dirs=[]
    base=common.within(common.CLIENTS,common.CLIENTS/slug)
    with tempfile.TemporaryDirectory(prefix='restore-',dir=common.STATE) as staging:
        with zipfile.ZipFile(archive) as z:
            for index,(item,_) in enumerate(new):
                p=pathlib.Path(staging)/str(index)
                with z.open('files/'+item['path']) as source,p.open('xb') as out: shutil.copyfileobj(source,out)
                if digest(p)!=item['sha256']: raise ValueError('Archive changed after preflight')
        try:
            for index,(item,target) in enumerate(new):
                target=checked_path(base,item['path'])
                missing=[]; parent=target.parent
                while not parent.exists(): missing.append(parent); parent=parent.parent
                for directory in reversed(missing): directory.mkdir(); created_dirs.append(directory)
                with target.open('xb') as out:
                    created.append(target)
                    with (pathlib.Path(staging)/str(index)).open('rb') as source: shutil.copyfileobj(source,out)
        except Exception:
            for target in reversed(created):
                checked_path(base,target.relative_to(base).as_posix()).unlink(missing_ok=True)
            for directory in reversed(created_dirs):
                if directory==base or directory.is_relative_to(base): directory.rmdir()
            raise
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['backup','restore']); ap.add_argument('client'); ap.add_argument('--archive')
    ap.add_argument('--apply',action='store_true'); ap.add_argument('--max-bytes',type=int,default=DEFAULT_LIMIT)
    a=ap.parse_args()
    if a.action=='restore' and not a.archive: ap.error('restore requires --archive')
    try:
        operation=backup if a.action=='backup' else restore
        print(json.dumps(operation(a.client,a.archive,a.apply,a.max_bytes),indent=2))
    except (ValueError,OSError,zipfile.BadZipFile,json.JSONDecodeError) as e: ap.exit(1,str(e)+'\n')

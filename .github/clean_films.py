"""Resolve public removal requests against the repository, never against user-supplied paths."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

BUILTIN = {'complete','playful','subs','qiaozhou','pro'}
UPLOAD = re.compile(r'uploads/[^/\\\x00-\x1f]+\.(?:mp4|m4v|mov|webm)',re.I)

def git(*args):
    return subprocess.check_output(['git','--literal-pathspecs',*args]).decode()

def digest(rev, path):
    return hashlib.sha256(('remove-v1:'+rev+':/'+path).encode()).hexdigest()

def apply(requests):
    if not isinstance(requests,dict) or requests.get('format')!=1:
        raise ValueError('Unexpected request list')
    if len(requests)==1:
        return
    files=set(git('ls-tree','-rz','--name-only','HEAD').split('\0'))
    paths={p for p in files if UPLOAD.fullmatch(p)} | {i+'.mp4' for i in BUILTIN if i+'.mp4' in files}
    # Only accept a digest bound to a commit on main and an unmodified video.
    history=set(git('rev-list','--first-parent','HEAD').splitlines())
    revisions={v for v in requests.values() if isinstance(v,str) and v in history}
    selected=set()
    for path in paths:
        for rev in revisions:
            if requests.get(digest(rev,path))!=rev:
                continue
            if git('log','-1','--format=%H',rev+'..HEAD','--',path):
                continue
            selected.add(path)
            break
    if not selected:
        return
    remove=set(selected)
    ids={p[:-4] for p in selected if '/' not in p}
    if ids:
        for i in ids:
            remove.update({i+'.jpg','smooth/'+i+'.mp4','lite/'+i+'.mp4'} & files)
        if 'pro' in ids and 'pro-compat.mp4' in files:
            remove.add('pro-compat.mp4')
        page=Path('index.html')
        lines=page.read_text().splitlines(keepends=True)
        def update(prefix,mutate):
            n,=[n for n,line in enumerate(lines) if line.startswith(prefix)]
            obj=json.loads(lines[n][len(prefix):])
            mutate(obj)
            lines[n]=prefix+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n'
        def drop(data):
            if not ids <= {f['id'] for f in data['films']}:
                raise ValueError('Catalog mismatch')
            data['films']=[f for f in data['films'] if f['id'] not in ids]
        update('const data=',drop)
        update('const covers=',lambda covers:[covers.pop(i,None) for i in ids])
        page.write_text(''.join(lines))
        git('add','--','index.html')
    git('update-index','--force-remove','--',*sorted(remove))
    expected=remove|({'index.html'} if ids else set())
    changed=set(git('diff','--cached','--name-only','--no-renames','-z').split('\0'))-{''}
    if changed!=expected:
        raise ValueError('Unexpected staging paths')
    print('Confirmed video removals:',len(selected))

if __name__=='__main__':
    apply(json.load(sys.stdin))

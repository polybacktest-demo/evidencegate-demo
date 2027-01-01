"""Fixed-host, read-only evidence sources; validate provenance and exact identity."""
from __future__ import annotations
from receipt_binding import parse,bind
import base64,datetime as dt,hashlib,json,re,urllib.request
from urllib.parse import quote,urlsplit

OWNER=re.compile(r'^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$')
REPO=re.compile(r'^[A-Za-z0-9_.-]{1,100}$')
SHA256=re.compile(r'^[0-9a-f]{64}$')
SHA1=re.compile(r'^[0-9a-f]{40}$')
TTL=60

def now():return dt.datetime.now(dt.timezone.utc)
def valid_repo(repo):
    if not isinstance(repo,str) or repo.count('/')!=1:return False
    owner,name=repo.split('/')
    return bool(OWNER.fullmatch(owner) and REPO.fullmatch(name) and name not in ('.','..') and not name.lower().endswith('.git'))
def repo_url(repo):
    if not valid_repo(repo):raise ValueError('invalid repository identity')
    return 'https://api.github.com/repos/'+'/'.join(quote(part,safe='') for part in repo.split('/'))
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

def fetch_json(url):
    # No credentialed requests and no arbitrary destination or redirections.
    u=urlsplit(url)
    if u.scheme!='https' or u.netloc!='api.github.com' or not u.path.startswith('/repos/') or u.fragment or u.query:raise ValueError('disallowed endpoint')
    req=urllib.request.Request(url,headers={'Accept':'application/vnd.github+json','User-Agent':'EvidenceGate-readonly-demo'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=10) as res:
        if res.status!=200 or res.geturl()!=url:raise ValueError('endpoint mismatch')
        raw=res.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError('oversized response')
    payload=parse(raw)
    if not isinstance(payload,dict):raise ValueError('invalid JSON object')
    return {'url':url,'retrieved_at':now().isoformat(),'sha256':hashlib.sha256(raw).hexdigest(),'payload':payload,'raw':raw}

def validate_envelope(evidence,expected_url):
    if not isinstance(evidence,dict) or evidence.get('url')!=expected_url or not isinstance(evidence.get('sha256'),str) or not SHA256.fullmatch(evidence['sha256']):raise ValueError('evidence provenance mismatch')
    t=dt.datetime.fromisoformat(evidence['retrieved_at'])
    if t.tzinfo is None or not 0<=(now()-t).total_seconds()<=TTL:raise ValueError('stale or future evidence')
    payload=bind(evidence)['payload']
    if expected_url.startswith('https://api.github.com/') and len(evidence['raw'])>2_000_000: raise ValueError('oversized response')
    if not isinstance(payload,dict):raise ValueError('invalid evidence payload')
    return payload

def validate_metadata(evidence,repo):
    p=validate_envelope(evidence,repo_url(repo))
    if not isinstance(p.get('full_name'),str) or p['full_name'].lower()!=repo.lower() or p.get('private') is not False:raise ValueError('repository identity mismatch or not public')
    return p

def valid_git_ref(name):
    # Conservative allowed subset: no traversals, URL controls or ambiguous syntax.
    return (isinstance(name,str) and 1<=len(name)<=200 and bool(re.fullmatch(r'[A-Za-z0-9_.\-/]+',name))
            and all(x and x not in ('.','..') and not x.endswith('.lock') and not x.startswith('.') for x in name.split('/'))
            and '..' not in name and not name.endswith('.'))

def corroboration_url(repo,metric,value):
    root=repo_url(repo)
    if metric=='license':return root+'/license'
    if metric=='default branch' and valid_git_ref(value):return root+'/branches/'+quote(value,safe='')
    raise ValueError('unsupported corroboration')

def corroborate(evidence,repo,metric,value):
    url=corroboration_url(repo,metric,value);p=validate_envelope(evidence,url)
    if metric=='license':
        detected=p.get('license') or {};spdx=detected.get('spdx_id')
        if not isinstance(value,str) or value in ('NOASSERTION','NONE','') or spdx!=value:raise ValueError('license detectors disagree or no assertion')
        # File hash on the license endpoint is independently reconstructed from its bytes.
        if p.get('encoding')!='base64' or not isinstance(p.get('content'),str):raise ValueError('license file bytes unavailable')
        raw=base64.b64decode(''.join(p['content'].split()),validate=True)
        actual_git=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()
        if p.get('sha')!=actual_git:raise ValueError('license blob hash mismatch')
        html=p.get('html_url')
        if not isinstance(html,str):raise ValueError('license file link missing')
        u=urlsplit(html)
        if u.scheme!='https' or u.netloc!='github.com' or not u.path.lower().startswith('/'+repo.lower()+'/blob/'):raise ValueError('license file belongs to a different repository')
        proof={'detected_spdx':spdx,'license_file_sha256':hashlib.sha256(raw).hexdigest(),'git_blob_sha1':actual_git,'file_url':html}
    else:
        commit=p.get('commit') or {};sha=commit.get('sha');cu=commit.get('url')
        if p.get('name')!=value or not isinstance(sha,str) or not SHA1.fullmatch(sha) or cu!=repo_url(repo)+'/commits/'+sha:
            # Github may canonicalize owner casing; match identity only case-insensitively.
            if p.get('name')!=value or not isinstance(sha,str) or not SHA1.fullmatch(sha) or not isinstance(cu,str) or cu.lower()!=(repo_url(repo)+'/commits/'+sha).lower():raise ValueError('branch identity or commit mismatch')
        proof={'branch':value,'head_commit_sha':sha}
    return {'evidence_url':url,'evidence_sha256':evidence['sha256'],'retrieved_at':evidence['retrieved_at'],**proof}

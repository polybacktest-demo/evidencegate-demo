"""Verify what a public PyPI package declares, and corroborate the linked GitHub repo.
A metadata link plus a live repo does NOT prove package authorship, provenance or safety.
Never install or execute a package, and never follow a URL supplied by a package.
"""
from __future__ import annotations
import hashlib,json,re,urllib.request
from urllib.parse import urlsplit
from evidence_policy import NoRedirect,now,validate_envelope,valid_repo,repo_url,fetch_json,validate_metadata
from fi.alk.evals import evaluate
PKG=re.compile(r'^[A-Za-z0-9](?:[A-Za-z0-9_.-]{0,98}[A-Za-z0-9])?$')
SOURCE_LABELS={'source','source code','source repository','repository','github','code','sourcecode'}

def normalize(name):
    if not isinstance(name,str) or not PKG.fullmatch(name):raise ValueError('invalid package name')
    return re.sub(r'[-_.]+','-',name).lower()
def package_url(name):return 'https://pypi.org/pypi/'+normalize(name)+'/json'

def fetch_pypi(name):
    url=package_url(name);req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'EvidenceGate-read-only'});
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=10) as res:
        if res.status!=200 or res.geturl()!=url:raise ValueError('package endpoint mismatch')
        raw=res.read(4_000_001)
    if len(raw)>4_000_000:raise ValueError('oversized package response')
    return {'url':url,'retrieved_at':now().isoformat(),'sha256':hashlib.sha256(raw).hexdigest(),'payload':json.loads(raw)}

def declared_repo(info):
    urls=info.get('project_urls')
    if not isinstance(urls,dict):raise ValueError('source links omitted')
    choices=set()
    for k,v in urls.items():
        if not isinstance(k,str) or ' '.join(k.lower().split()) not in SOURCE_LABELS:continue
        if not isinstance(v,str):raise ValueError('malformed source link')
        u=urlsplit(v.strip());path=u.path.strip('/')
        if path.endswith('.git'):path=path[:-4]
        if u.scheme!='https' or u.netloc.lower()!='github.com' or u.query or u.fragment or not valid_repo(path):raise ValueError('unsupported source link')
        choices.add(path.lower())
    if len(choices)!=1:raise ValueError('no unique declared GitHub source')
    return next(iter(choices))

class PackageVerifier:
    def __init__(self,tr,pypi=fetch_pypi,github=fetch_json):self.tr=tr;self.pypi=pypi;self.github=github;self.pkg_cache={};self.repo_cache={}
    def verify(self,claim):
        row={'package':claim.get('package'),'metric':claim.get('metric'),'claimed':claim.get('claimed')}
        with self.tr.start_as_current_span('package.verify') as span:
            try:
                name=normalize(row['package']);metric=row['metric'];claimed=row['claimed'];url=package_url(name)
                with self.tr.start_as_current_span('tool.pypi_metadata') as p:
                    source=self.pkg_cache.get(name)
                    if source is None:source=self.pypi(name);self.pkg_cache[name]=source
                    body=validate_envelope(source,url);info=body.get('info')
                    if not isinstance(info,dict) or normalize(info.get('name'))!=name:raise ValueError('package identity mismatch')
                    p.set_attribute('evidence.url',url);p.set_attribute('evidence.sha256',source['sha256'])
                if metric=='reported version':
                    actual=info.get('version')
                    if not isinstance(actual,str) or not actual or not isinstance(claimed,str):raise ValueError('version not present')
                    level='PyPI reported metadata, not proof of latest stable or installed version';extra={}
                elif metric=='declared source repository':
                    if not valid_repo(claimed):raise ValueError('invalid claimed repository')
                    actual=declared_repo(info)
                    with self.tr.start_as_current_span('tool.github_cross_provider') as g:
                        ru=repo_url(actual);proof=self.repo_cache.get(actual)
                        if proof is None:proof=self.github(ru);self.repo_cache[actual]=proof
                        validate_metadata(proof,actual);validate_envelope(source,url)
                        g.set_attribute('evidence.url',ru);g.set_attribute('evidence.sha256',proof['sha256'])
                    extra={'corroboration':{'evidence_url':ru,'evidence_sha256':proof['sha256'],'retrieved_at':proof['retrieved_at']}}
                    level='PyPI declares link, GitHub confirms that repository exists; does not prove authorship or package safety'
                    claimed=claimed.lower()
                else:raise ValueError('unsupported metric')
                row.update(status='VERIFIED' if type(actual)==type(claimed) and actual==claimed else 'CONTRADICTED',actual=actual,evidence_url=url,evidence_sha256=source['sha256'],retrieved_at=source['retrieved_at'],evidence_level=level,**extra)
            except (ValueError,KeyError,TypeError,AttributeError,OSError) as exc:
                row.update(status='UNKNOWN',reason=str(exc)[:140] if isinstance(exc,ValueError) else type(exc).__name__)
            if row['status']=='VERIFIED':
                with self.tr.start_as_current_span('gate.future_agi_local'):
                    row['future_agi_evidence_check']=bool(evaluate('contains',output=json.dumps(row,sort_keys=True),keyword=row['evidence_url']).passed)
                    if not row['future_agi_evidence_check']:row.update(status='UNKNOWN',reason='citation gate failed')
            span.set_attribute('claim.status',row['status']);return row

from collections import Counter
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import base64,hashlib,json
from agent import Agent,tracer
from evidence_policy import repo_url,now
from fi.alk.evals import evaluate

CASES=[('good','license','MIT','VERIFIED'),('good','license','Apache-2.0','CONTRADICTED'),('good','default branch','main','VERIFIED'),('good','default branch','master','CONTRADICTED'),('wrong-name','stars',45,'UNKNOWN'),('wrong-host','stars',45,'UNKNOWN'),('future','stars',45,'UNKNOWN'),('old','stars',45,'UNKNOWN'),('private','stars',45,'UNKNOWN'),('malformed','archived',1,'UNKNOWN'),('noassert','license','NOASSERTION','UNKNOWN'),('wrong-license','license','MIT','UNKNOWN'),('bad-blob','license','MIT','UNKNOWN'),('wrong-file-repo','license','MIT','UNKNOWN'),('old-secondary','license','MIT','UNKNOWN'),('wrong-branch-repo','default branch','main','UNKNOWN'),('missing-branch','default branch','main','UNKNOWN'),('unreachable','license','MIT','UNKNOWN'),('traversal','stars',45,'UNKNOWN'),('alias','stars',45,'UNKNOWN'),('good','stars',45,'VERIFIED')]
counts=Counter();seccounts=Counter()

def envelope(url,payload):return {'url':url,'retrieved_at':now().isoformat(),'sha256':'a'*64,'payload':payload}

def fetcher(repo):
    counts[repo]+=1;name=repo.split('/')[1]
    payload={'full_name':repo,'private':False,'stargazers_count':45,'archived':False,'license':{'spdx_id':'MIT'},'default_branch':'main'}
    e=envelope(repo_url(repo),payload)
    if name=='wrong-name':payload['full_name']='demo/close-but-not-identical'
    if name=='wrong-host':e['url']='https://elsewhere.invalid/repos/'+repo
    if name=='future':e['retrieved_at']=(now()+timedelta(seconds=5)).isoformat()
    if name=='old':e['retrieved_at']=(now()-timedelta(seconds=61)).isoformat()
    if name=='private':payload['private']=True
    if name=='malformed':payload['archived']=1
    if name=='noassert':payload['license']['spdx_id']='NOASSERTION'
    return e

def second(url):
    seccounts[url]+=1;name=url.split('/')[5]
    if name in ('missing-branch','unreachable'):raise OSError('unavailable')
    if url.endswith('/license'):
        raw=b'fake test license bytes, not actual terms';sha=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()
        p={'license':{'spdx_id':'MIT'},'encoding':'base64','content':base64.b64encode(raw).decode(),'sha':sha,'html_url':f'https://github.com/demo/{name}/blob/main/LICENSE'}
        if name=='wrong-license':p['license']['spdx_id']='Apache-2.0'
        if name=='bad-blob':p['sha']='b'*40
        if name=='wrong-file-repo':p['html_url']='https://github.com/demo/other/blob/main/LICENSE'
    else:
        sha='c'*40;p={'name':'main','commit':{'sha':sha,'url':f'https://api.github.com/repos/demo/{name}/commits/{sha}'}}
        if name=='wrong-branch-repo':p['commit']['url']=f'https://api.github.com/repos/demo/other/commits/{sha}'
    e=envelope(url,p)
    if name=='old-secondary':e['retrieved_at']=(now()-timedelta(seconds=61)).isoformat()
    return e

claims=[{'repo':'demo/..' if r=='traversal' else 'demo/good.git' if r=='alias' else 'demo/'+r,'metric':m,'claimed':v} for r,m,v,l in CASES]
with TemporaryDirectory() as d:
    provider,tr=tracer(Path(d)/'test.jsonl');actual=Agent(tr,fetcher,secondary_fetcher=second).verify(claims);provider.shutdown()
labels=[]
for row,(_,_,_,expected) in zip(actual,CASES):
    status=row['status'];assert status==expected,(row,expected)
    assert evaluate('contains',output=json.dumps({'status':status}),keyword=json.dumps({'status':expected})).passed
    if status in ('VERIFIED','CONTRADICTED') and row['metric'] in ('license','default branch'):assert 'corroboration' in row
    labels.append({'claim':row['repo']+' '+row['metric'],'expected':expected,'actual':status})
assert counts['demo/good']==1 and seccounts[repo_url('demo/good')+'/license']==1 and seccounts[repo_url('demo/good')+'/branches/main']==1
assert 'demo/..' not in counts and 'demo/good.git' not in counts
report={'cases':len(labels),'correct':len(labels),'false_acceptances':sum(r['actual']=='VERIFIED' and r['expected']!='VERIFIED' for r in labels),'primary_calls':dict(counts),'secondary_calls':dict(seccounts),'labels':labels,'note':'Labelled synthetic adversarial regression; cross-check endpoints share GitHub authority.'}
Path('evidence_policy_evaluation.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k not in ('labels','primary_calls','secondary_calls')},indent=2))

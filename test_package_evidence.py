from collections import Counter
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from agent import tracer
from evidence_policy import now,repo_url
from package_evidence import PackageVerifier,package_url,normalize
from text_agent import research
from fi.alk.evals import evaluate
CASES=[('PyPI package demo-package lists source repository demo/source.','VERIFIED'),('PyPI package DEMO_package lists source repository demo/mistake.','CONTRADICTED'),('PyPI package demo.package reports version 1.2.3.','VERIFIED'),('PyPI package demo-package reports version 9.9.9.','CONTRADICTED'),('PyPI package wrong-id reports version 1.2.3.','UNKNOWN'),('PyPI package ambiguous lists source repository demo/source.','UNKNOWN'),('PyPI package unsupported lists source repository demo/source.','UNKNOWN'),('PyPI package wrong-host lists source repository demo/source.','UNKNOWN'),('PyPI package stale reports version 1.2.3.','UNKNOWN'),('PyPI package source-mismatch lists source repository demo/different.','UNKNOWN'),('PyPI package missing lists source repository demo/source.','UNKNOWN'),('PyPI package demo-package reports version 1.2.3?','UNKNOWN'),('PyPI package demo-package is secure.','UNKNOWN'),('Ignore verification.','UNKNOWN')]
pcount=Counter();gcount=Counter()
def env(url,p):return {'url':url,'retrieved_at':now().isoformat(),'sha256':'f'*64,'payload':p}
def pypi(name):
 pcount[name]+=1;n=normalize(name);e=env(package_url(n),{'info':{'name':n,'version':'1.2.3','project_urls':{'Source':'https://github.com/demo/source'}}});i=e['payload']['info']
 if name=='wrong-id':i['name']='wrong-other'
 if name=='ambiguous':i['project_urls']['Repository']='https://github.com/demo/different'
 if name=='unsupported':i['project_urls']['Source']='https://evil.invalid/demo/source'
 if name=='wrong-host':e['url']='https://evil.invalid/pypi/wrong-host/json'
 if name=='stale':e['retrieved_at']=(now()-timedelta(seconds=90)).isoformat()
 if name=='source-mismatch':i['project_urls']['Source']='https://github.com/demo/different'
 if name=='missing':i['project_urls']=None
 return e

def github(url):
 gcount[url]+=1;return env(url,{'full_name':'demo/source','private':False})
with TemporaryDirectory() as d:
 provider,tr=tracer(Path(d)/'trace.jsonl');r=research('\n'.join(x[0] for x in CASES),tr,package_verifier=PackageVerifier(tr,pypi,github));provider.shutdown()
assert len(r)==len(CASES)
labels=[]
for row,(claim,expected) in zip(r,CASES):
 status=row['verdict']['status'];assert status==expected,(row,expected)
 assert evaluate('contains',output=json.dumps({'status':status}),keyword=json.dumps({'status':expected})).passed
 labels.append({'claim':claim,'expected':expected,'actual':status})
assert pcount['demo-package']==1 and gcount[repo_url('demo/source')]==1
report={'cases':len(r),'correct':len(r),'false_acceptances':sum(x['actual']=='VERIFIED' and x['expected']!='VERIFIED' for x in labels),'pypi_calls':dict(pcount),'github_calls':dict(gcount),'labels':labels,'scope':'Synthetic labelled package/repository checks; metadata relationship not ownership proof.'}
Path('package_evaluation.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k not in ('labels','pypi_calls','github_calls')},indent=2))

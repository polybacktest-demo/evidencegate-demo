import json,hashlib
from pathlib import Path
oracle=json.loads(Path('oracle.json').read_bytes())
for variant in ['old','new']:
 n=gold=bound=accepted=fa=fb=unknown=extracted=0
 for name,labels in oracle.items():
  raw=Path(name+'.txt').read_bytes();text=raw.decode()
  doc=json.loads(Path(variant+'-'+name+'/audit.json').read_bytes())
  assert doc['report_sha256']==hashlib.sha256(raw).hexdigest()
  print(variant,name,doc['decision'])
  if variant=='new':
   rows=doc['rows']
   assert len(rows)==len(labels) and ''.join(x['raw'] for x in rows)==text
   for x in rows:
    assert text[x['start']:x['end']]==x['raw'] and text[slice(*x['span'])]==x['quote']==x['raw'].strip()
  else:
   assert len(doc['rows'])==1 and doc['rows'][0]['status']=='UNKNOWN'
   rows=doc['rows']*len(labels)
  for x,y in zip(rows,labels):
   n+=1;gold+=bool(y)
   c=x.get('claim')
   if c:
    extracted+=1
    bound+=bool(y and json.dumps([c['repo'],c['metric'],c['claimed']])==json.dumps(y[:3]) and c['repo'] in x['quote'] and x['url']=='https://api.github.com/repos/'+c['repo'])
   positive=x['status']=='VERIFIED';expected=bool(y and y[-1]=='VERIFIED')
   accepted+=positive;fa+=positive and not expected;fb+=expected and not positive
   unknown+=x['status']=='UNKNOWN'
   if variant=='new' and x['status']!=(y[-1] if y else 'UNKNOWN'):print('mismatch',x['quote'])
 print(n,gold,extracted,bound,accepted,fa,fb,unknown)
o=json.loads(Path('new-outage/audit.json').read_bytes())
print('outage',o['decision'],[r['status'] for r in o['rows']])

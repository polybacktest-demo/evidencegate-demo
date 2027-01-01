import os,subprocess as sp,json,time,hashlib,sys,concurrent.futures as cf
from pathlib import Path
base=Path(sys.argv[1]);base.mkdir()
src=base/'source.json'
claims=Path('frozen.json')
(base/'get.json').write_text(json.dumps(json.loads(claims.read_text())[:3]))
sp.run(['python3','-IB','verify.py','capture',base/'get.json',src],check=True)
print('source',hashlib.sha256(src.read_bytes()).hexdigest())
def invoke(job,mode='start',kill=None):
 d=base/job
 p=sp.Popen(['node','gate.mjs',mode,d,claims,src],stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
 calls=[];flags=[];lines=[]
 for line in p.stdout:
  if line.startswith('{'):
   x=json.loads(line)
   if 'call' in x:
    calls.append(x['call'])
    if kill==x['call']:
     p.kill()
     break
   if 'receipt' in x:flags=[s['replayed'] for s in x['receipt']['steps']]
  if not line.startswith('['):lines.append(line)
 rc=p.wait()
 print(job,mode,p.pid,rc,calls,flags,'' if rc==0 or rc==-9 else str(lines[-2:])[:155])
 if kill!=None:
  assert rc==-9 and calls==list(range(kill+1))
  rows=[json.loads(r) for r in (d/'journal.json').read_text().splitlines()]
  assert sum(r['status']=='succeeded' for r in rows)==kill
  print(job,'committed',kill,rows[-1]['status'])
 elif mode=='reject':raise AssertionError
 elif mode=='recover' and rc:
  assert not calls and not (d/'result.json').exists()
  return False
 else:
  assert rc==0
  n=int(job) if mode=='recover' else 0
  assert calls==list(range(n,5)) and flags==[True]*n+[False]*(5-n)
  data=(d/'result.json').read_bytes()
  print(job,hashlib.sha256(data).hexdigest(),[x['status'] for x in json.loads(data)])
  assert data==(base/'full/result.json').read_bytes()
 return True
with cf.ThreadPoolExecutor(3) as pool:
 tasks=[pool.submit(invoke,name,'start',k) for name,k in [('full',None),('2',2),('1',1)]]
 for t in tasks:t.result()
 assert not invoke('2','recover')
 last=max((base/x/'boundary').stat().st_mtime for x in ('1','2'))
 time.sleep(max(0,last+32.3-time.time()))
 assert all(list(pool.map(lambda x:invoke(x,'recover'),['2','1'])))

from pathlib import Path
import subprocess as sp,sys,signal,os,json
root=Path(sys.argv[1]);root.mkdir()
d=root/'test'
src=root/'expired.json'
src.write_bytes(Path('run1/source.json').read_bytes())
cmd=['node','gate.mjs','start',d,'frozen.json',src]
p=sp.Popen(cmd,stdout=sp.PIPE,text=True)
def reject(label):
 r=sp.run(cmd[:2]+['recover']+cmd[3:],text=True,capture_output=True)
 assert r.returncode==1 and '"call":' not in r.stdout and 'NO RESULT' in r.stderr and not (d/'result.json').exists()
 print(label,r.stderr.splitlines()[0][:115])
try:
 for line in p.stdout:
  if '"call":1,' in line:
   p.send_signal(signal.SIGSTOP)
   reject('overlap')
   break
finally:
 p.kill()
 assert p.wait()==-9
reject('early')
for name in ['identity','journal.json','runs.json','boundary','result-0']:
 f=d/name; original=f.read_bytes();f.unlink()
 reject('missing '+name)
 f.write_bytes(original.replace(b'UNKNOWN',b'VERIFIED').replace(b'VERIFIED',b'REJECTED') if name=='journal.json' else b'broken')
 if name=='journal.json' and f.read_bytes()==original:f.write_bytes(original.replace(b'click',b'clack'))
 reject('tampered '+name)
 f.write_bytes(original)
for f in [src,root/'other.json']:
 original=Path('frozen.json').read_bytes() if f!=src else src.read_bytes()
 f.write_bytes(original+b' ')
 if f!=src:cmd[4]=f
 reject('input '+str(f))
 f.write_bytes(original)

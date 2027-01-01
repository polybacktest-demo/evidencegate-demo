import subprocess as sp
from pathlib import Path
d=Path('pausechecks')
cmd=['node','gate.mjs','start',str(d),'frozen.json','run1/source.json']
sp.run(cmd+['2'],check=True,stdout=sp.DEVNULL)
cmd[2]='resume'
for f in ['seal','journal.json','runs.json']:
 p=d/f
 original=p.read_bytes()
 for corrupt in [False,True]:
  p.unlink()
  if corrupt:p.write_bytes(b'broken')
  r=sp.run(cmd,capture_output=True,text=True)
  assert r.returncode==1 and '"call":' not in r.stdout
  print(f,corrupt,r.stderr.splitlines()[0][:80])
  p.write_bytes(original)

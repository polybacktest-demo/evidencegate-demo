#!/bin/bash
set -euo pipefail
mkdir "$1"
d=$1
s=$d/source.json
python3 -IB verify.py capture claims.json "$s" > "$d/get.log"
node gate.mjs start "$d/full" claims.json "$s" > "$d/full.log"
node gate.mjs start "$d/split" claims.json "$s" 2 > "$d/start.log"
cp -r "$d/split" "$d/paused"
node gate.mjs resume "$d/split" claims.json "$s" > "$d/resume.log"
cmp "$d/full/result.json" "$d/split/result.json"
for kind in missing corrupt missingStore corruptStore missingSeal; do
  b=$(mktemp -d)
  cp "$d/paused/"* "$b/"
  case $kind in
    missing) mv "$b/journal.json" "$b/absent";;
    corrupt) echo broken > "$b/journal.json";;
    missingStore) mv "$b/runs.json" "$b/absent";;
    corruptStore) echo broken > "$b/runs.json";;
    missingSeal) mv "$b/seal" "$b/absent";;
  esac
  if node gate.mjs resume "$b" claims.json "$s" > "$d/$kind.log" 2>&1; then exit 1; fi
  grep -q 'NO RESULT' "$d/$kind.log"
  ! grep -q '"call":' "$d/$kind.log" || exit 1
  test ! -e "$b/result.json"
done
python3 - "$d" <<'PY'
import json,sys,pathlib,hashlib
d=pathlib.Path(sys.argv[1])
def log(n):return [json.loads(x) for x in (d/(n+'.log')).read_text().splitlines() if x.startswith('{')]
f,a,b=map(log,['full','start','resume'])
assert a[-1]['status']=='paused' and a[0]['pid']!=b[0]['pid']
assert f[-1]['status']==b[-1]['status']=='succeeded'
for l,c in [(f,[0,1,2,3]),(a,[0,1]),(b,[2,3])]:
    assert [x['call'] for x in l if 'call' in x]==c
for l,r in [(f,[False]*4),(b,[True,True,False,False])]:
    assert [x['replayed'] for x in l[-2]['receipt']['steps']]==r
raw=(d/'split/result.json').read_bytes()
print(hashlib.sha256(raw).hexdigest(),[x['status'] for x in json.loads(raw)])
PY

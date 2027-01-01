#!/usr/bin/env python3
"""Judge helper: validate arbitrary public-repo claims; run an Omega proof from a fresh job.
No credentials, LLM, orders or external write. Uses exact read-only core unchanged."""
import argparse, json, subprocess, sys, pathlib, hashlib, re, shutil, datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'bound_judge'))
from evidence_policy import valid_repo, valid_git_ref
METRICS={'stars':int,'forks':int,'open issues (includes pull requests)':int,'archived':bool,'license':str,'default branch':str}
def valid_claims(raw):
    xs=json.loads(raw)
    if not isinstance(xs,list) or not 2<=len(xs)<=12: raise ValueError('Provide 2–12 claim objects.')
    for i,x in enumerate(xs):
        if not isinstance(x,dict) or set(x)!={'repo','metric','claimed'}:raise ValueError(f'Claim {i+1}: expected repo, metric, claimed only.')
        if not valid_repo(x['repo']): raise ValueError(f'Claim {i+1}: expected a public GitHub owner/repo identity.')
        m=x['metric'];v=x['claimed']
        if not isinstance(m,str) or m not in METRICS or type(v) is not METRICS[m]:raise ValueError(f'Claim {i+1}: incorrect metric/value type.')
        if isinstance(v,str) and (not 1<=len(v)<=200 or (m=='default branch' and not valid_git_ref(v)) or (m=='license' and not re.fullmatch(r'[A-Za-z0-9.+-]{1,100}',v))):raise ValueError(f'Claim {i+1}: incorrect claimed value.')
        if type(v) is int and (v<0 or v>10**12):raise ValueError(f'Claim {i+1}: integer outside supported range.')
    return xs
def logrun(args,log):
    with log.open('x',encoding='utf-8') as f:
        subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=180)
def events(log):
    return [json.loads(s) for s in log.read_text().splitlines() if s.startswith('{')]
def calls(ev):return [x['call'] for x in ev if 'call' in x]
def receipt(ev):return next(x['receipt'] for x in reversed(ev) if 'receipt' in x)
def status(ev):return next(x['status'] for x in reversed(ev) if 'status' in x)
def sha(data):return hashlib.sha256(data).hexdigest()
def compare(claims_file,dirname):
    raw=claims_file.read_bytes()
    xs=valid_claims(raw)
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',dirname):raise ValueError('Use a new job name with letters, digits, _ or - only.')
    n=len(xs);half=n//2
    base=ROOT/'judge_runs'
    base.mkdir(exist_ok=True)
    if base.is_symlink() or not base.is_dir():raise ValueError('Invalid local job storage.')
    job=base/dirname;job.mkdir(mode=0o700)
    cp=job/'claims.json'; cp.write_bytes(raw)
    source=job/'source.json'
    logrun(['python3','-IB','verify.py','capture',str(cp),str(source)],job/'capture.log')
    for name,mode,stop in [('full','start','0'),('split','start',str(half)),('resume','resume','0')]:
        target=job/('full' if name=='full' else 'split')
        logrun(['node','gate.mjs',mode,str(target),str(cp),str(source),stop],job/(name+'.log'))
    full=(job/'full'/'result.json').read_bytes()
    split=(job/'split'/'result.json').read_bytes()
    assert full==split,'Uninterrupted and resumed outputs differ.'
    a,b,c=(events(job/(k+'.log')) for k in ['full','split','resume'])
    assert (status(a),status(b),status(c))==('succeeded','paused','succeeded')
    assert calls(a)==list(range(n)) and calls(b)==list(range(half)) and calls(c)==list(range(half,n))
    assert b[0]['pid']!=c[0]['pid']
    assert [x['replayed'] for x in receipt(c)['steps']]==[True]*half+[False]*(n-half)
    rows=json.loads(split); assert len(rows)==n
    data={'kind':'scheduled_pause_same_source_replay','source':'fresh public GitHub responses captured once; not live during replay','claim_count':n,'pause_after':half,'initial_pid':b[0]['pid'],'resume_pid':c[0]['pid'],'full_calls':calls(a),'before_pause_calls':calls(b),'after_resume_calls':calls(c),'replay_flags':[x['replayed'] for x in receipt(c)['steps']],'exact_full_split':True,'claims_sha256':sha(raw),'source_sha256':sha(source.read_bytes()),'result_sha256':sha(split),'verdicts':[r['status'] for r in rows],'results':rows}
    (job/'JUDGE_RECEIPT.json').write_text(json.dumps(data,indent=2)+'\n')
    (job/'RESULTS.md').write_text('# EvidenceGate: judge replay\n\n'+
        'Fresh public-source capture, same-source replay. Scheduled orderly pause; no live action.\n\n'+
        f'**{n} claims; {half} retained, {n-half} executed on resume. Exact results match.**\n\n'+
        '| Claim | Verdict | Actual requested field | Evidence |\n|---|---|---|---|\n'+
        '\n'.join('| '+str(r['repo']).replace('|','\\|')+' / '+str(r['metric']).replace('|','\\|')+' = '+str(r['claimed']).replace('|','\\|')+' | '+r['status']+' | '+str(r.get('actual','Not established')).replace('|','\\|')+' | '+r.get('evidence_url',r.get('reason','Not established'))+' |' for r in rows)+'\n\nNo general accuracy claim. Evidence only as of captured receipts.\n')
    print(json.dumps({'job':str(job.relative_to(ROOT)),'claims':n,'retained':half,'fresh_on_resume':n-half,'same_result':True,'verdicts':data['verdicts'],'receipt':'JUDGE_RECEIPT.json'},indent=2))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('claims',type=Path,help='a new JSON array (2–12 public GitHub claims)')
    p.add_argument('job',help='fresh local job identifier')
    a=p.parse_args()
    try:compare(a.claims.resolve(),a.job)
    except Exception as e:print('NO RESULT:',str(e),file=sys.stderr);raise SystemExit(1)
if __name__=='__main__':main()

"""One self-contained, dated, source-identified assertion per line. No actions."""
import argparse,datetime as dt,hashlib,json,re,subprocess,sys,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT),str(ROOT.parent/'bound_judge'),str(ROOT.parent.parent)]
import offline_sdk
from judge_task import valid_claims
from text_agent import parse_clause
from evidence_policy import repo_url

def sha(b):return hashlib.sha256(b).hexdigest()
def extract(raw,today):
    if not 1<=len(raw)<=24000:raise ValueError('report size')
    text=raw.decode('utf-8')
    rows=[];offset=0
    for n,line in enumerate(text.split('\n'),1):
        start=offset;offset+=len(line)+1
        if start==len(text):break
        row=dict(line=n,start=start,end=start+len(line),quote=line,status='UNKNOWN')
        rows.append(row)
        m=re.fullmatch(r'(\d{4}-\d\d-\d\d) (https://api\.github\.com/repos/[^ ]+) [|] (.+)\.',line)
        if not (m and line.isascii() and line.isprintable() and len(line)<=500):
            row['reason']='expected dated source and one complete ASCII assertion';continue
        date,url,body=m.groups()
        if date!=today:row['reason']='not current UTC date';continue
        if not re.match(r'[a-zA-Z0-9]',body) or body.endswith('.'):
            row['reason']='unsupported context';continue
        try:
            c=parse_clause(body)
            if not c or 'repo' not in c:raise ValueError()
            if c['metric']=='license' and c['claimed'].upper() in ('NONE','NOASSERTION','UNKNOWN'):raise ValueError()
            if url!=repo_url(c['repo']):row['reason']='source/subject mismatch';continue
        except (ValueError,TypeError):
            row['reason']='unsupported assertion or value';continue
        row.update(claim=c,url=url,date=date,span=[start+m.start(3),start+m.end(3)])
    if not 1<=len(rows)<=50:raise ValueError('line count')
    return rows

def verify(items,job,mode):
    payload=json.dumps([x['claim'] for x in items])
    valid_claims(payload)
    cp=job/'claims.json';cp.write_text(payload)
    src=job/'source.json'
    def run(args,log):
        with (job/log).open('x') as f:
            subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,cwd=ROOT,check=True,timeout=120)
    if mode=='outage':src.write_text('{}')
    else:run(['python3','-IB','verify.py','capture',cp,src],'capture.log')
    run(['node','gate.mjs','start',job/'run',cp,src],'omega.log')
    result=json.loads((job/'run/result.json').read_bytes())
    if len(result)!=len(items):raise ValueError('missing verdicts')
    for i,(r,x) in enumerate(zip(result,items)):
        if r['id']!=i or any(type(r[k])!=type(v) or r[k]!=v for k,v in x['claim'].items()):raise ValueError('changed binding')
        if r['status'] not in ('VERIFIED','CONTRADICTED','UNKNOWN'):raise ValueError('invalid status')
        if r['status']=='UNKNOWN':continue
        if r['evidence_url']!=x['url'] or not r['retrieved_at'].startswith(x['date']+'T') or not r['evidence_sha256']:raise ValueError('missing source')
        if r['status']=='VERIFIED' and r.get('future_agi_evidence_check') is not True:raise ValueError('citation gate')
        if r['metric'] in ('license','default branch') and not r.get('corroboration'):raise ValueError('missing second endpoint')
    for x,r in zip(items,result):
        x.update(status=r['status'],proof=r)
    return sha(src.read_bytes())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path);p.add_argument('job',type=Path)
    p.add_argument('--mode',choices=['extract','public','outage'],default='extract')
    a=p.parse_args();os.umask(0o077);job=a.job.resolve();job.mkdir()
    raw=a.report.read_bytes();(job/'original.txt').write_bytes(raw)
    rows=extract(raw,dt.datetime.now(dt.timezone.utc).date().isoformat())
    items=[x for x in rows if 'claim' in x]
    out=dict(report_sha256=sha(raw),mode=a.mode,rows=rows)
    if a.mode!='extract':
        try:out['source_sha256']=verify(items,job,a.mode)
        except Exception as ex:
            out['error']=type(ex).__name__
            for x in items:x.update(status='UNKNOWN',reason='job or evidence unavailable')
    out['decision']='REVIEW_READY' if rows and all(x['status']=='VERIFIED' for x in rows) else 'HOLD'
    (job/'audit.json').write_text(json.dumps(out,indent=2))
    for x in rows:print(x['line'],x['status'],x['quote'],x.get('proof',{}).get('actual',x.get('reason','')))
    print(out['decision'])
    return 0 if out['decision']=='REVIEW_READY' else 2
if __name__=='__main__':sys.exit(main())

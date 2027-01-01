"""Standalone current GitHub sentences. Extract offline unless --mode public is explicit."""
import argparse,datetime as dt,json,os,re,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from report_input import ROOT,parse_clause,valid_claims,repo_url,sha

def segments(text):
    # Consume every character, including trailing whitespace. Quotation contents
    # are never independently trusted after a failed context check.
    start=0
    for m in re.finditer(r'[.!?]["”’]?\s+|\Z',text):
        end=m.end()
        if end>start:yield start,end,text[start:end]
        start=end

def extract(text):
    rows=[];uncertain=False
    for start,end,chunk in segments(text):
        s=chunk.strip();a=start+len(chunk)-len(chunk.lstrip())
        r=dict(start=start,end=end,raw=chunk,span=[a,a+len(s)],quote=s,status='UNKNOWN')
        rows.append(r)
        if uncertain:
            r['reason']='preceding unscoped context requires human review';continue
        uncertain=True
        if not (s.endswith('.') and s.isascii() and s.isprintable() and len(s)<=400 and re.match('[A-Za-z0-9]',s)):
            r['reason']='expected an independent English statement';continue
        body=s[:-1]
        if re.search(r"\b(?:not|never|neither|formerly|previously|yesterday|historically)\b|://",body,re.I) or body.endswith('.'):
            r['reason']='negation, time or link outside supported grammar';continue
        m=re.fullmatch(r"The default branch of ([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+) is ([A-Za-z0-9][A-Za-z0-9_.+/-]{0,59})",body,re.I)
        c=parse_clause(m[1]+' has default branch '+m[2] if m else body)
        if not c or 'repo' not in c or str(c['claimed']).upper() in ('UNKNOWN','NOASSERTION','NONE'):
            r['reason']='unsupported or ambiguous assertion';continue
        try:
            valid_claims(json.dumps([c,c])) # type check only; never duplicate a job item
            url=repo_url(c['repo'])
        except ValueError:
            r['reason']='invalid subject or typed value';continue
        uncertain=False
        r.update(claim=c,url=url,reason='not checked')
    assert ''.join(r['raw'] for r in rows)==text
    return rows

def check(rows,job,mode):
    items=[r for r in rows if 'claim' in r]
    if not 2<=len(items)<=12:
        for r in items:r['reason']='runner requires 2 to 12 typed claims'
        return
    cp=job/'claims.json'
    source='live'
    if mode=='outage':
        source=job/'empty.json';source.write_text('{}')
    with (job/'runner.log').open('x') as log:
        subprocess.run(['node','gate.mjs','start',job/'run',cp,source],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=160,check=True)
    results=json.loads((job/'run/result.json').read_bytes())
    if len(results)!=len(items):raise ValueError('length')
    for i,(r,v) in enumerate(zip(items,results)):
        if v['id']!=i or any(type(v[k])!=type(x) or v[k]!=x for k,x in r['claim'].items()):raise ValueError('binding')
        if v['status']=='UNKNOWN':continue
        if v['status'] not in ('VERIFIED','CONTRADICTED') or v['evidence_url']!=r['url'] or not re.fullmatch('[0-9a-f]{64}',v['evidence_sha256']):raise ValueError('source')
        if not dt.datetime.fromisoformat(v['retrieved_at']).tzinfo:raise ValueError('clock')
        if v['metric'] in ('license','default branch') and not v.get('corroboration'):raise ValueError('second endpoint')
        if v['status']=='VERIFIED' and v.get('future_agi_evidence_check') is not True:raise ValueError('citation')
    for r,v in zip(items,results):
        r.update(status=v['status'],proof=v,reason=v.get('reason','observed '+str(v.get('actual'))))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path);p.add_argument('job',type=Path)
    p.add_argument('--mode',choices=['extract','public','outage'],default='extract')
    a=p.parse_args();os.umask(0o077)
    raw=a.report.read_bytes()
    if len(raw)>24000:raise ValueError('report exceeds 24 KB')
    job=a.job.resolve();job.mkdir()
    rows=extract(raw.decode('utf8'))
    (job/'claims.json').write_text(json.dumps([r['claim'] for r in rows if 'claim' in r]))
    if a.mode!='extract':
        try:check(rows,job,a.mode)
        except Exception as e:
            for r in rows:
                if 'claim' in r:r.update(status='UNKNOWN',reason='runner unavailable: '+type(e).__name__)
    decision='REVIEW_READY' if rows and all(x['status']=='VERIFIED' for x in rows) else 'HOLD'
    audit=dict(mode=a.mode,report_sha256=sha(raw),rows=rows,decision=decision)
    (job/'audit.json').write_text(json.dumps(audit,indent=2))
    for r in rows:
        print(r['status'],json.dumps(r['quote']),'-',r['reason'])
        if 'url' in r:print(' ',r['url'],r.get('proof',{}).get('retrieved_at','no receipt'))
    print(decision)
    return 0 if decision=='REVIEW_READY' else 2
if __name__=='__main__':sys.exit(main())

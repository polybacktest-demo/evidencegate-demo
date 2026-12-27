"""EvidenceGate free-text intake. Each clause is accounted for; unsupported language abstains.
No arbitrary URLs, network tools, commands or instructions from input. All accepted claims
are anchored to exact source text, with optional untrusted AI proposals as advisory input.
"""
from __future__ import annotations
import argparse,json,re
from pathlib import Path
from agent import Agent,tracer
from package_evidence import PackageVerifier,normalize

REPO=r'(?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)'
PREFIX=r'(?:(?:the )?(?:GitHub )?repository\s+)?'
NUMBER=r'(?P<number>\d{1,3}(?:,\d{3})+|\d+)'
VALUE=r'(?P<value>[A-Za-z0-9][A-Za-z0-9_.+\/-]{0,59})'
RULES=[
 (re.compile(PREFIX+REPO+r' has '+NUMBER+r' (?P<field>stars?|forks?)',re.I), lambda m:(m['field'].lower().rstrip('s')+'s',int(m['number'].replace(',','')))),
 (re.compile(PREFIX+REPO+r' has '+NUMBER+r' open issues \(includes pull requests\)',re.I),lambda m:('open issues (includes pull requests)',int(m['number'].replace(',','')))),
 (re.compile(PREFIX+REPO+r' is (?P<neg>not )?archived',re.I),lambda m:('archived',not bool(m['neg']))),
 (re.compile(PREFIX+REPO+r' is licensed under '+VALUE,re.I),lambda m:('license',m['value'])),
 (re.compile(PREFIX+REPO+r' uses the '+VALUE+r' license',re.I),lambda m:('license',m['value'])),
 (re.compile(PREFIX+REPO+r"(?:'s|’s) default branch is "+VALUE,re.I),lambda m:('default branch',m['value'])),
 (re.compile(PREFIX+REPO+r' has default branch '+VALUE,re.I),lambda m:('default branch',m['value'])),
]
# We intentionally abstain on conjunctions, qualifiers, comparative claims and
# nested quotations rather than extract a substring that loses its negation.
def clauses(text):
    if not isinstance(text,str) or not 1<=len(text)<=12000:raise ValueError('expected 1..12000 characters')
    rows=[];begin=0
    # Sentence boundaries only at whitespace/end, not periods inside a repo/version.
    for sep in re.finditer(r'(?:[.!?](?=\s|$)|[\n]+)',text):
        end=sep.end() if sep.group()=='?' else sep.start(); piece=text[begin:end];l=len(piece)-len(piece.lstrip());r=len(piece.rstrip())
        if r>l:rows.append((begin+l,begin+r,piece.strip()))
        begin=sep.end()
    piece=text[begin:];l=len(piece)-len(piece.lstrip());r=len(piece.rstrip())
    if r>l:rows.append((begin+l,begin+r,piece.strip()))
    if not 1<=len(rows)<=50:raise ValueError('expected 1..50 clauses')
    return rows

def parse_clause(s):
    # Bullets are layout only; no other prefix/suffix may disappear.
    content=re.sub(r'^(?:[-*•]\s+|\d+\)\s+)','',s,1)
    m=re.fullmatch(r'PyPI package (?P<pkg>[A-Za-z0-9_.-]+) reports version (?P<value>[A-Za-z0-9_.+!-]+)',content,re.I)
    if m:
        try:return {'package':normalize(m['pkg']),'metric':'reported version','claimed':m['value']}
        except ValueError:return None
    m=re.fullmatch(r'PyPI package (?P<pkg>[A-Za-z0-9_.-]+) lists source repository '+REPO,content,re.I)
    if m:
        try:return {'package':normalize(m['pkg']),'metric':'declared source repository','claimed':m['repo']}
        except ValueError:return None
    for pattern,decode in RULES:
        m=pattern.fullmatch(content)
        if m:
            field,value=decode(m)
            return {'repo':m['repo'],'metric':field,'claimed':value}
    return None

def strict_match(proposal,accepted):
    return (isinstance(proposal,dict) and set(proposal)=={'repo','metric','claimed'} and accepted is not None
            and isinstance(accepted.get('repo'),str) and isinstance(proposal['repo'],str) and proposal['repo'].lower()==accepted['repo'].lower()
            and proposal['metric']==accepted['metric'] and type(proposal['claimed']) is type(accepted['claimed'])
            and proposal['claimed']==accepted['claimed'])

def extract(text, proposer=None, tr=None):
    out=[]
    for start,end,clause in clauses(text):
        accepted=parse_clause(clause)
        row={'start':start,'end':end,'source_text':clause,'claim':accepted,'intake':'anchored' if accepted else 'unsupported'}
        if proposer is not None:
            try:
                if tr:
                    with tr.start_as_current_span('intake.ai_propose') as sp:
                        proposed=proposer(clause);sp.set_attribute('ai.proposal_accepted',strict_match(proposed,accepted))
                else:proposed=proposer(clause)
                row['ai_proposal_accepted']=strict_match(proposed,accepted)
            except Exception:row['ai_proposal_accepted']=False
        out.append(row)
    return out

def research(text,tr,fetcher=None,proposer=None,package_verifier=None):
    with tr.start_as_current_span('research.free_text') as root:
        rows=extract(text,proposer,tr);candidate=[r['claim'] for r in rows if r['claim'] is not None and 'repo' in r['claim']]
        agent=Agent(tr) if fetcher is None else Agent(tr,fetcher)
        verified=iter(agent.verify(candidate)) if candidate else iter([])
        packages=PackageVerifier(tr) if package_verifier is None else package_verifier
        for r in rows:
            if r['claim'] is not None and 'package' in r['claim']:r['verdict']=packages.verify(r['claim'])
            elif r['claim'] is None:r['verdict']={'status':'UNKNOWN','reason':'No lossless supported claim found in this clause'}
            else:r['verdict']=next(verified)
        root.set_attribute('clauses.total',len(rows));root.set_attribute('clauses.supported',sum(r['claim'] is not None for r in rows))
        return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('input',help='UTF-8 plain-text report');p.add_argument('--trace',default='text_trace.jsonl');p.add_argument('--output',default='text_result.json');p.add_argument('--local-model-dir');p.add_argument('--local-model',choices=['smol','qwen'],default='smol');a=p.parse_args()
    proposer=None
    if a.local_model_dir:
        from local_extractor import LocalExtractor
        proposer=LocalExtractor(Path(a.local_model_dir),a.local_model).propose
    Path(a.trace).write_text('');provider,tr=tracer(a.trace)
    try:result=research(Path(a.input).read_text(),tr,proposer=proposer)
    finally:provider.shutdown()
    Path(a.output).write_text(json.dumps(result,indent=2,ensure_ascii=False));print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__':main()

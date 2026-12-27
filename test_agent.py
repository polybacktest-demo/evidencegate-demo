from datetime import timedelta
import json,tempfile
from pathlib import Path
from fi.alk.evals import evaluate
from agent import Agent,tracer,now,fetch
from collections import Counter

def evidence(repo):
    return {"url":"https://api.github.com/repos/"+repo,"retrieved_at":now().isoformat(),"sha256":"a"*64,
            "payload":{"full_name":repo,"private":False,"stargazers_count":45,"forks_count":7,"archived":False,"default_branch":"main","license":{"spdx_id":"Apache-2.0"}}}
calls=Counter()
def fake(repo):
    calls[repo]+=1
    if repo=="demo/unavailable":raise OSError("network failure")
    e=evidence(repo)
    if repo=="demo/old":e["retrieved_at"]=(now()-timedelta(seconds=90)).isoformat()
    if repo=="demo/missing":del e["payload"]["license"]
    return e
rows=[
("demo/repo","stars",45,"VERIFIED"),
("demo/repo","stars",450,"CONTRADICTED"),
("demo/repo","archived",False,"VERIFIED"),
("demo/repo","archived",0,"CONTRADICTED"),
("demo/repo","license","Apache-2.0","VERIFIED"),
("demo/repo","license","MIT","CONTRADICTED"),
("demo/repo","revenue",1000000,"UNKNOWN"),
("demo/unavailable","stars",45,"UNKNOWN"),
("demo/old","stars",45,"UNKNOWN"),
("demo/missing","license","Apache-2.0","UNKNOWN"),
("https://not-a-repo/","stars",45,"UNKNOWN"),
("demo/repo","forks",7,"VERIFIED"),
("demo/repo","default branch","main","VERIFIED")]
claims=[dict(repo=r,metric=m,claimed=c) for r,m,c,_ in rows]
with tempfile.TemporaryDirectory() as d:
    provider,tr=tracer(Path(d)/"trace.jsonl"); outputs=Agent(tr,fake).verify(claims);provider.shutdown()
    expected=[r[-1] for r in rows]
    got=[o["status"] for o in outputs]
    assert got==expected,(got,expected)
    assert calls["demo/repo"]==1
    assert all("evidence_url" in o and o.get("future_agi_evidence_check") for o in outputs if o["status"]=="VERIFIED")
    assert sum(x=="VERIFIED" for x in got)==5
    # Evaluation against independently specified expected decisions, not the runtime gate alone.
    baseline=["VERIFIED"]*len(rows)
    def score(values):
        results=[evaluate("contains",output=json.dumps({"status":g}),keyword=json.dumps({"status":e})) for g,e in zip(values,expected)]
        return sum(bool(r.passed) for r in results)
    report={"cases":len(rows),"naive_trust_score":score(baseline),"verified_agent_score":score(got),
            "agent_false_accepts":sum(g=="VERIFIED" and e!="VERIFIED" for g,e in zip(got,expected)),
            "naive_false_accepts":sum(e!="VERIFIED" for e in expected),"fetch_calls":dict(calls),
            "cases_detail":[{"input":c,"expected":e,"actual":g} for c,e,g in zip(claims,expected,got)],
            "note":"Synthetic deterministic regression cases with prewritten expectations; not a generalized LLM hallucination benchmark."}
    print(json.dumps(report,indent=2));Path("evaluation.json").write_text(json.dumps(report,indent=2)+"\n")

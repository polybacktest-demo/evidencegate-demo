"""EvidenceGate (private prototype): source-verifiable research of public repository facts.
No private code, tokens, user data, actions or publishing. Read-only fixed GitHub API.
"""
from __future__ import annotations
from receipt_binding import bind
import argparse, datetime as dt, hashlib, json, re, time, urllib.request, urllib.error
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from evidence_policy import valid_repo,valid_git_ref,repo_url,fetch_json,validate_metadata,corroboration_url,corroborate
from fi.alk.evals import evaluate
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

FIELDS = {"stars":"stargazers_count", "forks":"forks_count", "open issues (includes pull requests)":"open_issues_count","archived":"archived","license":"license.spdx_id","default branch":"default_branch"}
VALID_REPO=re.compile(r"^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$")
class JsonExporter(SpanExporter):
    def __init__(self,path):self.path=Path(path)
    def export(self,spans):
        with self.path.open("a") as f:
            for span in spans:f.write(span.to_json(indent=None)+"\n")
        return SpanExportResult.SUCCESS
    def shutdown(self):pass
def tracer(path):
    p=TracerProvider(sampler=ALWAYS_ON);p.add_span_processor(SimpleSpanProcessor(JsonExporter(path)))
    return p,p.get_tracer("evidencegate")
def now():return dt.datetime.now(dt.timezone.utc)
def fetch(repo):
    evidence=fetch_json(repo_url(repo));validate_metadata(evidence,repo);return evidence
def lookup(obj,field):
    for key in field.split("."):
        if not isinstance(obj,dict) or key not in obj:return None
        obj=obj[key]
    return obj
def same(a,b):
    return type(a)==type(b) and a==b
def valid_actual(field,value):
    if field in ('stars','forks','open issues (includes pull requests)'):return type(value) is int and value>=0
    if field=='archived':return type(value) is bool
    if field=='license':return isinstance(value,str) and value not in ('','NONE','NOASSERTION')
    if field=='default branch':return valid_git_ref(value)
    return False
class Agent:
    def __init__(self,tr,fetcher=fetch,secondary_fetcher=None):
        self.tr=tr;self.fetcher=fetcher;self.cache={};self.secondary_cache={}
        # Production defaults to the second endpoint; frozen injected fixtures use
        # one endpoint unless they explicitly supply a secondary fetcher.
        self.secondary_fetcher=fetch_json if fetcher is fetch and secondary_fetcher is None else secondary_fetcher
    def verify(self,claims):
        """Plan and fetch once per entity, refuse entries lacking exact evidence, then gate release."""
        out=[]
        with self.tr.start_as_current_span("research.verify") as root:
            root.set_attribute("claim.count",len(claims))
            for idx,claim in enumerate(claims):
                with self.tr.start_as_current_span("claim.verify") as span:
                    repo=claim.get("repo");field=claim.get("metric");value=claim.get("claimed")
                    row={"id":idx,"repo":repo,"metric":field,"claimed":value}
                    if not valid_repo(repo) or not isinstance(field,str) or field not in FIELDS:
                        row.update(status="UNKNOWN",reason="unsupported metric or entity")
                    else:
                        try:
                            cached=self.cache.get(repo.lower())
                            if cached and (now()-dt.datetime.fromisoformat(cached["retrieved_at"])).total_seconds()>60:cached=None
                            if cached is None:
                                with self.tr.start_as_current_span("tool.fetch_public_github") as tool:
                                    cached=bind(self.fetcher(repo))
                                    tool.set_attribute("evidence.url",cached["url"]);tool.set_attribute("evidence.sha256",cached["sha256"])
                                self.cache[repo.lower()]=cached
                            else:
                                with self.tr.start_as_current_span("tool.fresh_cache"):pass
                            age=(now()-dt.datetime.fromisoformat(cached["retrieved_at"])).total_seconds()
                            if not 0<=age<=60:raise ValueError("stale evidence")
                            metadata=validate_metadata(cached,repo)
                            actual=lookup(metadata,FIELDS[field])
                            if not valid_actual(field,actual):row.update(status="UNKNOWN",reason="source omitted or malformed value")
                            else:
                                extra={}
                                if field in ("license","default branch") and self.secondary_fetcher is not None:
                                    url=corroboration_url(repo,field,actual)
                                    with self.tr.start_as_current_span("tool.corroborate") as check:
                                        secondary=self.secondary_cache.get(url)
                                        if secondary is None:
                                            secondary=bind(self.secondary_fetcher(url));self.secondary_cache[url]=secondary
                                        extra["corroboration"]=corroborate(secondary,repo,field,actual)
                                        validate_metadata(cached,repo)  # no stale primary after secondary I/O
                                        check.set_attribute("evidence.url",url);check.set_attribute("evidence.sha256",secondary["sha256"])
                                extra["evidence_level"]="same-provider two endpoints" if "corroboration" in extra else "single provider timestamped metadata"
                                row.update(status="VERIFIED" if same(actual,value) else "CONTRADICTED",actual=actual,
                                           evidence_url=cached["url"],evidence_sha256=cached["sha256"],retrieved_at=cached["retrieved_at"],**extra)
                        except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:row.update(status="UNKNOWN",reason=type(e).__name__)
                    # Future AGI's local tool validates the rendered result includes the evidence URL. No cloud.
                    if row["status"]=="VERIFIED":
                        with self.tr.start_as_current_span("gate.future_agi_local"):
                            rendered=json.dumps(row,sort_keys=True)
                            result=evaluate("contains",output=rendered,keyword=row["evidence_url"])
                            row["future_agi_evidence_check"]=bool(result.passed)
                            if not result.passed:row.update(status="UNKNOWN",reason="citation gate failure")
                    span.set_attribute("claim.status",row["status"]); out.append(row)
            root.set_attribute("verified.count",sum(c["status"]=="VERIFIED" for c in out))
        return out

def main():
    p=argparse.ArgumentParser();p.add_argument("claims");p.add_argument("--trace",default="trace.jsonl");p.add_argument("--output",default="result.json");args=p.parse_args()
    claims=json.loads(Path(args.claims).read_text())
    if not isinstance(claims,list) or not 1<=len(claims)<=50 or not all(isinstance(c,dict) and isinstance(c.get("metric"),str) for c in claims):raise SystemExit("expected 1..50 structured claims")
    Path(args.trace).write_text("")
    provider,tr=tracer(args.trace);result=Agent(tr).verify(claims);provider.shutdown()
    Path(args.output).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=="__main__":main()

"""Minimal private OTLP/HTTP bridge for EvidenceGate public/synthetic traces.
Default dry-run; no credentials or network required. For approved cloud test only.
"""
import argparse,datetime as dt,json,os,re,urllib.request,urllib.parse
from pathlib import Path
PROJECT="EvidenceGate-public-test"
ENDPOINT="https://api.futureagi.com/tracer/v1/traces"
ATTRS={"claim.status","evidence.url","evidence.sha256","claim.count","claim.metric","claim.package","claim.repo","clauses.total","clauses.supported"}
NAMES={"agent.verify_report","agent.verify_text","package.verify","tool.pypi_metadata","tool.github_cross_provider","gate.future_agi_local","intake.text","gate.verify","tool.github_metadata","tool.github_corroboration"}
def ids(v,size):
    x=v.removeprefix("0x")
    if len(x)>size or not re.fullmatch("[0-9a-f]+",x) or int(x,16)==0: raise ValueError("Invalid trace/span ID")
    return x.zfill(size)
def nano(v):
    d=dt.datetime.fromisoformat(v.replace("Z","+00:00"))
    e=d-dt.datetime(1970,1,1,tzinfo=dt.timezone.utc)
    return str((e.days*86400+e.seconds)*1_000_000_000+e.microseconds*1000)
def kv(k,v):
    if type(v)==bool: val={"boolValue":v}
    elif type(v)==int:val={"intValue":str(v)}
    elif isinstance(v,str):val={"stringValue":v}
    else:raise ValueError("Unsupported attribute")
    return {"key":k,"value":val}
def clean_attrs(a):
    out=[]
    for k,v in a.items():
        if k not in ATTRS:continue
        if k=="evidence.url":
            u=urllib.parse.urlsplit(v)
            if u.scheme!="https" or u.hostname not in {"pypi.org","api.github.com"} or u.query or u.fragment or u.username:raise ValueError("Not an approved public source")
            if u.hostname=="api.github.com" and not u.path.startswith("/repos/"):raise ValueError("Unexpected source path")
            if u.hostname=="pypi.org" and not u.path.startswith("/pypi/"):raise ValueError("Unexpected source path")
        if k=="evidence.sha256" and not re.fullmatch("[0-9a-f]{64}",v):raise ValueError("Malformed source hash")
        if k=="claim.status" and v not in {"VERIFIED","CONTRADICTED","UNKNOWN"}:raise ValueError("Unexpected status")
        if isinstance(v,str) and len(v)>300:raise ValueError("Oversize attribute")
        out.append(kv(k,v))
    return out
def build(rows,archived=True):
    if not 1<=len(rows)<=100:raise ValueError("1-100 spans only")
    spans=[];pairs=set();refs=[]
    for s in rows:
        if s["kind"]!="SpanKind.INTERNAL": raise ValueError("Unsupported span kind")
        name=s["name"]
        if not re.fullmatch("(agent|tool|gate|package|intake|claim|text|cache|research)\\.[a-z0-9_]+",name):raise ValueError("Unexpected span name")
        ti=ids(s["context"]["trace_id"],32);si=ids(s["context"]["span_id"],16)
        if (ti,si) in pairs:raise ValueError("Duplicate span")
        pairs.add((ti,si))
        start,end=nano(s["start_time"]),nano(s["end_time"])
        if int(end)<int(start):raise ValueError("Negative span duration")
        kind="agent" if name.startswith(("agent","research")) else "tool" if name.startswith("tool") else "guardrail" if name.startswith("gate") else "chain"
        span={"traceId":ti,"spanId":si,"name":name,"kind":1,"startTimeUnixNano":start,"endTimeUnixNano":end,
              "attributes":clean_attrs(s.get("attributes",{}))+[kv("span.kind",kind),kv("evidencegate.archived_trace",archived)],
              "status":{"code":{"UNSET":0,"OK":1,"ERROR":2}[s["status"]["status_code"]]}}
        if s.get("parent_id"):
            parent=ids(s["parent_id"],16);span["parentSpanId"]=parent;refs.append((ti,parent))
        spans.append(span)
    if any(r not in pairs for r in refs):raise ValueError("Missing parent")
    roots={x["traceId"] for x in spans if "parentSpanId" not in x}
    if roots!={x["traceId"] for x in spans}:raise ValueError("Missing root")
    return {"resourceSpans":[{"resource":{"attributes":[kv("project_name",PROJECT),kv("project_type","observe"),kv("service.name","EvidenceGate"),kv("evidencegate.scope","public/synthetic only")]},"scopeSpans":[{"scope":{"name":"evidencegate.otlp-bridge","version":"0.1"},"spans":spans}]}]}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("Redirect refused")
def main():
    p=argparse.ArgumentParser();p.add_argument("trace");p.add_argument("--out",default="otlp-preview.json");p.add_argument("--send",action="store_true");p.add_argument("--fresh",action="store_true",help="Only for actual fresh public-only captures; defaults to archived trace")
    a=p.parse_args();rows=[json.loads(x) for x in Path(a.trace).read_text().splitlines() if x.strip()]
    payload=build(rows,not a.fresh);raw=json.dumps(payload).encode();Path(a.out).write_bytes(raw)
    print(f"validated {len(rows)} spans, {len(raw)} bytes; dry_run={not a.send}")
    if a.send:
        api,secret=os.getenv("FI_API_KEY"),os.getenv("FI_SECRET_KEY")
        if not api or not secret:raise SystemExit("Missing dedicated Future AGI credentials")
        req=urllib.request.Request(ENDPOINT,data=raw,headers={"Content-Type":"application/json","X-Api-Key":api,"X-Secret-Key":secret},method="POST")
        with urllib.request.build_opener(NoRedirect).open(req,timeout=15) as res:
            body=res.read(1024)
            if res.status!=200:raise SystemExit("Unexpected status")
            if body:
                j=json.loads(body)
                if j.get("partialSuccess",{}).get("rejectedSpans","0") not in (0,"0"):raise SystemExit("Partial acceptance; verify in Observe")
            print("HTTP 200; verify actual trace in Observe before claiming ingestion.")
if __name__=="__main__":main()

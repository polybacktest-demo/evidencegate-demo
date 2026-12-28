"""Render a private, portable view of actual verifier results. No network or private inputs."""
import argparse, collections, html, json
from pathlib import Path
from urllib.parse import urlparse
esc=lambda v:html.escape(str(v),quote=True)
def source_link(url):
    p=urlparse(url)
    if p.scheme=="https" and p.hostname in ("api.github.com","pypi.org") and not p.username and not p.password and not p.port:
        return f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(url)}</a>'
    return 'No allowed source'
def render(rows,span_count,fetch_count,output):
    labels={"VERIFIED":"Verified","CONTRADICTED":"Contradicted","UNKNOWN":"Not established"}
    stats=collections.Counter(r["verdict"]["status"] for r in rows)
    assert sum(stats.values())==len(rows) and set(stats)<=labels.keys()
    cards=[]
    times=[]
    for i,row in enumerate(rows,1):
        v=row["verdict"];s=v["status"];t=v.get("retrieved_at");url=v.get("evidence_url");c=v.get("corroboration")
        if t:times.append(t)
        if c and c.get("retrieved_at"):times.append(c["retrieved_at"])
        actual=(esc(json.dumps(v["actual"],ensure_ascii=False)) if "actual" in v else esc(v.get("reason","Insufficient evidence")))
        fields=[]
        if url:
            fields.extend([f'<dt>Primary source</dt><dd>{source_link(url)}</dd>',f'<dt>Fetched UTC</dt><dd>{esc(t)}</dd>',f'<dt>Response SHA-256</dt><dd class="hash">{esc(v.get("evidence_sha256"))}</dd>'])
        if c:
            fields.extend([f'<dt>Corroborating endpoint</dt><dd>{source_link(c.get("evidence_url",""))}</dd>',f'<dt>Fetched UTC</dt><dd>{esc(c.get("retrieved_at"))}</dd>',f'<dt>Response SHA-256</dt><dd class="hash">{esc(c.get("evidence_sha256"))}</dd>'])
        if v.get("evidence_level"):fields.append(f'<dt>Evidence scope</dt><dd>{esc(v["evidence_level"])}</dd>')
        if "future_agi_evidence_check" in v:fields.append(f'<dt>Future AGI local ALK</dt><dd>{"Citation format passed" if v["future_agi_evidence_check"] else "Citation format failed"}</dd>')
        if not fields:fields.append('<dt>Decision</dt><dd>Abstained. No verified evidence for the claim.</dd>')
        cards.append(f'<article class="card {s.lower()}"><div class="line"><span class="index">{i:02}</span><span class="tag">{labels[s]}</span></div><h3>{esc(row["source_text"])}</h3><p class="actual"><b>{"Observed" if "actual" in v else "Reason"}:</b> {actual}</p><details><summary>Inspect evidence</summary><dl>{"".join(fields)}</dl></details></article>')
    blocked=stats["CONTRADICTED"]+stats["UNKNOWN"]
    snapshot=min(times,default="No public data fetched")
    page=f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EvidenceGate — verified research</title><style>
:root{{color-scheme:dark;--bg:#081320;--panel:#142437;--muted:#acbdd0;--green:#7fe0aa;--red:#ff9c9c;--amber:#ffe0a0}}*{{box-sizing:border-box}}body{{background:var(--bg);color:#f4f8ff;font:16px/1.55 system-ui,sans-serif;margin:0}}main{{max-width:1140px;margin:auto;padding:36px 20px 60px}}header{{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}}.brand{{font-weight:800;letter-spacing:.12em;font-size:19px}}.pill{{border:1px solid #66839b;border-radius:100px;padding:6px 12px;color:#cae0f4;font-size:13px}}h1{{font-size:clamp(34px,6vw,64px);line-height:1.05;letter-spacing:-.055em;max-width:900px;margin:28px 0 14px}}.lead{{max-width:760px;color:var(--muted);font-size:19px}}.score{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:30px 0 14px}}.tile{{background:var(--panel);border:1px solid #2f445a;border-radius:16px;padding:20px;min-width:0}}.big{{display:block;font-size:clamp(34px,7vw,62px);font-weight:800;line-height:1.1}}.green{{color:var(--green)}}.red{{color:var(--red)}}.amber{{color:var(--amber)}}.meta{{color:var(--muted);font-size:14px}}.callout{{padding:16px 20px;border-left:4px solid #89baff;background:#13263a;margin:24px 0;border-radius:9px}}h2{{font-size:24px;margin:34px 0 14px}}.cards{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}.card{{border:1px solid #30475b;background:var(--panel);padding:20px;border-radius:14px;overflow-wrap:anywhere}}.line{{display:flex;justify-content:space-between;align-items:center;gap:10px}}.index{{font-variant-numeric:tabular-nums;color:var(--muted)}}.tag{{font-size:13px;font-weight:750;border-radius:99px;padding:5px 12px;border:1px solid currentColor}}.verified .tag{{color:var(--green)}}.contradicted .tag{{color:var(--red)}}.unknown .tag{{color:var(--amber)}}h3{{font-size:19px;line-height:1.35;margin:16px 0}}.actual{{color:#d5e4f4}}details{{border-top:1px solid #385069;margin-top:15px;padding-top:12px}}summary{{cursor:pointer;font-weight:650;color:#95c8ff}}dl{{font-size:14px}}dt{{color:var(--muted);font-weight:700;margin-top:10px}}dd{{margin:0}}a{{color:#a2d3ff}}.hash{{font:12px/1.5 monospace}}footer{{margin-top:35px;border-top:1px solid #385069;padding-top:20px;font-size:13px;color:var(--muted)}}@media(max-width:640px){{main{{padding:24px 16px}}.cards{{grid-template-columns:1fr}}.tile{{padding:12px}}.tile span:last-child{{font-size:12px}}}}
</style></head><body><main><header><div class="brand">EVIDENCE<span class="green">GATE</span></div><span class="pill">Recorded live run • read-only</span></header><h1>{blocked} out of {len(rows)} claims were not safe to release as verified.</h1><p class="lead">Trust the evidence, not the confidence. The agent checks technical claims against exact public metadata, explains contradictions, and refuses to guess.</p><section class="score"><div class="tile"><span class="big green">{stats['VERIFIED']}</span><span>Verified</span></div><div class="tile"><span class="big red">{stats['CONTRADICTED']}</span><span>Contradicted</span></div><div class="tile"><span class="big amber">{stats['UNKNOWN']}</span><span>Not established</span></div></section><div class="meta">First evidence retrieval: {esc(snapshot)} • {span_count} locally recorded spans • {fetch_count} source access or corroboration spans</div><div class="callout"><b>Why this matters:</b> a confident report can mix facts, wrong statements and conclusions nobody can prove. EvidenceGate separates them before release. In this selected example, only the green claims are released as verified.</div><h2>Claim-by-claim findings</h2><section class="cards">{''.join(cards)}</section><h2>How it works</h2><div class="callout">Exact claim → public read-only source → entity, type and freshness checks → independent provider / corroborating endpoint when applicable → factual verdict → local Future AGI citation evaluation.</div><footer>EvidenceGate UA Lab • prototype v0.3 • snapshots reflect retrieval time, not current facts. 69/69 selected regression tests, not a general AI accuracy result. Local Future AGI Agent Learning Kit checks citation presence. Cloud eval completed; cloud trace ingestion unconfirmed. No guarantees of package security, authorship or legal status. This HTML is a recorded result viewer, not a live verifier; the accompanying Python command obtains new evidence.</footer></main></body></html>"""
    Path(output).write_text(page,encoding="utf-8")
    return dict(stats)
def main():
    p=argparse.ArgumentParser();p.add_argument("results");p.add_argument("trace");p.add_argument("output");a=p.parse_args()
    rows=json.loads(Path(a.results).read_text());spans=[json.loads(x) for x in Path(a.trace).read_text().splitlines() if x]
    names=collections.Counter(s["name"] for s in spans)
    network_names={"tool.fetch_public_github","tool.corroborate","tool.pypi_metadata","tool.github_cross_provider"}
    print("span names:",dict(names))
    # Count source access and corroboration spans, not actual unique HTTP requests.
    print(render(rows,len(spans),sum(n for k,n in names.items() if k in network_names),a.output))
if __name__=="__main__":main()

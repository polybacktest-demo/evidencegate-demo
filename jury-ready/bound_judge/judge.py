"""Offline private judge. Captured GitHub pair, fixed clock, no HTTP."""
import datetime as dt,json,hashlib,html
from pathlib import Path
from unittest.mock import patch
from offline_sdk import Span
import agent,evidence_policy
D=Path(__file__).resolve().parent
R=D/'receipts'
repo='helix-editor/helix'
records=json.loads((R/'index.json').read_text())
clock=dt.datetime.fromisoformat(records[-1]['retrieved_at'])
def load():
    result=[]
    for item in records:
        raw=(R/(item['name']+'.json')).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=item['sha256']: raise ValueError('archive drift')
        result.append(dict(item,raw=raw,payload=json.loads(raw)))
    return result
def verify(p,s,claim='MPL-2.0'):
    app=agent.Agent(Span(),lambda _:p,lambda _:s)
    with patch.object(agent,'now',lambda:clock),patch.object(evidence_policy,'now',lambda:clock):
        return app.verify([dict(repo=repo,metric='license',claimed=claim)])[0]
def scenarios():
    for name,explain in [
        ('Original','Metadata and license file agree. Both bodies match their receipts.'),
        ('Changed payload','Simulated edit to the parsed metadata. The license field still matches, but the body no longer does.'),
        ('Wrong digest','Simulated replacement of the license response digest.'),
        ('Missing proof','Simulated outage of the second endpoint.')]:
        p,s=load()
        if name=='Changed payload': p['payload']['stargazers_count']+=1
        if name=='Wrong digest': s['sha256']='0'*64
        if name=='Missing proof': s=None
        yield name,explain,verify(p,s)['status']
def render():
    cards=''
    for i,(name,why,status) in enumerate(scenarios()):
        cards+=f'<details {"open" if not i else ""}><summary>{name}<b class="{status}">{status}</b></summary><p>{why}</p></details>'
    sources=''.join(f'<p>{r["name"].title()} · {html.escape(r["retrieved_at"])}<code>{html.escape(r["url"])}<br>SHA-256 {r["sha256"]}</code></p>' for r in records)
    page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EvidenceGate · Receipt review</title><style>
*{box-sizing:border-box}body{margin:auto;max-width:690px;padding:24px 16px;background:#f3f5f4;color:#142e33;font:16px/1.48 system-ui}header{display:flex;justify-content:space-between;align-items:center;font-weight:750}small{font:12px monospace;letter-spacing:1px}article{background:#0c3541;color:white;padding:22px;border-radius:18px;margin:22px 0}article small{color:#90e2cc}h1{font-size:clamp(24px,5vw,34px);letter-spacing:-.8px;line-height:1.22;margin:12px 0}h2{font-size:18px;margin-top:26px}details{background:white;border:1px solid #cedcd9;border-radius:12px;margin:8px 0}summary{padding:16px 12px;cursor:pointer;font-weight:600}b{float:right;font:700 12px/24px monospace;padding:0 8px;border-radius:6px;background:#fff1cf;color:#714000}.VERIFIED{background:#d8f7e9;color:#09593a}p{font-size:14px;overflow-wrap:anywhere}details p{padding:0 14px 14px;margin:0;color:#41555c}code{display:block;font-size:12px;margin-top:6px}footer{border-top:1px solid #cedcd9;margin-top:24px;color:#455d60}
</style><header>EvidenceGate <small>OFFLINE REPLAY</small></header>
<article><small>CLAIM · GITHUB / HELIX-EDITOR</small><h1>GitHub identifies the license of helix-editor/helix as MPL-2.0.</h1>Two endpoints · One provider</article>
<h2>What changes the verdict?</h2><p>Open each result to inspect the check. Only the original uses untouched responses.</p>"""+cards+"""
<h2>Original response receipts</h2>"""+sources+"""<footer><p>Recorded checks with a frozen clock and local SDK doubles. A digest detects inconsistent data. It cannot authenticate a replacement of both data and digest.</p></footer></html>"""
    (D/'judge.html').write_text(page)
if __name__=='__main__': render()

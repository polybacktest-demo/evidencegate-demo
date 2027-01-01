import sys,json,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'bound_judge'))
from offline_sdk import Span
from agent import Agent,fetch_json,repo_url,valid_repo
from receipt_binding import parse
def check(c,cache=None):
    if not valid_repo(c['repo']): raise ValueError('public repo required')
    def get(url):
        if cache is None: return fetch_json(url)
        if capture:
            e=fetch_json(url)
            cache[url]={k:e[k] for k in ('url','sha256','retrieved_at')}
            cache[url]['body']=base64.b64encode(e['raw']).decode()
        e=cache[url].copy()
        raw=base64.b64decode(e.pop('body'),validate=True)
        return dict(e,raw=raw,payload=parse(raw))
    return Agent(Span(),lambda repo:get(repo_url(repo)),get).verify([c])[0]
capture=sys.argv[1]=='capture'
if capture:
    cache={}
    for c in json.loads(Path(sys.argv[2]).read_bytes()):
        print(c['repo'],check(c,cache)['status'])
    with open(sys.argv[3],'x') as f: json.dump(cache,f)
else:
    print(json.dumps(check(parse(sys.stdin.buffer.read()),None if sys.argv[1]=='live' else parse(Path(sys.argv[1]).read_bytes()))))

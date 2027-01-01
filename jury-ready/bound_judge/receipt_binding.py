"""Byte-bound GitHub receipts. No network or SDK dependencies."""
import hashlib,hmac,json
MAX=4_000_000

def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise ValueError('duplicate JSON field')
        obj[k]=v
    return obj

def reject(value):
    raise ValueError('nonfinite number')

def canonical(x):
    if type(x) is dict:
        for key,v in x.items():
            if type(key) is not str: raise ValueError('bad key')
            canonical(v)
    elif type(x) is list:
        for v in x: canonical(v)
    elif type(x) not in (bool,int,float,str,type(None)):
        raise ValueError('non-JSON type')
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':'))

def parse(raw):
    if type(raw) is not bytes or not 0<len(raw)<=MAX: raise ValueError('missing raw')
    try:
        obj=json.loads(raw.decode('utf-8'),object_pairs_hook=unique,parse_constant=reject)
        if type(obj) is not dict: raise ValueError('object required')
        canonical(obj)
        return obj
    except RecursionError as exc: raise ValueError('depth') from exc

def bind(e):
    if type(e) is not dict: raise ValueError('missing evidence')
    raw=e.get('raw')
    digest=e.get('sha256')
    if type(raw) is not bytes or len(raw)>MAX or type(digest) is not str or not digest.isascii() or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),digest):
        raise ValueError('receipt digest')
    parsed=parse(raw)
    try:
        if canonical(parsed)!=canonical(e.get('payload')): raise ValueError('receipt payload')
    except RecursionError as exc: raise ValueError('depth') from exc
    return dict(e,payload=parsed)

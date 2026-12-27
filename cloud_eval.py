"""Future AGI private Code evaluator; audits recorded verdicts against labels.
This is not a verification of the original source or a model baseline.
"""
def evaluate(input, output, expected, context, **kwargs):
    allowed = {"VERIFIED", "CONTRADICTED", "UNKNOWN"}
    ok = isinstance(output, str) and isinstance(expected, str) and output in allowed and expected in allowed and output == expected
    return {"score": 1.0 if ok else 0.0, "reason": "Exact valid verdict match" if ok else "Mismatch or missing/invalid verdict"}
if __name__ == '__main__':
    from itertools import product
    values=['VERIFIED','CONTRADICTED','UNKNOWN','',None,False,'verified',[]]
    for a,b in product(values,repeat=2):
        assert evaluate(None,a,b,{})['score']==float(type(a)==type(b)==str and a==b and a in values[:3])
    print('64 local evaluator controls passed')

import sys,types,contextlib
# In-memory SDK doubles for tracing and literal URL containment, unchanged core.
for name in ('fi','fi.alk','fi.alk.evals','opentelemetry','opentelemetry.sdk','opentelemetry.sdk.trace','opentelemetry.sdk.trace.sampling','opentelemetry.sdk.trace.export'):
    m=sys.modules[name]=types.ModuleType(name)
    if '.' in name: setattr(sys.modules[name.rsplit('.',1)[0]],name.split('.')[-1],m)
    for attr in ('trace','TracerProvider','ALWAYS_ON','SimpleSpanProcessor','SpanExporter','SpanExportResult'): setattr(m,attr,object)
def evaluate(test,output,keyword):
    if test!='contains': raise ValueError(test)
    return types.SimpleNamespace(passed=keyword in output)
sys.modules['fi.alk.evals'].evaluate=evaluate
class Span:
    def set_attribute(self,*args): pass
    def start_as_current_span(self,name): return contextlib.nullcontext(self)

import json
import os
import sys
import tempfile
import time
import tracemalloc
sys.path.insert(0, os.path.join(os.path.dirname(__file__),'..','plugin.video.lumacube','resources','lib'))
from lumacube.engine import SearchEngine
from lumacube.providers import Simulated
from lumacube.store import Store

with tempfile.TemporaryDirectory() as d:
    store=Store(os.path.join(d,'benchmark.sqlite'))
    providers=[Simulated('fast',.03,[{'title':'Ejemplo','url':'/video'}]),Simulated('slow',.6,cooperative=False),Simulated('error',.02,fail=True)]
    tracemalloc.start()
    rows, report=SearchEngine(providers,store,3,.15,1).search('test')
    _,peak=tracemalloc.get_traced_memory()
    before=time.monotonic()
    cancel_mark = []
    def request_cancel():
        if time.monotonic()-before >= .05:
            if not cancel_mark: cancel_mark.append(time.monotonic())
            return True
        return False
    _,cancelled=SearchEngine([Simulated('cancel',.7,cooperative=False)],store,1,1,2).search('test',cancel=request_cancel)
    cancel_delay = time.monotonic()-cancel_mark[0]
    store.put('key',rows,60); hits=sum(store.get('key') is not None for _ in range(100))
    report.update({'peak_python_bytes':peak, 'cancel_elapsed_seconds':cancelled['total_seconds'], 'cancel_request_to_return_seconds':cancel_delay, 'cache_hits':hits,'cache_lookups':100, 'error_rate':sum(x['status']!='ok' for x in report['providers'].values())/len(report['providers'])})
    print(json.dumps(report,indent=2)); store.close()

"""Per seed and 500-episode window: transports/100 (as macro_report) vs episodes with >=1 transport /100."""
import json, os, sys
from multiprocessing import Pool
SIM = os.path.expanduser('~/Mestrado/Simulation')
sys.path.insert(0, os.path.join(SIM, 'tools'))
import macro_report
d = json.load(open(sys.argv[1]))
jobs = [(arm, s, r['batch']) for arm in d['arms'] for s, r in d['arms'][arm].items()]
def one(job):
    arm, s, b = job
    seed = macro_report.scan('x', os.path.join(SIM, b, 's%s' % s, 'log.jsonl.gz'))
    out = {}
    for w in (500, 1000, 1500):
        eps = [seed.by_episode[e] for e in seed.episodes if w <= e < w + 500]
        out[w] = (sum(x['transport'] for x in eps) / len(eps) * 100, sum(1 for x in eps if x['transport']) / len(eps) * 100)
    return arm, s, out
with Pool(18) as p:
    res = p.map(one, jobs)
json.dump([[a, s, o] for a, s, o in res], open(sys.argv[2], 'w'))
for a, s, o in sorted(res):
    print(a, s, ' '.join('%d: %.1f/%.1f' % (w, *o[w]) for w in o))

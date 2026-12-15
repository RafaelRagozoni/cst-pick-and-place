"""Share of transport steps (held, goal transport, eps 1000-1999) with Effort >= 1.0, and progress before it
(Effort < 0.6, mm/step toward the pad), for every seed of the four TEN-01 arms."""
import gzip, json, os, sys
from multiprocessing import Pool
R = os.path.expanduser('~/Mestrado/Simulation/runs/')
ARMS = {
 'os_dois': {s: '2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois' for s in range(1, 10)},
 'so_esq': {s: ('2026-11-10_2342_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento' if s <= 3 else
                '2026-11-13_1327_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento-s4-9') for s in range(1, 10)},
 'so_tensao': {s: '2026-11-17_2036_C4_ucb-0.1_lp_tension_ten01-so-tensao' for s in range(1, 10)},
 'base': {s: ('2026-11-10_1003_C4_ucb-0.1_lp_env01-controle', '2026-11-10_1725_C4_ucb-0.1_lp_env01-controle-s456',
              '2026-11-10_2302_C4_ucb-0.1_lp_env01-controle-s789')[(s - 1) // 3] for s in range(1, 10)},
}
def scan(job):
    arm, s = job
    n = trap = early = 0; prog = 0.0; prev = None; last = -1
    with gzip.open(R + ARMS[arm][s] + '/s%d/log.jsonl.gz' % s, 'rt') as f:
        for line in f:
            i = line.find('"episode": '); ep = int(line[i + 11:line.index(',', i)])
            if ep < 1000:
                continue
            if ep > 1999:
                break
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                break
            if ep != last:
                prev, last = None, ep
            if 'goal' not in r:
                continue
            o = r['obs']; held = o['innerSense']['gripper']['isHolding']; pad = o['derived']['cubeToPadXY']
            if held and r['goal'] == 'transport':
                e = (r.get('drives') or {}).get('effort', 0); n += 1
                if e >= 1.0:
                    trap += 1
                elif e < 0.6:
                    early += 1
                    if prev is not None:
                        prog += prev - pad
            prev = pad if held else None
    return arm, s, n, trap / n if n else None, 1000 * prog / early if early else None
if __name__ == '__main__':
    jobs = [(a, s) for a in ARMS for s in range(1, 10)]
    with Pool(18) as p:
        out = p.map(scan, jobs)
    json.dump(out, open(sys.argv[1], 'w'))
    t = {(a, s): (n, tr, pr) for a, s, n, tr, pr in out}
    print('seed | armadilha %: os_dois / so_esq || so_tensao / base | avanço inicial mm: os_dois / so_esq || so_tensao / base')
    for s in range(1, 10):
        f = lambda a: '%4.0f' % (100 * t[a, s][1]) if t[a, s][1] is not None else '   -'
        g = lambda a: '%4.1f' % t[a, s][2] if t[a, s][2] is not None else '   -'
        print(s, '|', f('os_dois'), '/', f('so_esq'), '||', f('so_tensao'), '/', f('base'), '|',
              g('os_dois'), '/', g('so_esq'), '||', g('so_tensao'), '/', g('base'))
    for a in ARMS:
        tot = sum(t[a, s][0] for s in range(1, 10)); tr = sum(t[a, s][0] * (t[a, s][1] or 0) for s in range(1, 10))
        print(a, 'armadilha geral %.0f%%' % (100 * tr / tot), 'passos de transporte', tot)

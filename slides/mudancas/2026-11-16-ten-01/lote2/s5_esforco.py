"""Transport steps (held, goal transport), eps 1000-1999: share of base turn (move_j0_*) vs wrist turn
(move_j5_*) and mean progress toward the pad, by the Effort level of the step (cycles on the goal / 100)."""
import gzip, json, os, sys, collections
from multiprocessing import Pool
SIM = os.path.expanduser('~/Mestrado/Simulation/runs/')
RUNS = {
    'os_dois s5': '2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois/s5',
    'repete s5': '2026-11-17_2036_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois-s59-repete/s5',
    'so_tensao s5': '2026-11-17_2036_C4_ucb-0.1_lp_tension_ten01-so-tensao/s5',
    'so_esq s5': '2026-11-13_1327_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento-s4-9/s5',
    'base s5': '2026-11-10_1725_C4_ucb-0.1_lp_env01-controle-s456/s5',
    'repete s9': '2026-11-17_2036_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois-s59-repete/s9',
}
EDGES = [0.0, 0.3, 0.6, 1.0, 1.5, 99]
def bucket(e):
    for i in range(len(EDGES) - 1):
        if e < EDGES[i + 1]:
            return i
def scan(name):
    n = collections.Counter(); j0 = collections.Counter(); j5 = collections.Counter(); prog = collections.Counter()
    prev = None; last = -1
    with gzip.open(SIM + RUNS[name] + '/log.jsonl.gz', 'rt') as f:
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
                b = bucket((r.get('drives') or {}).get('effort', 0))
                n[b] += 1; h = r['habit_id']
                j0[b] += h.startswith('move_j0'); j5[b] += h.startswith('move_j5')
                if prev is not None:
                    prog[b] += prev - pad
            prev = pad if held else None
    return name, [(round(EDGES[b], 1), n[b], round(j0[b] / n[b], 2), round(j5[b] / n[b], 2),
                   round(1000 * prog[b] / n[b], 2)) for b in sorted(n)]
if __name__ == '__main__':
    with Pool(len(RUNS)) as p:
        out = dict(p.map(scan, RUNS))
    print('effort>=  steps  j0  j5  mm/step toward pad')
    for k, rows in out.items():
        print('==', k)
        for row in rows:
            print('   %4.1f %7d  %.2f %.2f  %5.2f' % row)
    json.dump(out, open(sys.argv[1], 'w'))

"""What s5 does while holding the cube, eps 1000-1999: tension runs vs no-tension runs (+ s9 rerun as normal).
Per run: goal share while holding; habit share with goal transport; per-step change of cube-to-pad xy with goal
transport; spread, curiosity, tension, executionsHere medians with goal transport; joint margin; where the cube
is when an episode ends held and away from the pad."""
import gzip, json, os, sys, statistics, collections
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
def med(xs):
    return round(statistics.median(xs), 4) if xs else None
def scan(name):
    goal_held = collections.Counter(); habit_tr = collections.Counter()
    dpad, spread, cur, ten, here, margin, task = [], [], [], [], [], [], []
    closer = farther = still = 0
    end_held_far = []; end_height = []
    tr_steps_per_ep = collections.Counter()
    prev = None; last_ep = -1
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
            if ep != last_ep:
                if prev is not None and prev['held'] and prev['pad'] > 0.05:
                    end_held_far.append(prev['pad']); end_height.append(prev['h'])
                prev = None; last_ep = ep
            if 'goal' not in r:
                continue
            o = r['obs']; held = o['innerSense']['gripper']['isHolding']; d = o['derived']
            cur_state = {'held': held, 'pad': d['cubeToPadXY'], 'h': d['cubeHeightAboveTable']}
            if held:
                goal_held[r['goal']] += 1
                if r['goal'] == 'transport':
                    tr_steps_per_ep[ep] += 1
                    habit_tr[r['habit_id']] += 1
                    dr = r.get('drives') or {}; ch = r.get('choice') or {}
                    spread.append(r.get('spread') or 0); cur.append(dr.get('curiosity', 0))
                    ten.append(dr.get('tension', 0)); task.append(dr.get('task', 0))
                    if 'executionsHere' in ch:
                        here.append(ch['executionsHere'])
                    margin.append(min(o['innerSense']['jointLimitMargin']))
                    if prev is not None and prev['held']:
                        delta = d['cubeToPadXY'] - prev['pad']; dpad.append(delta)
                        if delta < -1e-4: closer += 1
                        elif delta > 1e-4: farther += 1
                        else: still += 1
            prev = cur_state
    if prev is not None and prev['held'] and prev['pad'] > 0.05:
        end_held_far.append(prev['pad']); end_height.append(prev['h'])
    n = sum(goal_held.values()); nt = sum(habit_tr.values())
    q = lambda xs, p: round(sorted(xs)[int(p * (len(xs) - 1))], 3) if xs else None
    return name, {
        'held steps': n,
        'goal share while held': {k: round(v / n, 3) for k, v in goal_held.most_common()},
        'transport steps per ep (eps with any), median': med(list(tr_steps_per_ep.values())),
        'top habits in transport': [(k, round(v / nt, 3)) for k, v in habit_tr.most_common(6)],
        'per step: closer/farther/still': (round(closer / nt, 3), round(farther / nt, 3), round(still / nt, 3)),
        'mean dpad per transport step (mm)': round(1000 * sum(dpad) / len(dpad), 3) if dpad else None,
        'spread median (transport)': med(spread), 'curiosity median': med(cur), 'tension median': med(ten),
        'task median': med(task), 'executionsHere median': med(here), 'min joint margin median (rad)': med(margin),
        'eps ending held away from pad': len(end_held_far),
        'their cube-to-pad xy q25/q50/q75': (q(end_held_far, .25), q(end_held_far, .5), q(end_held_far, .75)),
        'their height q50': q(end_height, .5),
    }
if __name__ == '__main__':
    with Pool(len(RUNS)) as p:
        out = dict(p.map(scan, RUNS))
    json.dump(out, open(sys.argv[1], 'w'), indent=1)
    for k, v in out.items():
        print('==', k)
        for a, b in v.items():
            print('  ', a, ':', b)

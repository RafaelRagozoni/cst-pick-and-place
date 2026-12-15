"""ENV-01 D12: forgetting-only (no D2) vs control, 9 seeds, episodes 500-1999 in windows of 500.

Run from ~/Mestrado/Simulation:  python3 <this> OUT.json
Per arm, seed and window: collisions, grasps, transports per 100 and reach ticks (tools/macro_report.py
--window), successes (agent.out "success true"), and episodes in which grab_open was chosen as a new
plan under the release goal with the cube held (same rule as resultado.py of the ENV-01 slides).
"""
import gzip, json, os, re, subprocess, sys, zlib
from multiprocessing import Pool

SIM = os.path.expanduser('~/Mestrado/Simulation')
WINDOWS = [(500, 999), (1000, 1499), (1500, 1999)]
ARMS = {
    'controle': ['runs/2026-11-10_1003_C4_ucb-0.1_lp_env01-controle',
                 'runs/2026-11-10_1725_C4_ucb-0.1_lp_env01-controle-s456',
                 'runs/2026-11-10_2302_C4_ucb-0.1_lp_env01-controle-s789'],
    'so_esquecimento': ['runs/2026-11-10_2342_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento',
                        'runs/2026-11-13_1327_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento-s4-9'],
}
COLS = {'reach ticks': 'reach', 'grasps/100': 'grasps', 'transports/100': 'transports',
        'collisions/100': 'collisions'}


def seeds_of(batch):
    return sorted(int(d[1:]) for d in os.listdir(os.path.join(SIM, batch)) if re.fullmatch(r's\d+', d))


def macro(job):
    arm, batch, (first, last) = job
    cmd = ['python3', 'tools/macro_report.py', batch, '--window', str(first), str(last)]
    text = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=SIM).stdout
    header, rows = None, {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells and cells[0] == 'batch':
            header = cells
        elif header and line.startswith('| 2026'):
            row = dict(zip(header, cells))
            rows[int(row['seed'][1:])] = {v: float(row[k]) for k, v in COLS.items()}
    return arm, batch, first, rows


def opens(job):
    arm, batch, seed = job
    found, last_plan = [], None
    try:
        with gzip.open(os.path.join(SIM, batch, 's%d' % seed, 'log.jsonl.gz'), 'rt') as f:
            for line in f:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    break
                plan = r.get('plan')
                if r.get('goal') == 'release' and r.get('habit_id') == 'grab_open' and plan != last_plan \
                        and r.get('obs', {}).get('innerSense', {}).get('gripper', {}).get('isHolding'):
                    ep = r.get('episode')
                    if not found or found[-1] != ep:
                        found.append(ep)
                last_plan = plan
    except (EOFError, zlib.error, OSError) as e:
        print('opens: %s s%d: %s' % (batch, seed, e), flush=True)
    return arm, batch, seed, found


def successes(batch, seed):
    eps = []
    with open(os.path.join(SIM, batch, 's%d' % seed, 'agent.out'), errors='replace') as f:
        for line in f:
            m = re.search(r' ep +(\d+) ', line)
            if m and 'success true' in line:
                eps.append(int(m.group(1)))
    return eps


def main():
    out = {'windows': WINDOWS, 'arms': {a: {} for a in ARMS}}
    for arm, batches in ARMS.items():
        for b in batches:
            for s in seeds_of(b):
                out['arms'][arm][str(s)] = {'batch': b, 'successEpisodes': successes(b, s), 'w': {}}
    mjobs = [(a, b, w) for a, bs in ARMS.items() for b in bs for w in WINDOWS]
    ojobs = [(a, b, s) for a, bs in ARMS.items() for b in bs for s in seeds_of(b)]
    with Pool(18) as pool:
        mres = pool.map_async(macro, mjobs)
        for arm, batch, seed, found in pool.imap_unordered(opens, ojobs):
            out['arms'][arm][str(seed)]['opens'] = found
            print('opens done', arm, seed, flush=True)
        for arm, batch, first, rows in mres.get():
            for seed, row in rows.items():
                out['arms'][arm][str(seed)]['w'][str(first)] = row
            print('macro done', arm, batch[-20:], first, flush=True)
    with open(sys.argv[1], 'w') as f:
        json.dump(out, f, indent=1)


if __name__ == '__main__':
    main()

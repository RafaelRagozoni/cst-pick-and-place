"""TEN-01 batch 2 (2026-11-17): "tension only" against its twin (base), and the rerun of "both" s5/s9.
Same measures as the slides' resultado.py; "antes" = before the tension arm's own first success.

    cd ~/Mestrado/Simulation && python3 <this> slides/mudancas/2026-11-16-ten-01/resultado.json

Per arm and seed (vault spec TEN-01, Testing and D8; code_notes entry 61):
  successes   agent.out "success true", per window of 500 and in 1000-1999
  reach, grasps/100, transports/100, collisions/100
              tools/macro_report.py --window, in each window of 500, in 1000-1999, and before the
              both arm's first success of that seed (the same rule in both arms there: every tension
              credit is still 0)
  drops/100   the cube leaves the hand (held in one record, not in the next) with the goal at
              transport and the cube more than 5 cm (xy) from the pad: condition 2
  releases    the cube leaves the hand with the goal at release; hits: of those, followed by success
              before the hand holds the cube again; opens: whose last action was grab_open
  open height the cube's height above the table on the record before each release by grab_open (cm)
  condition 4 the final checkpoint (ep. 1999): grab_open's credit under the middle context
              release|h1, tension component, sum / agedCount
  R5          the tension credit of the final checkpoint summed by habit and by goal (+ holding flag)
A log record holds the observation seen before its action, so a let-go seen in record i is charged
to the goal and action of record i-1, as tools/carry_report.py does.
"""
import gzip, json, os, re, subprocess, sys, zlib
from multiprocessing import Pool

SIM = os.path.expanduser('~/Mestrado/Simulation')
SO_TENSAO = 'runs/2026-11-17_2036_C4_ucb-0.1_lp_tension_ten01-so-tensao'
BASE = {1: 'runs/2026-11-10_1003_C4_ucb-0.1_lp_env01-controle',
        4: 'runs/2026-11-10_1725_C4_ucb-0.1_lp_env01-controle-s456',
        7: 'runs/2026-11-10_2302_C4_ucb-0.1_lp_env01-controle-s789'}
REPETE = 'runs/2026-11-17_2036_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois-s59-repete'
ARMS = {'so_tensao': {s: SO_TENSAO for s in range(1, 10)},
        'base': {s: BASE[1 + 3 * ((s - 1) // 3)] for s in range(1, 10)},
        'os_dois_repete': {5: REPETE, 9: REPETE}}
TENSION_ARM_OF = {'so_tensao': 'so_tensao', 'base': 'so_tensao', 'os_dois_repete': 'os_dois_repete'}
WINDOWS = [(0, 499), (500, 999), (1000, 1499), (1500, 1999), (1000, 1999)]
READ = (1000, 1999)                              # D8: the conditions are read here
NEAR_PAD_XY = 0.05                               # m; goals.py's transport and success radius
LINE = re.compile(r'^\s+(?:bootstrap|refinement)\s+ep (\d+)\s+steps\s+\d+\s+success (true|false)')
COLS = {'reach ticks': 'reach', 'grasps/100': 'grasps', 'transports/100': 'transports',
        'collisions/100': 'collisions'}


def key(window):
    return '%d-%d' % window


def run_dir(arm, seed):
    return os.path.join(SIM, ARMS[arm][seed], 's%d' % seed)


def first_success(arm, seed):
    with gzip.open(os.path.join(run_dir(arm, seed), 'checkpoint.json.gz'), 'rt') as f:
        return json.load(f)['firstSuccess']


def macro(job):
    arm, seed, window, label = job
    cmd = ['python3', 'tools/macro_report.py', ARMS[arm][seed], '--seeds', str(seed),
           '--window', str(window[0]), str(window[1])]
    text = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=SIM).stdout
    header = None
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells and cells[0] == 'batch':
            header = cells
        elif header and line.startswith('| 2026'):
            row = dict(zip(header, cells))
            return arm, seed, label, {v: float(row[k]) for k, v in COLS.items()}
    raise RuntimeError('no row for %s s%d %s' % (arm, seed, label))


def blank():
    return {'successes': 0, 'drops': 0, 'releases': 0, 'hits': 0, 'opens': 0, 'hits_open': 0,
            'open_heights': []}


def scan(job):
    arm, seed = job
    run = run_dir(arm, seed)
    out = {key(w): blank() for w in WINDOWS}

    def keys_of(ep):
        return [key(w) for w in WINDOWS if w[0] <= ep <= w[1]]

    with open(os.path.join(run, 'agent.out')) as f:
        for line in f:
            m = LINE.match(line)
            if m and m.group(2) == 'true':
                for k in keys_of(int(m.group(1))):
                    out[k]['successes'] += 1
    prev, pending, last_ep = None, None, -1
    try:
        with gzip.open(os.path.join(run, 'log.jsonl.gz'), 'rt') as f:
            for line in f:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    break
                if 'goal' not in r:              # the episode's closing record
                    continue
                ep = r['episode']
                if ep != last_ep:
                    prev, pending, last_ep = None, None, ep
                obs = r['obs']
                held = obs['innerSense']['gripper']['isHolding']
                if pending is not None:
                    if r.get('success'):
                        for k in pending[0]:
                            out[k]['hits'] += 1
                            out[k]['hits_open'] += pending[1]
                        pending = None
                    elif held:
                        pending = None
                if prev is not None and prev['held'] and not held:
                    keys = keys_of(ep)
                    if prev['goal'] == 'transport' and obs['derived']['cubeToPadXY'] > NEAR_PAD_XY:
                        for k in keys:
                            out[k]['drops'] += 1
                    elif prev['goal'] == 'release':
                        was_open = prev['habit'] == 'grab_open'
                        for k in keys:
                            out[k]['releases'] += 1
                            out[k]['opens'] += was_open
                            if was_open:
                                out[k]['open_heights'].append(100 * prev['height'])
                        pending = (keys, was_open)
                        if r.get('success'):
                            for k in keys:
                                out[k]['hits'] += 1
                                out[k]['hits_open'] += was_open
                            pending = None
                prev = {'held': held, 'goal': r['goal'], 'habit': r['habit_id'],
                        'height': obs['derived']['cubeHeightAboveTable']}
    except (EOFError, zlib.error, OSError) as e:
        print('%s s%d: log ends early (%s)' % (arm, seed, e), file=sys.stderr)
    for w in out.values():
        h = w.pop('open_heights')
        w['open_height'] = sum(h) / len(h) if h else None

    with gzip.open(os.path.join(run, 'checkpoint.json.gz'), 'rt') as f:
        checkpoint = json.load(f)
    rows = checkpoint['credit']['table']['rows']
    cell = rows.get('grab_open', {}).get('middles', {}).get('release|h1')
    divisor = (cell.get('agedCount') or cell['count']) if cell else None
    by_habit, by_goal = {}, {}
    for habit, row in rows.items():
        for context, c in row['contexts'].items():
            tension = c['sum'][4] if len(c['sum']) > 4 else 0.0
            if tension:
                goal, state = context.split('|', 1)
                group = goal + ('|h1' if 'h1' in state else '|h0')
                by_habit[habit] = by_habit.get(habit, 0.0) + tension
                by_goal[group] = by_goal.get(group, 0.0) + tension
    return arm, seed, {
        'windows': out, 'nextEpisode': checkpoint['nextEpisode'],
        'firstSuccess': checkpoint['firstSuccess'],
        'open_tension_credit': cell['sum'][4] / divisor if cell and len(cell['sum']) > 4 else None,
        'open_task_credit': cell['sum'][1] / divisor if cell else None,
        'tension_by_habit': by_habit, 'tension_by_goal': by_goal}


def main():
    jobs = [(a, s) for a in ARMS for s in ARMS[a]]
    firsts = {(a, s): first_success(TENSION_ARM_OF[a], s) for a, s in jobs}
    macro_jobs = [(a, s, w, key(w)) for a, s in jobs for w in WINDOWS]
    macro_jobs += [(a, s, (0, firsts[a, s] - 1), 'antes') for a, s in jobs]
    with Pool(min(18, os.cpu_count() or 4)) as pool:
        scans = pool.map(scan, jobs)
        macros = pool.map(macro, macro_jobs)
    data = {'windows': [key(w) for w in WINDOWS], 'read': key(READ), 'arms': {}}
    for arm, seed, d in scans:
        data['arms'].setdefault(arm, {})[str(seed)] = d
    for arm, seed, label, cols in macros:
        seed_data = data['arms'][arm][str(seed)]
        if label == 'antes':
            seed_data['antes'] = dict(cols, last=firsts[arm, seed] - 1)
        else:
            seed_data['windows'][label].update(cols)
    data['batches'] = {a: sorted(set(ARMS[a].values())) for a in ARMS}
    with open(sys.argv[1], 'w') as f:
        json.dump(data, f, indent=1, sort_keys=True)
    print('wrote', sys.argv[1])


if __name__ == '__main__':
    main()

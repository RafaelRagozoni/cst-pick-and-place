"""ENV-01, why forgetting-only takes off: the credit of grab_open under release with the cube held.

Run from ~/Mestrado/Simulation:  python3 <this> IN_resultado_2000.json OUT.json
Per seed (both arms):
  ckpt[N]  from checkpoints/after-epN (every 100): for every habit, its middle cell 'release|h1'
           (count, units, sum per drive, W at N+1); and grab_open over the release contexts with the
           cube held: bins tried, bins whose own mean is positive in the task drive.
  log      per 100 episodes: under release with the cube held, new plans per habit; mean drive levels
           at those steps; each open (grab_open new plan): episode, cube height above table,
           cube-to-pad XY, and whether that episode succeeded.
"""
import gzip, json, os, re, sys, zlib
from multiprocessing import Pool

SIM = os.path.expanduser('~/Mestrado/Simulation')
START, STEP, EVERY = 0.999, 0.001, 10


def weight_after(a):
    w = 1.0
    for k in range(1, a + 1):
        w *= max(0.0, START - STEP * ((k - 1) // EVERY))
        if w < 1e-12:
            return 0.0
    return w


def ckpts(seed_dir, forgetting):
    out = {}
    d = os.path.join(seed_dir, 'checkpoints')
    for name in sorted(os.listdir(d)):
        m = re.match(r'after-ep(\d+)\.json\.gz', name)
        if not m:
            continue
        n = int(m.group(1))
        c = json.load(gzip.open(os.path.join(d, name), 'rt'))
        rows = c['credit']['table']['rows']
        mid = {}
        for habit, row in rows.items():
            cell = row['middles'].get('release|h1')
            if cell:
                last = cell.get('lastUseEpisode', -1)
                w = weight_after(n + 1 - last) if forgetting and last >= 0 else 1.0
                mid[habit] = {'count': cell['count'], 'units': cell.get('units', 0.0) or cell['count'], 'sum': cell['sum'], 'W': w}
        go = rows.get('grab_open', {}).get('contexts', {})
        bins = [v for k, v in go.items() if k.startswith('release|') and 'h1k' in k]
        pos = sum(1 for v in bins if (v.get('units', 0.0) or v['count']) > 0
                  and v['sum'][1] > 0)
        out[n] = {'mid': mid, 'openBins': len(bins), 'openBinsPositiveTask': pos,
                  'openBinCount': sum(v['count'] for v in bins)}
    return out


def logscan(seed_dir, success_eps):
    succ = set(success_eps)
    per = {}       # block -> {'plans': {habit: n}, 'drives': [sum4, n], 'opens': [...]}
    last_plan = None
    try:
        with gzip.open(os.path.join(seed_dir, 'log.jsonl.gz'), 'rt') as f:
            for line in f:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    break
                plan = r.get('plan')
                ep = r.get('episode')
                if r.get('goal') == 'release' and ep is not None and \
                        r.get('obs', {}).get('innerSense', {}).get('gripper', {}).get('isHolding'):
                    b = per.setdefault(ep // 100, {'plans': {}, 'drives': [[0, 0, 0, 0], 0], 'opens': []})
                    dr = r.get('drives', {})
                    for i, k in enumerate(('curiosity', 'task', 'safety', 'effort')):
                        b['drives'][0][i] += dr.get(k, 0.0)
                    b['drives'][1] += 1
                    if plan != last_plan:
                        h = r.get('habit_id')
                        b['plans'][h] = b['plans'].get(h, 0) + 1
                        if h == 'grab_open':
                            der = r['obs'].get('derived', {})
                            b['opens'].append([ep, der.get('cubeHeightAboveTable'), der.get('cubeToPadXY'),
                                               ep in succ])
                last_plan = plan
    except (EOFError, zlib.error, OSError) as e:
        print('log', seed_dir, e, flush=True)
    return per


def one(job):
    arm, seed, batch, success_eps = job
    sd = os.path.join(SIM, batch, 's%s' % seed)
    return arm, seed, {'ckpt': ckpts(sd, arm != 'controle'), 'log': logscan(sd, success_eps)}


def main():
    d = json.load(open(sys.argv[1]))
    jobs = [(arm, s, r['batch'], r['successEpisodes']) for arm in d['arms'] for s, r in d['arms'][arm].items()]
    out = {'controle': {}, 'so_esquecimento': {}}
    with Pool(9) as p:
        for arm, seed, res in p.imap_unordered(one, jobs):
            out[arm][seed] = res
            print('done', arm, seed, flush=True)
    json.dump(out, open(sys.argv[2], 'w'))


if __name__ == '__main__':
    main()

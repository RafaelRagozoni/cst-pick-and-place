"""The ENV-01 exploratory, measured (vault spec ENV-01, D7, D9, D10): per arm and seed, over episodes
500-999, what the three conditions look at, plus when the open came back in release.

    python3 slides/mudancas/2026-11-10-env-01/resultado.py      # -> resultado.json beside this file

Slow (it reads every log once, ~15 min); fatos.py reads resultado.json. A seed counts once it has
reached episode 999: the seeds that succeeded run on to 1000 episodes after their first success
(--eref 1000), and those episodes are left out.

  - collisions, grasps, transports per 100 episodes and reach ticks: tools/macro_report.py
    --window 500 999, from the main checkout (the tool that read the 3-seed result, entry 55).
  - successes: episodes whose agent.out line says "success true", per block of 100 (0-999).
  - opens: episodes in which grab_open was chosen (a new plan) under the release goal with the cube
    held (obs.innerSense.gripper.isHolding), 0-999.
"""
import gzip
import json
import os
import re
import subprocess
import sys
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import slide_facts as sf                        # noqa: E402

SIM = os.path.dirname(sf.RUNS)
FIRST, LAST = 500, 999
ARMS = {
    'controle': ['2026-11-10_1003_C4_ucb-0.1_lp_env01-controle',
                 '2026-11-10_1725_C4_ucb-0.1_lp_env01-controle-s456',
                 '2026-11-10_2302_C4_ucb-0.1_lp_env01-controle-s789'],
    'so_grupo': ['2026-11-10_1015_C4_ucb-0.1_lp_capped_env01-so-grupo',
                 '2026-11-10_1725_C4_ucb-0.1_lp_capped_env01-so-grupo-s456',
                 '2026-11-10_2302_C4_ucb-0.1_lp_capped_env01-so-grupo-s789'],
    'esquecimento': ['2026-11-10_1015_C4_ucb-0.1_lp_forget0.999-0.001-10_capped_env01-esquecimento',
                     '2026-11-10_1726_C4_ucb-0.1_lp_forget0.999-0.001-10_capped_env01-esquecimento-s456',
                     '2026-11-10_2303_C4_ucb-0.1_lp_forget0.999-0.001-10_capped_env01-esquecimento-s789'],
    'so_esquecimento': ['2026-11-10_2342_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento'],
}
COLS = {'reach ticks': 'reach', 'grasps/100': 'grasps', 'transports/100': 'transports',
        'collisions/100': 'collisions'}


def seed_dirs(batch):
    path = sf.run_path(batch)
    if not os.path.isdir(path):
        return []
    return sorted(int(d[1:]) for d in os.listdir(path) if re.fullmatch(r's\d+', d))


def agent_out(batch, seed):
    """Last episode, and successes per block of 100 over 0-999."""
    last, blocks = -1, [0] * 10
    with open(os.path.join(sf.run_path(batch), 's%d' % seed, 'agent.out'), errors='replace') as f:
        for line in f:
            m = re.search(r' ep +(\d+) ', line)
            if not m:
                continue
            episode = int(m.group(1))
            last = max(last, episode)
            if 'success true' in line and episode <= LAST:
                blocks[episode // 100] += 1
    return last, blocks


def opens(batch, seed):
    """Episodes (0-999) in which grab_open was chosen under release with the cube held."""
    found, last_plan = [], None
    try:
        with gzip.open(os.path.join(sf.run_path(batch), 's%d' % seed, 'log.jsonl.gz'), 'rt') as f:
            for line in f:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    break
                episode = r.get('episode')
                if episode is not None and episode > LAST:
                    break
                plan = r.get('plan')
                if r.get('goal') == 'release' and r.get('habit_id') == 'grab_open' and plan != last_plan \
                        and r.get('obs', {}).get('innerSense', {}).get('gripper', {}).get('isHolding'):
                    if not found or found[-1] != episode:
                        found.append(episode)
                last_plan = plan
    except (EOFError, zlib.error, OSError):
        pass                                     # a log still being written ends mid-member
    return found


def macro(batch, seeds):
    cmd = ['python3', os.path.join(SIM, 'tools', 'macro_report.py'), sf.run_path(batch), '--window',
           str(FIRST), str(LAST), '--seeds'] + [str(s) for s in seeds]
    text = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=SIM).stdout
    header, rows = None, {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells and cells[0] == 'batch':
            header = cells
        elif header and line.startswith('| 2026'):
            row = dict(zip(header, cells))
            rows[int(row['seed'][1:])] = {v: float(row[k]) for k, v in COLS.items()}
    return rows


def one_batch(job):
    arm, batch = job
    done = {}
    for seed in seed_dirs(batch):
        last, blocks = agent_out(batch, seed)
        if last >= LAST:
            done[seed] = {'last': last, 'blocks': blocks}
    if not done:
        return arm, batch, {}
    for seed, row in macro(batch, sorted(done)).items():
        done[seed].update(row)
    for seed in done:
        done[seed]['opens'] = opens(batch, seed)
        done[seed]['successes'] = sum(done[seed]['blocks'][FIRST // 100:])
        done[seed]['batch'] = batch
    return arm, batch, done


def main():
    jobs = [(arm, b) for arm, batches in ARMS.items() for b in batches]
    out = {'window': [FIRST, LAST], 'arms': {arm: {} for arm in ARMS}, 'batches': ARMS}
    with Pool(len(jobs)) as pool:
        for arm, batch, seeds in pool.imap_unordered(one_batch, jobs):
            for seed, row in seeds.items():
                out['arms'][arm][str(seed)] = row
            print('%-16s %-80s seeds %s' % (arm, batch, sorted(seeds)), flush=True)
    with open(os.path.join(HERE, 'resultado.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, indent=1)
        f.write('\n')


if __name__ == '__main__':
    main()

"""What the macros did in each seed of the two strategies with the sum rule: the input of this deck's
seed slide. Reads the logs once (minutes) and writes macros.json.gz; fatos.py reads that file.

    cd ~/Mestrado/Simulation
    python3 slides/mudancas/2026-12-11-mac-01-soma-resultado/macros.py

Per seed, from the HabitLearner's macro events (logged as `macro` on a record, the terminal record
included; tools/macro_report.py reads the same field):
  created            macros created (event 'created'; a replacement, 'replaced', is counted apart)
  replaced           macros that replaced a longer one of the same start (MAC-01 D4)
  refused            macros not created because 100 were active (MAC-01 D10)
  first_refused      the episode of the first refusal: the cap was full from then on, or None
Per episode, from the records before the terminal one:
  ticks, macro_ticks records in the episode, and those whose habit_id is a macro (macro_*)
"""
import gzip
import json
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import comparison_measures as measures          # noqa: E402
import runlog                                   # noqa: E402

ARMS = ('base_soma', 'ten01_soma')
OUT = 'macros.json.gz'


def scan(job):
    arm, seed, run = job
    out = {'created': 0, 'replaced': 0, 'refused': 0, 'first_refused': None, 'episodes': {}}
    for r in runlog.records(os.path.join(run, 'log.jsonl.gz')):
        ep = r['episode']
        for event in r.get('macro') or ():
            kind = event['kind']
            if kind in ('created', 'replaced', 'refused'):
                out[kind] += 1
            if kind == 'refused' and out['first_refused'] is None:
                out['first_refused'] = ep
        if r.get('done') and 'episode_summary' in r:
            continue
        row = out['episodes'].setdefault(str(ep), [0, 0])
        row[0] += 1
        habit = r.get('habit_id') or ''
        row[1] += habit.startswith('macro_')
    return arm, seed, out


def main():
    strategies = measures.read_strategies(HERE)
    jobs = [(arm, seed, run) for arm, seed, run in measures.seed_runs(strategies) if arm in ARMS]
    data = {arm: {} for arm in ARMS}
    with Pool(min(len(jobs), os.cpu_count() or 1)) as pool:
        for arm, seed, out in pool.imap_unordered(scan, jobs):
            data[arm][str(seed)] = out
            print('%-11s s%s created %4d replaced %4d refused %5d first refused %s' % (
                arm, seed, out['created'], out['replaced'], out['refused'], out['first_refused']), flush=True)
    with gzip.open(os.path.join(HERE, OUT), 'wt', encoding='utf-8') as f:
        json.dump(data, f)
    print('wrote', os.path.join(HERE, OUT))


if __name__ == '__main__':
    main()

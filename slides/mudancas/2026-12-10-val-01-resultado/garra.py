"""What the gripper does around the cube, per episode, in the four strategies of this deck: the
measures of the VAL-01 predictions (spec VAL-01, Testing) and of the novelty smoke (entry 68), which
the comparison standard does not have.

    cd ~/Mestrado/Simulation && python3 slides/mudancas/2026-12-10-val-01-resultado/garra.py

Writes garra.json.gz: {strategy: {seed: [row per episode]}}, read by this deck's fatos.py. A record
is one tick; a choice is a record whose plan (the agent's selection counter) differs from the record
before it in the episode. Per episode:
  reach, grasp     the hand came within 5 cm of the cube; the hand held the cube (isHolding)
  entries          before the first grasp, the times the hand entered the 5 cm sphere; open_entries,
                   those with the gripper commanded open at the entry (chegada_garra.py, entry 68)
  closes_far       choices of grab_close with the hand farther than 5 cm and nothing held
  window           between the first reach and the first grasp, with the goal at grasp: ticks per
                   habit group (wrist = move_j5*, close = grab_close, open = grab_open, other); the
                   wrist share of these ticks, in episodes that reach and do not grasp, is entry 65's
                   "77-84% are wrist turns" (eps. 1500-1999)
  open_near        choices per habit group with the goal at grasp, nothing held, the hand within 5 cm
                   and the gripper commanded open: the prediction "the most common choice with the
                   gripper open near the cube becomes closing"
"""
import gzip
import json
import os
import sys
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import comparison_measures as measures          # noqa: E402
import runlog                                   # noqa: E402

REACH = 0.05
GROUPS = ['wrist', 'close', 'open', 'other']


def group(habit):
    habit = habit or '-'
    if habit == 'grab_close':
        return 'close'
    if habit == 'grab_open':
        return 'open'
    if habit.startswith('move_j5'):
        return 'wrist'
    return 'other'


def blank(ep):
    return {'ep': ep, 'reach': False, 'grasp': False, 'entries': 0, 'open_entries': 0,
            'closes_far': 0, 'window': dict.fromkeys(GROUPS, 0), 'open_near': dict.fromkeys(GROUPS, 0)}


def scan(job):
    arm, seed, run = job
    rows = {}
    row, prev = None, None
    try:
        for r in runlog.records(os.path.join(run, 'log.jsonl.gz')):
            ep = r['episode']
            if ep >= 2000:
                break
            if row is None or row['ep'] != ep:
                row = rows.setdefault(ep, blank(ep))
                prev = None
            if r.get('done'):
                prev = None
                continue
            gripper = r['obs']['innerSense']['gripper']
            d = r['obs']['derived']['eefToCube']
            held = gripper['isHolding']
            chosen = prev is None or r.get('plan') != prev['plan']
            habit = group(r.get('habit_id'))
            if held:
                row['grasp'] = True
            if d <= REACH:
                row['reach'] = True
            if not row['grasp']:
                if d <= REACH and (prev is None or prev['d'] > REACH):
                    row['entries'] += 1
                    row['open_entries'] += bool(gripper.get('commanded_open'))
                if row['reach'] and r.get('goal') == 'grasp':
                    row['window'][habit] += 1
            if chosen and not held:
                if habit == 'close' and d > REACH:
                    row['closes_far'] += 1
                if r.get('goal') == 'grasp' and d <= REACH and gripper.get('commanded_open'):
                    row['open_near'][habit] += 1
            prev = {'plan': r.get('plan'), 'd': d}
    except (EOFError, zlib.error, OSError) as e:
        print('%s s%d: log ends early (%s)' % (arm, seed, e), file=sys.stderr)
    return arm, seed, [rows[e] for e in sorted(rows)]


def main():
    jobs = measures.seed_runs(measures.read_strategies(HERE))
    with Pool(min(12, len(jobs))) as pool:
        scans = pool.map(scan, jobs)
    data = {}
    for arm, seed, rows in scans:
        data.setdefault(arm, {})[str(seed)] = rows
    out = os.path.join(HERE, 'garra.json.gz')
    with gzip.open(out, 'wt', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'))
    for arm, seeds in data.items():
        print(arm, {s: len(rows) for s, rows in sorted(seeds.items(), key=lambda kv: int(kv[0]))})
    print('wrote', out)


if __name__ == '__main__':
    main()

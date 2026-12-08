"""What every episode of the four TEN-01 arms did, one row per episode: the input of the comparison
deck (MET-01 pilot). Reading the 36 logs takes minutes; everything after this reads episodios.json.gz.

    cd ~/Mestrado/Simulation && python3 slides/mudancas/2026-12-08-met-01-piloto/medidas.py

Arms (vault spec TEN-01, Testing; ENV-01 for the two arms without tension), seeds 1-9, eps. 0-1999:
  base              neither forgetting nor tension (ENV-01's control)
  so_esquecimento   forgetting 0.999,0.001,10 (ENV-01)
  so_tensao         --tension (TEN-01, batch 2)
  os_dois           forgetting + tension (TEN-01, batch 1)

Per episode, from the log (a record holds the observation seen before its action, so a change seen in
record i is charged to the goal of record i-1, as tools/carry_report.py does):
  success, steps, energy   the episode summary: success, steps, jointEnergy
  stage step               the step of the first record whose goal_fired is that stage (reach, grasp,
                           transport, release), as tools/macro_report.py reads "reach ticks"; None if
                           the stage never fired in the episode
  collisions               collision onsets: envCollision or selfCollision on in a record and off in the
                           one before, the terminal record included (tools/macro_report.py)
  drops                    the cube leaves the hand with the goal at transport or recover and the cube
                           more than 5 cm (xy) from the pad's centre (TEN-01 condition 2, plus recover:
                           the open item of the spec, s5 of 17/11); also split by goal
  releases, bounces        the cube leaves the hand with the goal at release; a bounce is a release not
                           followed by success before the hand holds the cube again or the episode ends
                           (TEN-01 resultado.py: releases - hits)
  precision                at a success, the cube's xy distance to the pad's centre on the terminal
                           record (cm)

Known risk (user, 08/12): no test covers these definitions. They were checked once, against TEN-01's
resultado.json (successes, releases, hits) and macro_report (collisions, reach steps, grasps), equal in
all 36 seeds. A change in the log (field names, the record convention, goal names) can break them
quietly; the next comparisons will show whether they survive. If one breaks, write the test then.
"""
import glob
import gzip
import json
import os
import sys
import zlib
from multiprocessing import Pool

SIM = os.path.expanduser('~/Mestrado/Simulation')
sys.path.insert(0, os.path.join(SIM, 'tools'))
import runlog                                   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'episodios.json.gz')
BATCHES = {
    'base': ['runs/2026-11-10_1003_C4_ucb-0.1_lp_env01-controle',
             'runs/2026-11-10_1725_C4_ucb-0.1_lp_env01-controle-s456',
             'runs/2026-11-10_2302_C4_ucb-0.1_lp_env01-controle-s789'],
    'so_esquecimento': ['runs/2026-11-10_2342_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento',
                        'runs/2026-11-13_1327_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento-s4-9'],
    'so_tensao': ['runs/2026-11-17_2036_C4_ucb-0.1_lp_tension_ten01-so-tensao'],
    'os_dois': ['runs/2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois'],
}
STAGES = ['reach', 'grasp', 'transport', 'release']
NEAR_PAD_XY = 0.05                               # m; goals.py's transport and success radius
DROP_GOALS = ('transport', 'recover')


def seed_runs():
    """[(arm, seed, run folder)], every seed of every arm's batches."""
    out = []
    for arm, batches in BATCHES.items():
        for batch in batches:
            for d in sorted(glob.glob(os.path.join(SIM, batch, 's*'))):
                if os.path.exists(os.path.join(d, 'run.json')):
                    with open(os.path.join(d, 'run.json')) as f:
                        meta = json.load(f)
                    out.append((arm, meta['seed'], d))
    return out


def collided(record):
    inner = record['obs']['innerSense']
    return bool(inner.get('envCollision')) or bool(inner.get('selfCollision'))


def blank(ep):
    return {'ep': ep, 'success': False, 'steps': None, 'energy': None, 'precision': None,
            'stage': dict.fromkeys(STAGES), 'collisions': 0, 'drops': 0, 'drops_transport': 0,
            'drops_recover': 0, 'releases': 0, 'bounces': 0}


def scan(job):
    arm, seed, run = job
    episodes = {}
    row, prev, pending = None, None, False      # pending: a release waiting for success or regrasp
    try:
        for r in runlog.records(os.path.join(run, 'log.jsonl.gz')):
            ep = r['episode']
            if row is None or row['ep'] != ep:
                row = episodes.setdefault(ep, blank(ep))
                prev, pending = None, False
            if prev is not None and collided(r) and not collided(prev):
                row['collisions'] += 1
            if r.get('done') and 'episode_summary' in r:
                s = r['episode_summary']
                row['success'] = bool(s.get('success'))
                row['steps'] = s.get('steps')
                row['energy'] = s.get('jointEnergy')
                if row['success']:
                    row['precision'] = 100 * r['obs']['derived']['cubeToPadXY']
                if pending and not row['success']:
                    row['bounces'] += 1
                prev, pending = None, False
                continue
            fired = r.get('goal_fired')
            if fired in row['stage'] and row['stage'][fired] is None:
                row['stage'][fired] = r['step']
            held = r['obs']['innerSense']['gripper']['isHolding']
            if pending:
                if r.get('success'):
                    pending = False
                elif held:
                    row['bounces'] += 1
                    pending = False
            if prev is not None and prev['held'] and not held:
                if prev['goal'] == 'release':
                    row['releases'] += 1
                    pending = not r.get('success')
                elif prev['goal'] in DROP_GOALS and r['obs']['derived']['cubeToPadXY'] > NEAR_PAD_XY:
                    row['drops'] += 1
                    row['drops_' + prev['goal']] += 1
            prev = {'held': held, 'goal': r.get('goal'), 'obs': r['obs']}
            prev['obs'] = {'innerSense': r['obs']['innerSense']}
    except (EOFError, zlib.error, OSError) as e:
        print('%s s%d: log ends early (%s)' % (arm, seed, e), file=sys.stderr)
    with gzip.open(os.path.join(run, 'checkpoint.json.gz'), 'rt') as f:
        first = json.load(f)['firstSuccess']
    with open(os.path.join(run, 'run.json')) as f:
        meta = json.load(f)
    fingerprint = meta.get('fingerprint') or {}
    return arm, seed, {'run': os.path.relpath(run, SIM), 'firstSuccess': first,
                       'commit': (fingerprint.get('commit') or '')[:7],
                       'episodes': [episodes[e] for e in sorted(episodes)]}


def main():
    jobs = seed_runs()
    with Pool(min(12, len(jobs))) as pool:
        scans = pool.map(scan, jobs)
    data = {'stages': STAGES, 'arms': {}}
    for arm, seed, d in scans:
        data['arms'].setdefault(arm, {})[str(seed)] = d
    with gzip.open(OUT, 'wt', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'))
    for arm, seeds in data['arms'].items():
        print(arm, {s: len(d['episodes']) for s, d in sorted(seeds.items(), key=lambda kv: int(kv[0]))})
    print('wrote', OUT)


if __name__ == '__main__':
    main()

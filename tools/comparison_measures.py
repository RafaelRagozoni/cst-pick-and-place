"""What every episode of every strategy did, one row per episode: the input of a comparison deck (the
standard of 08/12, code_notes entry 64). Reading the logs takes minutes; everything after this reads
the deck's episodios.json.gz.

    cd ~/Mestrado/Simulation && python3 tools/comparison_measures.py slides/mudancas/<deck>

The strategies, and the batches each one's seeds come from, are in the deck's estrategias.json
(tools/comparison_facts.py reads the same file):
    {"estrategias": [{"chave": "os_dois", "nome": "os dois", "cor": "#3b2390",
                      "descricao": "...", "baterias": ["runs/<batch>", ...]}, ...], ...}
Every seed folder (s*, with a run.json) of every batch is read.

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
all 36 seeds of the pilot. A change in the log (field names, the record convention, goal names) can
break them quietly; the next comparisons will show whether they survive. If one breaks, write the
test then.
"""
import argparse
import glob
import gzip
import json
import os
import sys
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runlog                                   # noqa: E402

SIM = os.path.expanduser('~/Mestrado/Simulation')
STRATEGIES_FILE = 'estrategias.json'
EPISODES_FILE = 'episodios.json.gz'
STAGES = ['reach', 'grasp', 'transport', 'release']
NEAR_PAD_XY = 0.05                               # m; goals.py's transport and success radius
DROP_GOALS = ('transport', 'recover')


def read_strategies(deck_dir):
    """The deck's estrategias.json."""
    with open(os.path.join(deck_dir, STRATEGIES_FILE), encoding='utf-8') as f:
        return json.load(f)


def seed_runs(strategies):
    """[(strategy key, seed, run folder)], every seed of every strategy's batches."""
    out = []
    for strategy in strategies['estrategias']:
        for batch in strategy['baterias']:
            folders = sorted(glob.glob(os.path.join(SIM, batch, 's*')))
            if not folders:
                raise SystemExit('%s: no seed folders in %s' % (strategy['chave'], batch))
            for d in folders:
                if os.path.exists(os.path.join(d, 'run.json')):
                    with open(os.path.join(d, 'run.json')) as f:
                        meta = json.load(f)
                    out.append((strategy['chave'], meta['seed'], d))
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
                       'commit': (fingerprint.get('commit') or meta.get('commit') or '')[:7],
                       'episodes': [episodes[e] for e in sorted(episodes)]}


def measure(deck_dir):
    """Scans every seed of the deck's strategies and writes its episodios.json.gz."""
    strategies = read_strategies(deck_dir)
    jobs = seed_runs(strategies)
    with Pool(min(12, len(jobs))) as pool:
        scans = pool.map(scan, jobs)
    data = {'stages': STAGES, 'arms': {}}
    for strategy in strategies['estrategias']:
        data['arms'][strategy['chave']] = {}
    for arm, seed, d in scans:
        data['arms'][arm][str(seed)] = d
    out = os.path.join(deck_dir, EPISODES_FILE)
    with gzip.open(out, 'wt', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'))
    for arm, seeds in data['arms'].items():
        print(arm, {s: len(d['episodes']) for s, d in sorted(seeds.items(), key=lambda kv: int(kv[0]))})
    print('wrote', out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('deck', help='the deck folder, with its estrategias.json')
    measure(os.path.abspath(parser.parse_args().deck))


if __name__ == '__main__':
    main()

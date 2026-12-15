"""The "face" of the two seeds that fail condition 3 of TEN-01 (code_notes entry 61): how seeds 5 and
9 of the "both" arm spend their episodes, next to the same seeds of the twin (forgetting only).

    cd ~/Mestrado/Simulation
    python3 slides/mudancas/2026-11-16-ten-01/cara.py slides/mudancas/2026-11-16-ten-01/cara.json

Per run, episodes 1000-1999 (the window of the conditions):
  - the step where the goal first becomes grasp (the arm reached the cube) and the first step with
    the cube held, medians over the episodes that hold it;
  - episodes that grasp (the grasp stage done), that carry (the transport stage done), and that
    grasp, do not carry and end with the cube in hand away from the pad (the time ran out);
  - lets go in recover: the cube, held at the record before, is not held, and the goal of the record
    before is recover (the goal that runs when Safety is high: a collision or a joint at its limit;
    GoalGeneratorCodelet, DriveGeneratorCodelet). The collision flags of that record come along.
Per run, final checkpoint: the credit of grab_open in recover contexts with the cube (h1), summed
over contexts, sum / agedCount per drive.
"""
import gzip
import json
import os
import statistics
import sys

RUNS = os.environ.get('SIM_RUNS', os.path.expanduser('~/Mestrado/Simulation/runs'))
BATCHES = {
    'os_dois': '2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois',
    'so_esquecimento': '2026-11-13_1327_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento-s4-9',
}
SEEDS = ('5', '9')
FIRST, LAST = 1000, 1999
NEAR_PAD_XY = 0.05                      # carry_report.NEAR_PAD_XY
DRIVES = ('curiosity', 'task', 'safety', 'effort', 'tension')


def episodes(log):
    """One dict per episode in [FIRST, LAST]."""
    found, current, before = [], None, None
    with gzip.open(log, 'rt') as log_file:
        for line in log_file:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                break
            episode = record.get('episode')
            if episode is None or episode < FIRST:
                continue
            if episode > LAST:
                break
            if current is None or current['episode'] != episode:
                current = {'episode': episode, 'grasp_goal': None, 'hold': None, 'goals': [],
                           'end_hold': False, 'end_pad': None, 'recover_letgo': 0,
                           'recover_letgo_collision': 0}
                found.append(current)
                before = None
            if record.get('done'):
                current['goals'] = (record.get('episode_summary') or {}).get('goalsReached') or []
                continue
            observation = record.get('obs')
            if observation is None:
                continue
            holding = bool(observation['innerSense']['gripper']['isHolding'])
            if record.get('goal') == 'grasp' and current['grasp_goal'] is None:
                current['grasp_goal'] = record['step']
            if holding and current['hold'] is None:
                current['hold'] = record['step']
            if before is not None and before['holding'] and not holding and before['goal'] == 'recover':
                current['recover_letgo'] += 1
                current['recover_letgo_collision'] += int(before['collision'])
            current['end_hold'], current['end_pad'] = holding, observation['derived']['cubeToPadXY']
            sense = observation['innerSense']
            before = {'holding': holding, 'goal': record.get('goal'),
                      'collision': bool(sense.get('envCollision') or sense.get('selfCollision'))}
    return found


def open_in_recover(checkpoint):
    with gzip.open(checkpoint, 'rt') as f:
        rows = json.load(f)['credit']['table']['rows']
    total, aged, count = [0.0] * len(DRIVES), 0.0, 0
    for context, cell in rows.get('grab_open', {}).get('contexts', {}).items():
        goal, _, state = context.partition('|')
        if goal == 'recover' and 'h1' in state:
            aged += cell.get('agedCount', 0.0)
            count += cell.get('count', 0)
            total = [a + b for a, b in zip(total, cell['sum'])]
    return {'agedCount': aged, 'count': count,
            'mean': {d: (s / aged if aged else None) for d, s in zip(DRIVES, total)}}


def summarize(found):
    held = [e for e in found if e['hold'] is not None]
    grasped = [e for e in found if 'grasp' in e['goals']]
    carried = [e for e in found if 'transport' in e['goals']]
    timed_out = [e for e in grasped if 'transport' not in e['goals'] and e['end_hold']
                 and (e['end_pad'] or 1.0) > NEAR_PAD_XY]
    return {
        'episodes': len(found),
        'grasp_goal_median': statistics.median(e['grasp_goal'] for e in held if e['grasp_goal'] is not None),
        'hold_median': statistics.median(e['hold'] for e in held),
        'grasped': len(grasped), 'carried': len(carried), 'timed_out_holding': len(timed_out),
        'recover_letgo_episodes': sum(1 for e in found if e['recover_letgo']),
        'recover_letgo_events': sum(e['recover_letgo'] for e in found),
        'recover_letgo_collision': sum(e['recover_letgo_collision'] for e in found),
    }


def main():
    out = sys.argv[1]
    result = {'window': '%d-%d' % (FIRST, LAST), 'batches': {k: 'runs/' + v for k, v in BATCHES.items()},
              'arms': {}}
    for arm, batch in BATCHES.items():
        result['arms'][arm] = {}
        for seed in SEEDS:
            run = os.path.join(RUNS, batch, 's' + seed)
            entry = summarize(episodes(os.path.join(run, 'log.jsonl.gz')))
            entry['open_in_recover'] = open_in_recover(os.path.join(run, 'checkpoint.json.gz'))
            result['arms'][arm][seed] = entry
            print(arm, seed, json.dumps(entry))
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()

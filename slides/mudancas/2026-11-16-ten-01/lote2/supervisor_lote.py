"""Runs a TEN-01 batch (vault spec TEN-01, D6/D12) so that every seed ends at episode 2000.

Phase 1 runs until each seed's first success (--eref 0). As soon as a seed stops there, it is resumed
with --eref 1999 - first, so its refinement ends at episode 1999, as ENV-01's runs did by hand. A seed
with no success by episode 2000 ends with Phase 1. The simulation is not deterministic, so the first
successes cannot be known in advance.

    python3 supervisor_lote.py TAG SEEDS... -- EXTRA_RUN_LIVE_FLAGS...
    e.g. supervisor_lote.py ten01-so-tensao 1 2 3 4 5 6 7 8 9 -- --tension
"""
import gzip
import json
import os
import subprocess
import sys
import time

SIMULATION = os.path.expanduser('~/Mestrado/Simulation')
HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = sys.argv.index('--')
TAG = sys.argv[1]
SEEDS = [int(a) for a in sys.argv[2:SPLIT]]
FLAGS = sys.argv[SPLIT + 1:]
LOG = os.path.join(HERE, 'supervisor_%s.log' % TAG)
LAST_EPISODE = 1999
POLL_SECONDS = 120


def say(text):
    with open(LOG, 'a') as log:
        log.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), text))


def main():
    phase1_out = open(os.path.join(HERE, '%s_phase1.out' % TAG), 'w')
    phase1 = subprocess.Popen(
        [sys.executable, 'tools/run_live.py', '--condition', 'C4', '--selection', 'ucb:0.1',
         '--curiosity', 'lp', '--seeds'] + [str(s) for s in SEEDS]
        + ['--emax', '2000', '--eref', '0'] + FLAGS + ['--tag', TAG],
        cwd=SIMULATION, stdout=phase1_out, stderr=subprocess.STDOUT)
    batch = None
    while batch is None:
        time.sleep(5)
        with open(phase1_out.name) as f:
            for line in f:
                if line.startswith('batch '):
                    batch = line.split()[1]
        if phase1.poll() is not None and batch is None:
            say('phase 1 ended before naming its batch: see ten01_phase1.out')
            return 1
    say('batch %s, phase 1 pid %d' % (batch, phase1.pid))

    handled, resumes = {}, {}
    while True:
        for seed in SEEDS:
            if seed in handled:
                continue
            run_dir = os.path.join(batch, 's%d' % seed)
            try:
                with open(os.path.join(run_dir, 'run.json')) as f:
                    meta = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                continue
            if 'end' not in meta:
                continue
            with gzip.open(os.path.join(run_dir, 'checkpoint.json.gz'), 'rt') as f:
                checkpoint = json.load(f)
            first = checkpoint.get('firstSuccess')
            if first is None:
                handled[seed] = 'no success by episode %d' % (checkpoint['nextEpisode'] - 1)
                say('seed %d: %s' % (seed, handled[seed]))
                continue
            refinement = LAST_EPISODE - first
            if refinement <= 0:
                handled[seed] = 'first success at %d: nothing to add' % first
                say('seed %d: %s' % (seed, handled[seed]))
                continue
            out = open(os.path.join(HERE, '%s_resume_s%d.out' % (TAG, seed)), 'w')
            resumes[seed] = subprocess.Popen(
                [sys.executable, 'tools/run_live.py', '--resume', batch, '--seeds', str(seed),
                 '--eref', str(refinement)],
                cwd=SIMULATION, stdout=out, stderr=subprocess.STDOUT)
            handled[seed] = 'first success at %d, resumed with --eref %d' % (first, refinement)
            say('seed %d: %s (pid %d)' % (seed, handled[seed], resumes[seed].pid))
        running = [s for s, p in resumes.items() if p.poll() is None]
        if phase1.poll() is not None and len(handled) == len(SEEDS) and not running:
            break
        time.sleep(POLL_SECONDS)

    for seed, process in sorted(resumes.items()):
        say('seed %d resume exit %s' % (seed, process.returncode))
    say('done: phase 1 exit %s; batch %s' % (phase1.returncode, batch))
    for seed in SEEDS:
        say('  s%d: %s' % (seed, handled.get(seed)))
    return 0


if __name__ == '__main__':
    sys.exit(main())

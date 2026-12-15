"""ENV-01: bring forgetting-only (no D2) and control to episode 2000, every seed, at most 9 sims at once.

A run ends at first_success + eref, so each seed is resumed with eref = 1999 - first_success
(ends exactly at 1999). Seeds with no success yet get emax 2000, eref 999 (may overshoot; the
analysis stops at 1999).

Run from ~/Mestrado/Simulation:  python3 env01_2000.py [--dry-run]
"""
import glob, gzip, json, os, subprocess, sys, time

SIM = os.path.expanduser('~/Mestrado/Simulation')
LOGDIR = os.path.dirname(os.path.abspath(__file__))
SLOTS = 9
TARGET = 2000
FORGET_S123 = 'runs/2026-11-10_2342_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento'
CONTROL = ['runs/2026-11-10_1003_C4_ucb-0.1_lp_env01-controle',
           'runs/2026-11-10_1725_C4_ucb-0.1_lp_env01-controle-s456',
           'runs/2026-11-10_2302_C4_ucb-0.1_lp_env01-controle-s789']
NEW_TAG = 'env01-so-esquecimento-s4-9'
DRY = '--dry-run' in sys.argv


def log(msg):
    line = '%s %s' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg)
    print(line, flush=True)


def checkpoint(batch, seed):
    with gzip.open(os.path.join(SIM, batch, 's%d' % seed, 'checkpoint.json.gz'), 'rt') as f:
        c = json.load(f)
    return c['nextEpisode'], c.get('firstSuccess')


def resume_cmd(batch, seed):
    nxt, first = checkpoint(batch, seed)
    if first is not None and first + 1 + (TARGET - 1 - first) <= nxt:
        return None, nxt, first
    eref = 999 if first is None else TARGET - 1 - first
    if nxt >= TARGET:
        return None, nxt, first
    return (['python3', 'tools/run_live.py', '--resume', batch, '--seeds', str(seed),
             '--emax', str(TARGET), '--eref', str(eref)], nxt, first)


def seeds_of(batch):
    return sorted(int(d[1:]) for d in os.listdir(os.path.join(SIM, batch))
                  if d.startswith('s') and d[1:].isdigit())


queue = []          # (name, slots, cmd or callable producing cmd)
for s in (1, 2, 3):
    queue.append(('forget s%d' % s, 1, (FORGET_S123, s)))
control = [(b, s) for b in CONTROL for s in seeds_of(b)]
control.sort(key=lambda bs: checkpoint(*bs)[0])          # furthest from 2000 first
new_batch = ['python3', 'tools/run_live.py', '--condition', 'C4', '--selection', 'ucb:0.1',
             '--curiosity', 'lp', '--seeds', '4', '5', '6', '7', '8', '9', '--emax', str(TARGET),
             '--eref', '1000', '--forgetting', '0.999,0.001,10', '--tag', NEW_TAG]

if DRY:
    for b, s in [(FORGET_S123, 1), (FORGET_S123, 2), (FORGET_S123, 3)] + control:
        cmd, nxt, first = resume_cmd(b, s)
        print(b[-38:], 's%d' % s, 'at', nxt, 'first', first, '->', cmd and ' '.join(cmd[-4:]))
    print('new:', ' '.join(new_batch))
    sys.exit()

os.chdir(SIM)
running = []        # (name, slots, Popen, on_done)
free = SLOTS
pending = [('forget s%d' % s, (FORGET_S123, s)) for s in (1, 2, 3)] + \
          [('control %s s%d' % (b[-12:], s), (b, s)) for b, s in control]


def start(name, slots, cmd, on_done=None):
    global free
    out = open(os.path.join(LOGDIR, 'env01_2000-%s.log' % name.replace(' ', '_')), 'a')
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT)
    running.append((name, slots, p, on_done))
    free -= slots
    log('start %-28s (%d slot) %s' % (name, slots, ' '.join(cmd[2:])))


def new_batch_done():
    found = sorted(glob.glob('runs/*_%s' % NEW_TAG))
    batch = found[-1]
    for s in seeds_of(batch):
        pending.insert(0, ('forget-new s%d' % s, (batch, s)))
    log('new batch done: %s; its 6 seeds queued to %d' % (batch, TARGET))


start('forget-new s4-9', 6, new_batch, new_batch_done)
while pending or running:
    for item in list(running):
        name, slots, p, on_done = item
        if p.poll() is not None:
            running.remove(item)
            free += slots
            log('done  %-28s exit %s' % (name, p.returncode))
            if on_done:
                on_done()
    while pending and free >= 1:
        name, bs = pending.pop(0)
        cmd, nxt, first = resume_cmd(*bs)
        if cmd is None:
            log('skip  %-28s at %d, first %s' % (name, nxt, first))
            continue
        start(name, 1, cmd)
    time.sleep(30)
log('all done')

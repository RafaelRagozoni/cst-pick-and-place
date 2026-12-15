"""The arithmetic of spec VAL-01 ("As contas"), behind the how-it-works slide of the context value.

Monte Carlo value under today's behaviour: for each tick in the grasp goal, cube not held, hand within
5 cm, the Task (+ Tension) drop from that tick to the episode's end, by gripper state (G2) and the habit
chosen. What V1 would converge to if the behaviour stayed as it is: no discount (D10) and nothing after
the last step (D11), the rule the spec approved.

    python3 slides/mudancas/2026-12-08-val-01/contas.py     # -> contas.json (36 logs, a few minutes)
"""
import os, sys, json, gzip, collections as C, zlib
from multiprocessing import Pool
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
PILOT=os.path.join(HERE, '..', '2026-12-08-met-01-piloto')   # its four TEN-01 strategies
import runlog, comparison_measures as measures
def gstate(g):
    if g['commanded_open']: return 'aberta'
    if g['isHolding']: return 'segurando'
    return 'fechando' if g['width']>0.02 else 'vazio'
def grp(h):
    h=h or '-'
    return 'fechar' if h=='grab_close' else 'abrir' if h=='grab_open' else 'pulso' if h.startswith('move_j5') else 'outra'
def scan(job):
    arm, seed, run = job
    acc=C.defaultdict(lambda:[0,0.0,0.0,0])   # n, task return, tension return, grasps later
    ticks=[]; ep_prev=None; last=None
    def flush(end_task, end_tension, success):
        for (k, task, ten, later_grasp) in ticks:
            a=acc[k]; a[0]+=1; a[1]+=task-end_task; a[2]+=(end_tension if success else 0.0)
    try:
        for r in runlog.records(run+'/log.jsonl.gz'):
            ep=r['episode']
            if ep<1500: continue
            if ep!=ep_prev: ticks=[]; ep_prev=ep; last=None
            if r.get('done'):
                s=r.get('episode_summary',{}); succ=bool(s.get('success'))
                if last is not None: flush(0.0 if succ else last['task'], last.get('tension',0.0), succ)
                ticks=[]; continue
            last=r['drives']
            g=r['obs']['innerSense']['gripper']
            if r.get('goal')=='grasp' and not g['isHolding'] and r['obs']['derived']['eefToCube']<=0.05:
                ticks.append(((gstate(g), grp(r.get('habit_id'))), r['drives']['task'], r['drives'].get('tension',0.0), None))
    except (EOFError, zlib.error, OSError) as e: print(arm, seed, e, file=sys.stderr)
    return arm, {('|'.join(k)):v for k,v in acc.items()}
if __name__=='__main__':
    with Pool(12) as p: out=p.map(scan, measures.seed_runs(measures.read_strategies(PILOT)))
    tot=C.defaultdict(lambda: C.defaultdict(lambda:[0,0.0,0.0]))
    for arm,acc in out:
        for k,v in acc.items():
            t=tot[arm][k]; t[0]+=v[0]; t[1]+=v[1]; t[2]+=v[2]
    json.dump({a:{k:v for k,v in d.items()} for a,d in tot.items()}, open(os.path.join(HERE, 'contas.json'),'w'))
    for arm in ('base','so_esquecimento','so_tensao','os_dois'):
        print('==', arm, '(goal grasp, sem o cubo, mão a <= 5 cm; quanto a Task cai daqui até o fim do episódio; + descarga da tensão)')
        for gs in ('aberta','fechando','vazio'):
            row=[]
            for h in ('fechar','pulso','outra','abrir'):
                n,task,ten=tot[arm].get(gs+'|'+h,[0,0,0])
                if n: row.append('%s %+.3f%s (n=%d)' % (h, task/n, (' +%.3f' % (ten/n)) if ten else '', n))
            print('  %-9s %s' % (gs, ' | '.join(row)))

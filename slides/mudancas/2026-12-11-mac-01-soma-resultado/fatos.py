"""Facts of the sum-rule result deck: the comparison standard (tools/comparison_facts.py, cmp.*) plus the
deck's own slides (soma.*): the predictions said before the two batches against what happened, the
2 x 2 (with and without TEN-01, with and without the sum rule's macros), and the seeds of the two
strategies with macros.

    cd ~/Mestrado/Simulation
    python3 tools/comparison_measures.py slides/mudancas/2026-12-11-mac-01-soma-resultado   # once
    python3 slides/mudancas/2026-12-11-mac-01-soma-resultado/macros.py                     # once
    python3 slides/mudancas/2026-12-11-mac-01-soma-resultado/fatos.py
    python3 tools/comparison_slides.py slides/mudancas/2026-12-11-mac-01-soma-resultado

Reads episodios.json.gz (the standard's rows) and macros.json.gz (macros.py).
"""
import gzip
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import comparison_facts as cf                   # noqa: E402
import slide_facts as sf                        # noqa: E402

DECK = 'slides/mudancas/' + os.path.basename(HERE)
SRC_EP = 'comparison_measures.py → episodios.json.gz, agregado por fatos.py deste deck'
SRC_M = 'macros.py → macros.json.gz (eventos macro do HabitLearner), agregado por fatos.py deste deck'
SAID = 'previsão dita em 10/12, antes das baterias (entrada 70)'
HALF = (1000, 2000)                 # the second half of the run
LAST = (1900, 2000)                 # the last window of 100
SOMA = ['base_soma', 'ten01_soma']
# how a seed falls behind, read on the second half (thresholds of this deck, written on the slide)
LOW_GRASP = 0.5                     # "não pega": fewer than half of the episodes with a grasp
LOW_RELEASE = 0.2                   # "leva e não solta": fewer than 1 in 5 transports end in success
STRONG = 100                        # a seed "acerta" with at least this many tasks in the second half
KIND_KEY = {'acerta': 'acerta', 'não pega': 'nao_pega', 'leva e não solta': 'leva_nao_solta',
            'acerta pouco': 'acerta_pouco'}
STOPPED = 10                        # "parou de acertar": at least this many in the first half, none in the second


def load(name):
    with gzip.open(os.path.join(HERE, name), 'rt', encoding='utf-8') as f:
        return json.load(f)


def rows_in(rows, window):
    lo, hi = window
    return [r for r in rows if lo <= r['ep'] < hi]


def share(part, whole):
    return part / whole if whole else None


def grasped(r):
    return r['stage']['grasp'] is not None


def carried(r):
    return r['stage']['transport'] is not None


def P(key):
    return 'soma.' + key


def pct(v):
    return '–' if v is None else sf.fmt_percent(v)


def main():
    facts = cf.build(HERE)
    arms = cf.strategies_of(HERE)
    episodes = load('episodios.json.gz')['arms']
    macros = load('macros.json.gz')
    rows = {a: {s: [r for r in d['episodes'] if r['ep'] < cf.N_EPISODES] for s, d in episodes[a].items()}
            for a, _, _, _ in arms}
    pooled = {a: [r for s in rows[a].values() for r in s] for a in rows}

    facts.add(P('meia'), list(HALF), sf.fmt_number_range(HALF[0], HALF[1] - 1), 'fatos.py: HALF')
    facts.add(P('ultimos'), list(LAST), sf.fmt_number_range(LAST[0], LAST[1] - 1), 'fatos.py: LAST')
    facts.add(P('forte'), STRONG, sf.fmt_number(STRONG), 'fatos.py: STRONG')
    facts.add(P('parou_min'), STOPPED, sf.fmt_number(STOPPED), 'fatos.py: STOPPED')
    facts.add_manual(P('teto'), '100', 'agent Config.java: maxActiveMacros = 100 (MAC-01 D10), o teto de macros ativos', valor=100)
    facts.add(P('pouca_pegada'), LOW_GRASP, sf.fmt_percent(LOW_GRASP), 'fatos.py: LOW_GRASP')
    facts.add(P('pouco_solta'), LOW_RELEASE, sf.fmt_percent(LOW_RELEASE), 'fatos.py: LOW_RELEASE')

    # --- the predictions, said on 10/12 before the batches ------------------------------------
    facts.add_manual(P('prev_pegada'), '90 a cada 100', SAID + ': "as pegadas sobem para perto de 90 a cada 100"')
    facts.add_manual(P('prev_novembro'), '19% / 0 / 0 nas seeds 1, 2 e 3', 'entrada 51: sucesso nos últimos 100 episódios da '
                     'base + soma, seeds 1–3, exploratória de 06/11 (500 episódios)')
    for a, _, _, _ in arms:
        half = rows_in(pooled[a], HALF)
        g = share(sum(grasped(r) for r in half), len(half))
        facts.add(P('pegada_meia.' + a), g, pct(g), SRC_EP + ': episódios com pegada / episódios, eps. 1000–1999, 9 seeds')
        failed = [r for r in half if not r['success']]
        after = share(sum(carried(r) for r in failed), len(failed))
        facts.add(P('falha_depois.' + a), after, pct(after), SRC_EP + ': episódios sem sucesso que chegaram a '
                  'transportar / episódios sem sucesso, eps. 1000–1999')
        moved = [r for r in half if carried(r)]
        conv = share(sum(r['success'] for r in moved), len(moved))
        facts.add(P('solta.' + a), conv, pct(conv), SRC_EP + ': episódios com transporte e sucesso / '
                  'episódios com transporte, eps. 1000–1999')
        per_seed_g = [share(sum(grasped(r) for r in rows_in(s, HALF)), len(rows_in(s, HALF))) for s in rows[a].values()]
        med = statistics.median([v for v in per_seed_g if v is not None])
        facts.add(P('pegada_meia_mediana.' + a), med, pct(med), SRC_EP + ': mediana das seeds, episódios com pegada, eps. 1000–1999')
        print('%-11s pegada 2ª metade %s (mediana %s) | falhas que transportaram %s | transporte→sucesso %s' % (
            a, pct(g), pct(med), pct(after), pct(conv)))

    # --- the 2 x 2 ------------------------------------------------------------------------------
    for a, _, _, _ in arms:
        tasks = {s: sum(r['success'] for r in seed_rows) for s, seed_rows in rows[a].items()}
        total = sum(tasks.values())
        facts.add(P('tarefas.' + a), total, sf.fmt_number(total), SRC_EP + ': tarefas completas, eps. 0–1999, 9 seeds')
        med = statistics.median(tasks.values())
        facts.add(P('mediana.' + a), med, sf.fmt_number(med), SRC_EP + ': mediana das seeds, tarefas completas, eps. 0–1999')
        some = sum(v > 0 for v in tasks.values())
        facts.add(P('com_sucesso.' + a), some, sf.fmt_number(some), SRC_EP + ': seeds com ao menos uma tarefa completa')
        second = {s: sum(r['success'] for r in rows_in(seed_rows, HALF)) for s, seed_rows in rows[a].items()}
        strong = sorted((s for s, v in second.items() if v >= STRONG), key=int)
        facts.add(P('fortes.' + a), len(strong), sf.fmt_number(len(strong)), SRC_EP + ': seeds com ao menos %d tarefas nos eps. 1000–1999' % STRONG)
        first = {s: sum(r['success'] for r in seed_rows if r['ep'] < HALF[0]) for s, seed_rows in rows[a].items()}
        stopped = sorted((s for s in tasks if first[s] >= STOPPED and second[s] == 0), key=int)
        facts.add(P('pararam.' + a), stopped, ', '.join('s' + s for s in stopped) if stopped else 'nenhuma',
                  SRC_EP + ': seeds com ao menos %d tarefas nos eps. 0–999 e nenhuma nos eps. 1000–1999' % STOPPED)
        facts.add(P('pararam_n.' + a), len(stopped), sf.fmt_number(len(stopped)), SRC_EP + ': quantas são')
        part = share(sum(tasks[s] for s in strong), total)
        facts.add(P('fortes_parte.' + a), part, pct(part), SRC_EP + ': tarefas, eps. 0–1999, das seeds que acertam na 2ª metade / todas')
        last = sum(r['success'] for r in rows_in(pooled[a], LAST))
        facts.add(P('ultimos.' + a), last, sf.fmt_number(last), SRC_EP + ': tarefas completas nos eps. 1900–1999, 9 seeds')
        steps = [r['steps'] for r in rows_in(pooled[a], HALF) if r['success']]
        med_steps = statistics.median(steps) if steps else None
        facts.add(P('passos.' + a), med_steps, '–' if med_steps is None else sf.fmt_number(med_steps),
                  SRC_EP + ': mediana dos passos de um episódio com a tarefa completa, eps. 1000–1999, 9 seeds juntas')
        best = max(tasks.values())
        facts.add(P('melhor.' + a), best, sf.fmt_number(best), SRC_EP + ': a seed com mais tarefas, eps. 0–1999')
        best_last = max(sum(r['success'] for r in rows_in(s, LAST)) for s in rows[a].values())
        facts.add(P('melhor_ultimos.' + a), best_last, sf.fmt_number(best_last),
                  SRC_EP + ': a seed com mais tarefas nos eps. 1900–1999 (de 100)')
        print('%-11s tarefas %5d mediana %5s com sucesso %d fortes %d (%s) últimos 100 %d melhor %d (%d nos últimos 100)' % (
            a, total, sf.fmt_number(med), some, len(strong), pct(part), last, best, best_last))
    for key, a, b in (('ganho_soma_base', 'base_soma', 'base'), ('ganho_soma_ten01', 'ten01_soma', 'ten01')):
        ratio = facts.facts[P('tarefas.' + a)]['valor'] / facts.facts[P('tarefas.' + b)]['valor']
        facts.add(P(key), ratio, sf.fmt_number(ratio, 1) + '×', SRC_EP + ': tarefas completas de %s / de %s' % (a, b))

    # --- the seeds of the two strategies with macros -----------------------------------------
    for a in SOMA:
        kinds = {}
        for s, seed_rows in rows[a].items():
            half = rows_in(seed_rows, HALF)
            g = share(sum(grasped(r) for r in half), len(half))
            t = share(sum(carried(r) for r in half), len(half))
            moved = [r for r in half if carried(r)]
            conv = share(sum(r['success'] for r in moved), len(moved))
            tasks = sum(r['success'] for r in seed_rows)
            tasks_half = sum(r['success'] for r in half)
            facts.add(P('seed.tarefas_meia.%s.%s' % (a, s)), tasks_half, sf.fmt_number(tasks_half), SRC_EP + ': tarefas completas, eps. 1000–1999')
            if tasks_half >= STRONG:
                kind = 'acerta'
            elif g is not None and g < LOW_GRASP:
                kind = 'não pega'
            elif conv is None or conv < LOW_RELEASE:
                kind = 'leva e não solta'
            else:
                kind = 'acerta pouco'
            kinds[s] = kind
            facts.add(P('seed.pegada.%s.%s' % (a, s)), g, pct(g), SRC_EP + ': episódios com pegada, eps. 1000–1999')
            facts.add(P('seed.transporte.%s.%s' % (a, s)), t, pct(t), SRC_EP + ': episódios com transporte, eps. 1000–1999')
            facts.add(P('seed.solta.%s.%s' % (a, s)), conv, pct(conv), SRC_EP + ': transportes que terminam em sucesso, eps. 1000–1999')
            facts.add(P('seed.tipo.%s.%s' % (a, s)), kind, kind, 'fatos.py: STRONG, LOW_GRASP, LOW_RELEASE, nesta ordem')
            m = macros[a][s]
            facts.add(P('seed.criados.%s.%s' % (a, s)), m['created'], sf.fmt_number(m['created']), SRC_M + ': eventos created')
            full = m['first_refused']
            facts.add(P('seed.teto.%s.%s' % (a, s)), full, 'não encheu' if full is None else sf.fmt_number(full),
                      SRC_M + ': episódio da 1ª recusa por teto (100 macros ativos)')
            eps = [v for e, v in m['episodes'].items() if HALF[0] <= int(e) < HALF[1]]
            in_macro = share(sum(v[1] for v in eps), sum(v[0] for v in eps))
            facts.add(P('seed.em_macro.%s.%s' % (a, s)), in_macro, pct(in_macro),
                      SRC_M + ': passos dentro de um macro / passos, eps. 1000–1999')
            print('%-11s s%s tarefas %4d pegada %s transporte %s solta %s macros %3d teto %s em macro %s -> %s' % (
                a, s, tasks, pct(g), pct(t), pct(conv), m['created'], full, pct(in_macro), kind))
        for kind in ('acerta', 'não pega', 'leva e não solta', 'acerta pouco'):
            who = sorted((s for s, k in kinds.items() if k == kind), key=int)
            slug = KIND_KEY[kind]
            facts.add(P('tipo.%s.%s' % (a, slug)), who,
                      ', '.join('s' + s for s in who) if who else 'nenhuma', 'fatos.py: a classificação das seeds')
            facts.add(P('tipo_n.%s.%s' % (a, slug)), len(who), sf.fmt_number(len(who)),
                      'fatos.py: a classificação das seeds')
        fulls = [macros[a][s]['first_refused'] for s in macros[a]]
        n_full = sum(f is not None for f in fulls)
        facts.add(P('teto_cheio.' + a), n_full, sf.fmt_number(n_full), SRC_M + ': seeds em que o teto encheu')
        filled = sorted(f for f in fulls if f is not None)
        if filled:
            facts.add(P('teto_mediana.' + a), statistics.median(filled), sf.fmt_number(statistics.median(filled)),
                      SRC_M + ': mediana do episódio em que o teto encheu, entre as seeds em que encheu')

    cf.write_facts(HERE, facts, 'python3 %s/fatos.py' % DECK)


if __name__ == '__main__':
    main()

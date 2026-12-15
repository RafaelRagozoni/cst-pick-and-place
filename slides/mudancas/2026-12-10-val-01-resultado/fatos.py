"""Facts of the VAL-01 result deck: the comparison standard (tools/comparison_facts.py, cmp.*) plus the
deck's own slides (val.*): the predictions of spec VAL-01 against what happened, the gripper on
arrival at the cube, and the seeds that went up or down with the gripper in the credit.

    cd ~/Mestrado/Simulation
    python3 tools/comparison_measures.py slides/mudancas/2026-12-10-val-01-resultado   # once
    python3 slides/mudancas/2026-12-10-val-01-resultado/garra.py                       # once
    python3 slides/mudancas/2026-12-10-val-01-resultado/fatos.py
    python3 tools/comparison_slides.py slides/mudancas/2026-12-10-val-01-resultado

Reads episodios.json.gz (the standard's rows) and garra.json.gz (garra.py: the gripper around the
cube); draws graficos/val_*.svg for the deck's own slides.
"""
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import comparison_facts as cf                   # noqa: E402
import slide_facts as sf                        # noqa: E402

DECK = 'slides/mudancas/' + os.path.basename(HERE)
SPEC = 'spec VAL-01 (vault Rafael/Specs), Testing (previsões)'
E65 = 'code_notes entrada 65'
SRC_EP = 'comparison_measures.py → episodios.json.gz, agregado por fatos.py deste deck'
SRC_G = 'garra.py → garra.json.gz, agregado por fatos.py deste deck'
LATE = (1500, 2000)                 # entry 65's window: the end of the run
HALF = (1000, 2000)                 # the prediction: "in the second half of the run"
NEW = ['garra_credito', 'garra_credito_novidade']
GROUP_NAME = {'wrist': 'girar o pulso', 'close': 'fechar', 'open': 'abrir', 'other': 'mover outra junta'}


def load(name):
    with gzip.open(os.path.join(HERE, name), 'rt', encoding='utf-8') as f:
        return json.load(f)


def rows_in(seeds, window):
    lo, hi = window
    return [r for rows in seeds.values() for r in rows if lo <= r['ep'] < hi]


def share(part, whole):
    return part / whole if whole else None


def per_window(seeds, numerator, denominator):
    """A pooled ratio per window of 100 episodes, over the nine seeds: sum(numerator) /
    sum(denominator); None where the denominator is 0."""
    out = []
    for w in range(cf.N_WINDOWS):
        rows = rows_in(seeds, (w * cf.WINDOW, (w + 1) * cf.WINDOW))
        den = sum(denominator(r) for r in rows)
        out.append(sum(numerator(r) for r in rows) / den if den else None)
    return out


def main():
    facts = cf.build(HERE)
    arms = cf.strategies_of(HERE)
    charts = os.path.join(HERE, cf.CHARTS_FOLDER)
    episodes = load('episodios.json.gz')['arms']
    gripper = load('garra.json.gz')
    rows_ep = {a: {s: d['episodes'] for s, d in episodes[a].items()} for a, _, _, _ in arms}

    # --- the predictions, written before running (spec VAL-01, slide 6 of its deck) -----------
    facts.add_manual('val.pegada_hoje', '29–44%', E65 + ': episódios com pegada, por estratégia, '
                     'eps. 0–1999, nas quatro do TEN-01')
    facts.add_manual('val.pulso_hoje', '77–84%', E65 + ', item 4: ticks de giro do pulso no goal grasp, '
                     'entre chegar e pegar, nos episódios que chegam e não pegam, eps. 1500–1999')
    facts.add(P('meia'), list(HALF), sf.fmt_number_range(HALF[0], HALF[1] - 1), 'fatos.py: HALF')
    facts.add(P('inicio'), [0, 999], sf.fmt_number_range(0, 999), 'fatos.py: a primeira metade da corrida')
    facts.add(P('fim'), list(LATE), sf.fmt_number_range(LATE[0], LATE[1] - 1), 'fatos.py: LATE')
    for a, _, _, _ in arms:
        half = rows_in(rows_ep[a], HALF)
        grasp = share(sum(r['stage']['grasp'] is not None for r in half), len(half))
        facts.add(P('pegada_meia.' + a), grasp, sf.fmt_percent(grasp), SRC_EP + ': episódios com pegada / episódios, eps. 1000–1999')
        whole = rows_in(rows_ep[a], (0, cf.N_EPISODES))
        grasp_all = share(sum(r['stage']['grasp'] is not None for r in whole), len(whole))
        facts.add(P('pegada.' + a), grasp_all, sf.fmt_percent(grasp_all), SRC_EP + ': episódios com pegada / episódios, eps. 0–1999')
        tasks = sum(r['success'] for r in whole)
        facts.add(P('tarefas.' + a), tasks, sf.fmt_number(tasks), SRC_EP + ': tarefas completas, eps. 0–1999, 9 seeds')
        tasks_half = sum(r['success'] for r in half)
        facts.add(P('tarefas_meia.' + a), tasks_half, sf.fmt_number(tasks_half), SRC_EP + ': tarefas completas, eps. 1000–1999, 9 seeds')
        late = rows_in(gripper[a], LATE)
        failed = [r for r in late if r['reach'] and not r['grasp']]
        ticks = sum(sum(r['window'].values()) for r in failed)
        wrist = share(sum(r['window']['wrist'] for r in failed), ticks)
        facts.add(P('pulso.' + a), wrist, sf.fmt_percent(wrist), SRC_G + ': ' + facts_note_wrist())
        near = {g: sum(r['open_near'][g] for r in late) for g in GROUP_NAME}
        total = sum(near.values())
        top = max(near, key=lambda g: near[g])
        facts.add(P('escolha.' + a), top, GROUP_NAME[top], SRC_G + ': escolha mais comum no goal grasp, '
                  'sem o cubo, mão a ≤ 5 cm, garra aberta, eps. 1500–1999')
        facts.add(P('escolha_pct.' + a), share(near[top], total), sf.fmt_percent(share(near[top], total)),
                  SRC_G + ': a fração dessa escolha')
        facts.add(P('fechar_pct.' + a), share(near['close'], total), sf.fmt_percent(share(near['close'], total)),
                  SRC_G + ': a fração de fechar nas mesmas escolhas')
        print('%-24s pegada %s (meia %s) tarefas %d/%d pulso %s escolha %s %s fechar %s' % (
            a, sf.fmt_percent(grasp_all), sf.fmt_percent(grasp), tasks, tasks_half, sf.fmt_percent(wrist),
            GROUP_NAME[top], sf.fmt_percent(share(near[top], total)), sf.fmt_percent(share(near['close'], total))))

    gain = facts.facts[P('tarefas.garra_credito')]['valor'] / facts.facts[P('tarefas.os_dois')]['valor'] - 1
    facts.add(P('ganho'), gain, sf.fmt_percent(gain), SRC_EP + ': tarefas completas da garra no crédito / '
              'as do "os dois" − 1, eps. 0–1999')

    # --- the gripper on arrival: three panels per window ------------------------------------
    panels = {
        'val_aberta': (lambda r: r['open_entries'], lambda r: r['entries'], 100, 0),
        'val_longe': (lambda r: r['closes_far'], lambda _: 1, None, 1),
        'val_pega': (lambda r: r['grasp'], lambda r: r['reach'], 100, 0),
    }
    for key, (num, den, scale, decimals) in panels.items():
        lines, top = [], 0
        for a, _, colour, _ in arms:
            values = per_window(gripper[a], num, den)
            if scale:
                values = [None if v is None else scale * v for v in values]
            lines.append(dict(arm=a, sub='all', colour=colour, values=values))
            top = max([top] + [v for v in values if v is not None])
            last = values[-1]
            facts.add(P('%s.ultima.%s' % (key, a)), last, sf.fmt_number(last, decimals) + ('%' if scale else ''),
                      SRC_G + ': a última janela (eps. 1900–1999)')
        top = 100 if scale else cf.nice_top(top)
        cf.write(charts, key, cf.svg_panel(lines, top, 200, decimals))

    # --- the seeds that went up or down with the gripper in the credit -----------------------
    for a in ('os_dois', 'garra_credito'):
        drops = sum(r['drops'] for r in rows_in(rows_ep[a], (0, cf.N_EPISODES)))
        recover = sum(r['drops_recover'] for r in rows_in(rows_ep[a], (0, cf.N_EPISODES)))
        facts.add(P('quedas_recover.' + a), share(recover, drops), sf.fmt_percent(share(recover, drops)),
                  SRC_EP + ': quedas com o goal em recover / quedas, eps. 0–1999')
        for seed, rows in rows_ep[a].items():
            first = [r for r in rows if r['ep'] < 1000]
            grasped = sum(r['stage']['grasp'] is not None for r in rows if r['ep'] < cf.N_EPISODES)
            drops_seed = sum(r['drops'] for r in rows if r['ep'] < cf.N_EPISODES)
            per = share(drops_seed, grasped)
            facts.add(P('quedas_pegada.%s.%s' % (a, seed)), per, sf.fmt_number(per, 2),
                      SRC_EP + ': quedas por episódio com pegada, eps. 0–1999')
            carried = sum(r['stage']['transport'] is not None for r in first)
            facts.add(P('transp_ini.%s.%s' % (a, seed)), carried, sf.fmt_number(carried),
                      SRC_EP + ': episódios com transporte, eps. 0–999')
    for a, _, _, _ in arms:
        values = facts.facts
        print(a, 'aberta', [values['val.val_aberta.ultima.' + a]['texto']],
              'longe', values['val.val_longe.ultima.' + a]['texto'], 'pega', values['val.val_pega.ultima.' + a]['texto'])

    cf.write_facts(HERE, facts, 'python3 %s/fatos.py' % DECK)


def P(key):
    return 'val.' + key


def facts_note_wrist():
    return ('ticks de giro do pulso (move_j5*) / ticks no goal grasp, entre chegar e pegar, nos '
            'episódios que chegam e não pegam, eps. 1500–1999 (a medida da entrada 65)')


if __name__ == '__main__':
    main()

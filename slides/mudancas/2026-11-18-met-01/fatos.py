"""Facts of the metrics deck (MET-01, before its spec): candidate metrics to compare every change the
same way, what each one shows, and what it lets slip, each on real runs.

    python3 slides/mudancas/2026-11-18-met-01/fatos.py       # -> fatos.json beside this file

Every number comes from data already measured for the TEN-01 slides (code_notes entries 61 and 62):

  resultado.json          ../2026-11-16-ten-01/resultado.py: "both" (forgetting + tension) and its twin
                          (forgetting only), seeds 1-9, per window of 500 and in 1000-1999
  lote2/resultado_lote2.json
                          the same measures for "tension only", the base (neither) and the rerun of
                          "both" seeds 5 and 9
  cara.json, lote2/cara_repete.json
                          what seeds 5 and 9 of "both" do with the cube in hand (let-gos in recover)
  lote2/armadilha_9.json  share of the transport steps with Effort >= 1, every seed of the four arms
  bench/ledger.csv        the official track (BAS-01)

and from each seed's agent.out (episode, steps, success), read here: the steps of the successful
episodes in 1000-1999. What the specs ruled (windows, rules, number of conditions) is typed by hand,
marked manual, citing where.
"""
import csv
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, '..', '..', '..', 'tools')
sys.path.insert(0, TOOLS)
import bench                                    # noqa: E402
import slide_facts as sf                        # noqa: E402

TEN = os.path.join(HERE, '..', '2026-11-16-ten-01')
RESULT = os.path.join(TEN, 'resultado.json')
RESULT2 = os.path.join(TEN, 'lote2', 'resultado_lote2.json')
FACE = os.path.join(TEN, 'cara.json')
FACE2 = os.path.join(TEN, 'lote2', 'cara_repete.json')
TRAP = os.path.join(TEN, 'lote2', 'armadilha_9.json')
E61, E62 = 'code_notes entrada 61', 'code_notes entrada 62'
BAS, ENV, TENS = 'spec BAS-01 (vault Rafael/Specs)', 'spec ENV-01 (vault Rafael/Specs)', 'spec TEN-01 (vault Rafael/Specs)'
SEEDS = [str(s) for s in range(1, 10)]
WINDOW = '1000-1999'
BLOCKS = ['0-499', '500-999', '1000-1499', '1500-1999']
LINE = re.compile(r'^\s+(?:bootstrap|refinement)\s+ep (\d+)\s+steps\s+(\d+)\s+success (true|false)')
OK, NO = '✓', '✗'
GREAT = 10                                      # a seed "learned" with at least this many successes
ENV_WINDOW = (500, 999)                         # spec ENV-01, D7
EPISODE_LIMIT = 500                             # run_live.py's step limit (agent.out: no episode above it)

MANUAL = [
    ('met.n_seeds', '9', TENS + ', Testing (seeds 1–9)'),
    ('met.m2_ultimos', '100', BAS + ', Métricas do boletim: M2 final = os últimos 100 episódios da Fase 2'),
    ('met.env_janela', '500–999', ENV + ', D7: as três condições lidas nos eps. 500–999 (depois, D12: 500–1999)'),
    ('met.env_conds', '3', ENV + ', Testing: três condições'),
    ('met.ten_conds', '4', TENS + ', Testing e D8: quatro condições'),
    ('met.n_eps', '2000', TENS + ', Testing (até o ep. 2000)'),
    ('met.grande', str(GREAT), 'escolha deste deck: uma seed "aprendeu" com 10 sucessos ou mais em 1000 episódios'),
    ('met.armadilha_limiar', '1', 'armadilha_9.py (lote2 da TEN-01): passos de transporte com Effort >= 1.0'),
    ('met.lim_passos', str(EPISODE_LIMIT), 'run_live.py: limite de passos por episódio (nenhum episódio do agent.out passa de 500)'),
]


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def pct_height(value, top):
    """A bar's CSS height: a decimal point, never a comma (GUIA, armadilhas)."""
    return '%.1f%%' % (100.0 * value / top if top else 0)


def window(arm, seed, key='successes', win=WINDOW):
    return arm[seed]['windows'][win].get(key)


def iqm(values):
    """Interquartile mean as rliable computes it (scipy.stats.trim_mean, 25% cut at each end)."""
    xs = sorted(values)
    cut = int(0.25 * len(xs))
    middle = xs[cut:len(xs) - cut]
    return sum(middle) / len(middle)


def p_improve(new, old):
    """rliable's probability of improvement for one task: P(a seed of `new` beats a seed of `old`),
    ties counting half."""
    wins = sum((x > y) + 0.5 * (x == y) for x in new for y in old)
    return wins / (len(new) * len(old))


def success_steps(batch, seed):
    """Steps of each successful episode in 1000-1999, from agent.out."""
    steps = []
    with open(os.path.join(sf.RUNS, os.path.basename(batch), 's' + seed, 'agent.out')) as f:
        for line in f:
            m = LINE.match(line)
            if m and 1000 <= int(m.group(1)) <= 1999 and m.group(3) == 'true':
                steps.append(int(m.group(2)))
    return steps


def problem_facts(facts):
    with open(bench.LEDGER, encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    facts.add('met.ledger_linhas', len(rows), str(len(rows)), 'bench/ledger.csv: baterias de protocolo')
    _, m, d = rows[-1]['date'].split('-')
    facts.add('met.ledger_ultima', rows[-1]['date'], '%s/%s' % (d, m), 'bench/ledger.csv: a última linha')
    r = load(RESULT)
    a, b = (int(x) for x in r['read'].split('-'))
    facts.add('met.janela', r['read'], '%d–%d' % (a, b), 'resultado.json (TEN-01, D8): a janela lida')
    facts.add('met.janela_ini', a, str(a), 'resultado.json: início da janela')
    facts.add('met.janela_tam', b - a + 1, sf.fmt_number(b - a + 1), 'resultado.json: tamanho da janela')
    for key, (lo, hi), src in (('ten', (a, b), 'resultado.json'), ('env', ENV_WINDOW, ENV + ', D7')):
        facts.add('met.x_jan_' + key, lo, '%.1f%%' % (100.0 * lo / 2000), src + ': início da janela no eixo 0–2000')
        facts.add('met.w_jan_' + key, hi - lo + 1, '%.1f%%' % (100.0 * (hi - lo + 1) / 2000), src + ': largura da janela')


def rerun_facts(facts):
    """Seed 9 (and 5) of "both", run twice with the same code: the TEN-01 condition 3 verdict."""
    r, r2 = load(RESULT), load(RESULT2)
    first, again, twin = r['arms']['os_dois'], r2['arms']['os_dois_repete'], r['arms']['so_esquecimento']
    lim_reach = max(window(twin, s, 'reach') for s in SEEDS)
    lim_tr = min(window(twin, s, 'transports') for s in SEEDS)
    facts.add('met.lim_reach', lim_reach, sf.fmt_number(lim_reach), 'resultado.json: a pior seed do gêmeo (reach)')
    facts.add('met.lim_tr', lim_tr, sf.fmt_number(lim_tr, 1), 'resultado.json: a pior seed do gêmeo (transportes)')
    for tag, arm in (('1', first), ('2', again)):
        reach, tr, suc = window(arm, '9', 'reach'), window(arm, '9', 'transports'), window(arm, '9')
        facts.add('met.s9_reach_' + tag, reach, sf.fmt_number(reach), 'reach ticks, s9 dos dois, eps. 1000–1999')
        facts.add('met.s9_tr_' + tag, tr, sf.fmt_number(tr, 1), 'transportes a cada 100, s9 dos dois')
        facts.add('met.s9_suc_' + tag, suc, sf.fmt_number(suc), 'sucessos, s9 dos dois, eps. 1000–1999')
        passed = reach <= lim_reach and tr >= lim_tr
        facts.add('met.s9_marca_' + tag, passed, OK if passed else NO, 'condição 3 da TEN-01 na s9')
        facts.add('met.s9_cls_' + tag, passed, 'ok' if passed else 'no', 'classe CSS da marca')
        facts.add('met.s9_reach_cls_' + tag, reach <= lim_reach, 'ok' if reach <= lim_reach else 'no', 'classe CSS')
        facts.add('met.s9_tr_cls_' + tag, tr >= lim_tr, 'ok' if tr >= lim_tr else 'no', 'classe CSS')
        facts.add('met.s5_suc_' + tag, window(arm, '5'), sf.fmt_number(window(arm, '5')), 'sucessos, s5 dos dois')
    ratio = window(again, '9') / window(first, '9')
    facts.add('met.s9_razao', ratio, sf.fmt_number(ratio, 1) + '×', 'sucessos da s9: de novo / 1ª vez')
    rec1 = load(FACE)['arms']['os_dois']['5']['recover_letgo_events']
    rec2 = load(FACE2)['arms']['os_dois_repete']['5']['recover_letgo_events']
    facts.add('met.s5_rec_1', rec1, sf.fmt_number(rec1), 'cara.json: s5 dos dois larga o cubo no recover')
    facts.add('met.s5_rec_2', rec2, sf.fmt_number(rec2), 'cara_repete.json: o mesmo, na repetição')
    drops = window(first, '5', 'drops')
    facts.add('met.s5_quedas_1', drops, sf.fmt_number(drops), 'resultado.json: quedas no transporte (condição 2), s5 dos dois')
    top = max(drops, rec1)
    facts.add('met.w_s5_quedas', drops, pct_height(drops, top), 'largura da barra')
    facts.add('met.w_s5_rec', rec1, pct_height(rec1, top), 'largura da barra')


def success_facts(facts):
    r, r2 = load(RESULT), load(RESULT2)
    arms = {'osd': r['arms']['os_dois'], 'esq': r['arms']['so_esquecimento'],
            'ten': r2['arms']['so_tensao'], 'base': r2['arms']['base']}
    per = {k: [window(a, s) for s in SEEDS] for k, a in arms.items()}
    src = 'resultado.json / resultado_lote2.json (agent.out: episódios com sucesso, eps. 1000–1999)'
    top = max(sum(v) for v in per.values())
    for k, v in per.items():
        facts.add('met.soma_' + k, sum(v), sf.fmt_number(sum(v)), src)
        facts.add('met.h_soma_' + k, sum(v), pct_height(sum(v), top), 'altura da barra')
    s45 = per['ten'][3] + per['ten'][4]
    facts.add('met.s45_ten', s45, sf.fmt_number(s45), src + ': s4 + s5 do só tensão')
    facts.add('met.s45_pct', s45 / sum(per['ten']), sf.fmt_percent(s45 / sum(per['ten'])), 'parte do total do só tensão')
    ratio = sum(per['ten']) / sum(per['base'])
    facts.add('met.ten_razao', ratio, sf.fmt_number(ratio, 1) + '×', 'soma do só tensão / soma da base')
    # per seed, tension only against the base
    top = max(per['ten'] + per['base'])
    for i, s in enumerate(SEEDS):
        for k in ('ten', 'base'):
            facts.add('met.suc_%s_s%s' % (k, s), per[k][i], sf.fmt_number(per[k][i]), src)
            facts.add('met.h_suc_%s_s%s' % (k, s), per[k][i], pct_height(per[k][i], top), 'altura da barra')
    # each summary of the same seeds
    for new, old in (('ten', 'base'), ('osd', 'esq')):
        for k in (new, old):
            med, mean_mid = statistics.median(per[k]), iqm(per[k])
            facts.add('met.med_' + k, med, sf.fmt_number(med), 'mediana das 9 seeds')
            facts.add('met.iqm_' + k, mean_mid, sf.fmt_number(mean_mid, 1), 'IQM das 9 seeds (média das 5 do meio)')
            big = sum(x >= GREAT for x in per[k])
            facts.add('met.grandes_' + k, big, str(big), 'seeds com %d sucessos ou mais' % GREAT)
        p = p_improve(per[new], per[old])
        if new == 'ten':
            cut = int(0.25 * len(SEEDS))
            facts.add('met.iqm_corta', cut, str(cut), 'trim_mean 25%: seeds cortadas em cada ponta')
            facts.add('met.iqm_meio', len(SEEDS) - 2 * cut, str(len(SEEDS) - 2 * cut), 'seeds que ficam no meio')
        facts.add('met.pmelhora_' + new, p, sf.fmt_percent(p), 'probabilidade de melhora (rliable): %s × %s' % (new, old))


def first_success_facts(facts):
    """First success, tension only against the base: the same rule until then (every tension credit is 0)."""
    arms = load(RESULT2)['arms']
    cap = 2000
    gaps = []
    for s in SEEDS:
        for k, arm in (('ten', arms['so_tensao']), ('base', arms['base'])):
            fs = arm[s]['firstSuccess']
            facts.add('met.fs_%s_s%s' % (k, s), fs, 'nunca' if fs is None else sf.fmt_number(fs),
                      'resultado_lote2.json: 1º sucesso (episódio)')
            x = 100.0 if fs is None else 100.0 * fs / cap
            facts.add('met.x_fs_%s_s%s' % (k, s), x, '%.1f%%' % x, 'posição no eixo (0–2000; nunca = 2000)')
        a, b = arms['so_tensao'][s]['firstSuccess'], arms['base'][s]['firstSuccess']
        xa = cap if a is None else a
        xb = cap if b is None else b
        facts.add('met.l_fs_s' + s, min(xa, xb), '%.1f%%' % (100.0 * min(xa, xb) / cap), 'início do segmento')
        facts.add('met.w_fs_s' + s, abs(xa - xb), '%.1f%%' % (100.0 * abs(xa - xb) / cap), 'largura do segmento')
        if a is not None and b is not None:
            gaps.append(abs(a - b))
    never_ten = sum(arms['so_tensao'][s]['firstSuccess'] is None for s in SEEDS)
    never_base = sum(arms['base'][s]['firstSuccess'] is None for s in SEEDS)
    facts.add('met.fs_nunca_ten', never_ten, str(never_ten), 'seeds sem sucesso em 2000 eps, só tensão')
    facts.add('met.fs_nunca_base', never_base, str(never_base), 'seeds sem sucesso em 2000 eps, base')
    med = statistics.median(gaps)
    facts.add('met.fs_gap_med', med, sf.fmt_number(med), 'mediana da distância entre os dois 1os sucessos, seeds com os dois')
    facts.add('met.fs_gap_max', max(gaps), sf.fmt_number(max(gaps)), 'a maior distância')
    facts.add('met.fs_eixo_meio', cap // 2, sf.fmt_number(cap // 2), 'eixo')
    facts.add('met.fs_eixo_fim', cap, sf.fmt_number(cap), 'eixo')
    # the fixed window gives a late seed less of Phase 2
    t9, b9 = arms['so_tensao']['9']['firstSuccess'], arms['base']['9']['firstSuccess']
    facts.add('met.s9_ten_fs', t9, sf.fmt_number(t9), 'resultado_lote2.json: 1º sucesso da s9, só tensão')
    facts.add('met.s9_base_fs', b9, sf.fmt_number(b9), 'resultado_lote2.json: 1º sucesso da s9, base')
    in_window = 1999 - t9
    facts.add('met.s9_ten_fase2', in_window, sf.fmt_number(in_window), 'episódios da janela depois do 1º sucesso (1999 − 1º sucesso)')


def curve_facts(facts):
    r = load(RESULT)
    sums = {k: [sum(window(r['arms'][arm], s, 'successes', b) for s in SEEDS) for b in BLOCKS]
            for k, arm in (('osd', 'os_dois'), ('esq', 'so_esquecimento'))}
    top = max(max(v) for v in sums.values())
    for k, v in sums.items():
        for i, x in enumerate(v):
            facts.add('met.bloco_%s_%d' % (k, i), x, sf.fmt_number(x), 'resultado.json: sucessos no bloco, soma das seeds')
            facts.add('met.h_bloco_%s_%d' % (k, i), x, pct_height(x, top), 'altura da barra')
    for i, b in enumerate(BLOCKS):
        lo, hi = b.split('-')
        facts.add('met.bloco_eixo_%d' % i, b, '%s–%s' % (lo, hi), 'bloco de 500 episódios')
    lo, hi = (int(x) for x in BLOCKS[0].split('-'))
    facts.add('met.bloco_tam', hi - lo + 1, str(hi - lo + 1), 'tamanho do bloco')
    auc = {k: sum(v) for k, v in sums.items()}
    for k, v in auc.items():
        facts.add('met.area_' + k, v, sf.fmt_number(v), 'sucessos nos eps. 0–1999, soma das seeds (área sob a curva)')


def stage_facts(facts):
    base = load(RESULT2)['arms']['base']
    tr = [window(base, s, 'transports') for s in SEEDS]
    suc = [window(base, s) / 10.0 for s in SEEDS]       # per 100 episodes in a window of 1000
    top = max(tr + suc)
    for i, s in enumerate(SEEDS):
        facts.add('met.base_tr_s' + s, tr[i], sf.fmt_number(tr[i], 1), 'resultado_lote2.json: transportes a cada 100 (macro_report)')
        facts.add('met.h_base_tr_s' + s, tr[i], pct_height(tr[i], top), 'altura da barra')
        facts.add('met.base_suc_s' + s, suc[i], sf.fmt_number(suc[i], 1), 'sucessos a cada 100, eps. 1000–1999')
        facts.add('met.h_base_suc_s' + s, suc[i], pct_height(suc[i], top), 'altura da barra')
    zero = [s for i, s in enumerate(SEEDS) if suc[i] == 0 and tr[i] >= GREAT]
    facts.add('met.base_tr_sem_suc', len(zero), str(len(zero)), 'seeds da base com 10+ transportes a cada 100 e nenhum sucesso')


def error_facts(facts):
    r2 = load(RESULT2)
    base_drops = sum(window(r2['arms']['base'], s, 'drops') for s in SEEDS)
    facts.add('met.base_quedas', base_drops, sf.fmt_number(base_drops), 'resultado_lote2.json: quedas no transporte, base, 9 seeds, eps. 1000–1999')
    base_opens = sum(r2['arms']['base'][s]['windows'][WINDOW].get('opens', 0) for s in SEEDS)
    facts.add('met.base_aberturas', base_opens, sf.fmt_number(base_opens), 'resultado_lote2.json: aberturas no release, base, eps. 1000–1999')


def cost_facts(facts):
    r, r2 = load(RESULT), load(RESULT2)
    batches = {'osd': {s: r['batches']['os_dois'] for s in SEEDS},
               'esq': {s: r['batches']['so_esquecimento'][0 if int(s) <= 3 else 1] for s in SEEDS},
               'ten': {s: r2['batches']['so_tensao'][0] for s in SEEDS},
               'base': {s: r2['batches']['base'][(int(s) - 1) // 3] for s in SEEDS}}
    med = {}
    for k, by_seed in batches.items():
        med[k] = {}
        for s, batch in by_seed.items():
            steps = success_steps(batch, s)
            med[k][s] = statistics.median(steps) if steps else None
    if any(v is not None and v > EPISODE_LIMIT for d in med.values() for v in d.values()):
        raise SystemExit('um episódio passou do limite de passos: confira EPISODE_LIMIT')
    for k in ('osd', 'esq'):
        for s in SEEDS:
            v = med[k][s]
            facts.add('met.passos_%s_s%s' % (k, s), v, sf.fmt_number(v), 'agent.out: mediana de passos dos episódios com sucesso, eps. 1000–1999')
            facts.add('met.h_passos_%s_s%s' % (k, s), v, pct_height(v, EPISODE_LIMIT), 'altura da barra (topo = limite do episódio)')
    sem = sum(med['ten'][s] is None for s in SEEDS)
    facts.add('met.passos_sem_ten', sem, str(sem), 'seeds do só tensão sem nenhum sucesso nos eps. 1000–1999 (sem valor)')
    base_vals = [v for v in med['base'].values() if v is not None]
    facts.add('met.passos_base_faixa', base_vals, sf.fmt_number_range(min(base_vals), max(base_vals)), 'agent.out: seeds da base com sucesso')
    one = [s for s in SEEDS if len(success_steps(batches['base'][s], s)) == 1]
    facts.add('met.passos_base_um', len(one), str(len(one)), 'seeds da base com 1 sucesso só (a mediana é um episódio)')
    # the Effort trap, pooled over the 9 seeds (armadilha_9.json rows: arm, seed, steps, share, early mm/step)
    rows = load(TRAP)
    for k, arm in (('osd', 'os_dois'), ('esq', 'so_esq'), ('ten', 'so_tensao'), ('base', 'base')):
        n = sum(x[2] for x in rows if x[0] == arm)
        trap = sum(x[2] * x[3] for x in rows if x[0] == arm)
        facts.add('met.armadilha_' + k, trap / n, sf.fmt_percent(trap / n), 'armadilha_9.json: passos de transporte com Effort ≥ 1, as 9 seeds juntas')


def mechanism_facts(facts):
    r2 = load(RESULT2)['arms']['so_tensao']
    acted = [s for s in SEEDS if (r2[s].get('open_tension_credit') or 0) > 0]
    facts.add('met.mec_agiu', len(acted), str(len(acted)), 'resultado_lote2.json: seeds do só tensão com crédito de tensão > 0 no abrir (condição 4)')
    facts.add('met.mec_agiu_seeds', acted, ' e '.join('s' + s for s in acted), 'as seeds')
    vals = [r2[s]['open_tension_credit'] for s in acted]
    facts.add('met.mec_valor', vals, sf.fmt_number_range(min(vals), max(vals), 2), 'o crédito de tensão do abrir nessas seeds')
    suc_in = sum(window(r2, s) for s in acted)
    suc_out = max(window(r2, s) for s in SEEDS if s not in acted)
    facts.add('met.mec_suc_dentro', suc_in, sf.fmt_number(suc_in), 'sucessos dessas seeds, eps. 1000–1999')
    facts.add('met.mec_suc_fora_max', suc_out, sf.fmt_number(suc_out), 'o máximo de sucessos entre as outras seeds')
    facts.add('met.mec_nao_agiu', 9 - len(acted), str(9 - len(acted)), 'seeds em que o crédito ficou 0')
    top = max(window(r2, s) for s in SEEDS)
    for s in SEEDS:
        credit = r2[s].get('open_tension_credit') or 0
        facts.add('met.mec_cor_s' + s, s in acted, '#2a78d6' if s in acted else '#b9b8b2', 'azul: a tensão pagou o abrir; cinza: 0')
        facts.add('met.mec_cred_s' + s, credit, sf.fmt_number(credit, 2), 'crédito de tensão do abrir (release|h1), checkpoint final')


def main():
    facts = sf.FactSheet()
    for key, text, source in MANUAL:
        facts.add_manual(key, text, source)
    problem_facts(facts)
    rerun_facts(facts)
    success_facts(facts)
    first_success_facts(facts)
    curve_facts(facts)
    stage_facts(facts)
    error_facts(facts)
    cost_facts(facts)
    mechanism_facts(facts)
    facts.write(os.path.join(HERE, 'fatos.json'), 'python3 slides/mudancas/2026-11-18-met-01/fatos.py')
    for key, fact in facts.facts.items():
        if not key.startswith(('met.h_', 'met.x_', 'met.l_', 'met.w_')) and '_cls' not in key:
            print('%-24s %s' % (key, fact['texto']))


if __name__ == '__main__':
    main()

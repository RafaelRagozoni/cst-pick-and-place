"""Facts of the ENV-01 slides (vault spec ENV-01, "A certeza que envelhece"): every number the slides
show, with its source.

    bash slides/mudancas/2026-11-10-env-01/midia.sh          # first: the caption reads its sidecar
    python3 slides/mudancas/2026-11-10-env-01/fatos.py       # -> fatos.json beside this file

Slides of an approved spec (no results yet). The problem's numbers were measured on 2026-11-09/10 with
one-off scripts over the C4 batch of the amended CRE-01 P1 (runs/2026-10-28_1803_C4_ucb-0.1_lp_P1) and
written into code_notes entry 52 and the spec; here they are typed by hand, marked manual, citing
where. What follows from the rule itself is computed here: the forgetting weights W(a), the open's
value before and after, the group weight of D2, and the episode the open would come back at, from the
inputs of one real decision (seed 1, episode 203) through UCB's formula (Selectors.ucb).

The result (exploratory, D7 extended by D9/D10) comes from resultado.json, written by resultado.py,
which reads the run logs once (slow); run it first when the runs change.
"""
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import slide_facts as sf                        # noqa: E402

SPEC = 'spec ENV-01 (vault Rafael/Specs)'
E52 = 'code_notes entrada 52'
C4 = 'runs/2026-10-28_1803_C4_ucb-0.1_lp_P1'
VIDEO = os.path.join(HERE, 'media', 'c4_s1_release.mp4.json')

# The rule (D1): the k-th episode without use multiplies by START - STEP * floor((k - 1) / EVERY).
START, STEP, EVERY = 0.999, 0.001, 10
CONSTANT = 0.995                 # the constant forgetting it was compared with
DISCOUNT = 0.99                  # the first D1 (discounted UCB), as the spec's correction table has it
AGES = (10, 50, 100, 200, 300)

# The open in release with the cube, in the Task's credit (entry 52)
GAIN, LOSS = 0.22, 0.78
# One real decision: C4 seed 1, episode 203, release with the cube (spec ENV-01, correction note)
GAP = 0.1774                     # the open's borrowed score, drive-weighted (curiosity 0.26, task 0.22)
SPREAD = 0.0055                  # the open's spread at those drive weights (25,004 samples)
C = 0.1                          # ucb:0.1, the protocol's selection
VISITS = 40                      # N, the bin's visits: a typical release bin (3 to 383 in seed 1)
PRIOR = 2.0                      # contextPriorWeight

MANUAL = [
    ('env01.ganho', '+0,22', E52 + ' (soma: +0,218 e +0,220 nos acertos)'),
    ('env01.perda', '−0,78', E52 + ' (o cubo quica para fora: −0,772 a −0,783)'),
    ('env01.empate', '~78%', 'acertos para o abrir valer zero: 0,22 p = 0,78 (1 − p)'),
    ('env01.seeds_falha', '5 das 9', E52 + ', tabela do C4: s1, s3, s5, s8, s9 abriram uma vez no release com o cubo, falharam, e o abrir não voltou'),
    ('env01.seeds_total', '9', E52 + ', C4 do P1 da emenda do CRE-01'),
    ('env01.valor_abrir', '−0,18', SPEC + ', nota da correção: s1, ep. 203, valor emprestado pesado pelos drives'),
    ('env01.aberturas', '25.004', SPEC + ', nota da correção: amostras do grab_open no checkpoint da s1'),
    ('env01.spread', '0,0055', SPEC + ', nota da correção: spread do grab_open com os pesos da decisão'),
    ('env01.c', '0,1', C4 + '/protocol.json, selection ucb:0.1'),
    # D7, the old control (reference only: its s2 ends at episode 722)
    ('env01.ctl_sucessos', '0 / 0 / 1', 'log do C4, seeds 1–3, sucessos nos eps. 500–999 (c4_release_timing.py, 10/11)'),
    ('env01.ctl_colisoes', '266 / 614 / 342', 'tools/macro_report.py ' + C4 + ' --window 500 999 --seeds 1 2 3'),
    ('env01.ctl_pegas', '62 / 39 / 65', 'tools/macro_report.py ' + C4 + ' --window 500 999 --seeds 1 2 3'),
    ('env01.ctl_transportes', '24 / 8 / 6', 'tools/macro_report.py ' + C4 + ' --window 500 999 --seeds 1 2 3'),
    ('env01.ctl_s2_fim', 'ep. 722', C4 + '/s2: o protocolo encerra 500 episódios depois do 1º sucesso (ep. 222)'),
    ('env01.n_seeds', '3', SPEC + ', D7'),
    ('env01.n_eps', '1000', SPEC + ', D7 (--emax 1000 --eref 1000)'),
    ('env01.n_corridas', '9', SPEC + ', D7 (3 braços × 3 seeds)'),
    ('env01.janela', '500–999', SPEC + ', D7'),
    ('env01.ep500', '500', SPEC + ', D7 (uma exploratória mais curta)'),
    ('env01.movimentos', '~0', 'checkpoint da s1: média da Task dos movimentos nos bins do release com o cubo, ±0,001 (release_ucb.py, 10/11)'),
    ('env01.peso_hoje', '2', 'Config.contextPriorWeight (CRE-01): o peso fixo do grupo hoje'),
]


def weight(age, start=START, step=STEP, every=EVERY, floor=0.0):
    """W(a): what is left of a memory after `age` episodes without use (spec ENV-01, D1)."""
    w = 1.0
    for k in range(1, age + 1):
        w *= max(floor, start - step * ((k - 1) // every))
    return w


def bonus(count):
    """UCB's bonus at the decision's inputs: c * spread * sqrt(2 ln N / n)."""
    return C * SPREAD * math.sqrt(2.0 * math.log(VISITS) / count)


def comes_back(score, count):
    """The first episode without use at which the open's score plus its bonus reaches the moves' ~0."""
    for age in range(0, 100000):
        if score(age) + bonus(max(count(age), 1e-300)) >= 0.0:
            return age
    raise SystemExit('never comes back')


def two_figures(value):
    return int(round(value, 1 - int(math.floor(math.log10(abs(value))))))


# --- the result ---------------------------------------------------------------------------------
RESULT = os.path.join(HERE, 'resultado.json')
MAIN_ARMS = ('controle', 'so_grupo', 'esquecimento')
RETURN_GAP = 100                 # an open counts as a return when 100+ episodes passed since the last one
OK, NO = '✓', '✗'


def result_facts(facts):
    with open(RESULT, encoding='utf-8') as f:
        res = json.load(f)
    arms = res['arms']
    src = 'resultado.json (resultado.py: macro_report --window 500 999, agent.out, log)'
    seeds = sorted(set.intersection(*(set(arms[a]) for a in MAIN_ARMS)), key=int)
    n = len(seeds)
    ctl, esq = arms['controle'], arms['esquecimento']

    def col(arm, key, among=seeds):
        return [arms[arm][s][key] for s in among]

    facts.add('env01r.n_seeds', n, str(n), src + ': seeds com o ep. 999 nos três braços')
    facts.add('env01r.seeds', seeds, sf.fmt_number_range(int(seeds[0]), int(seeds[-1])), src)
    facts.add('env01r.janela', res['window'], sf.fmt_number_range(*res['window']), src)
    facts.add('env01r.n_eps_janela', res['window'][1] - res['window'][0] + 1,
              str(res['window'][1] - res['window'][0] + 1), 'episódios da janela')
    decimals = {'successes': 1, 'collisions': 0, 'grasps': 1, 'transports': 1, 'reach': 0}
    for arm in MAIN_ARMS:
        for key, d in decimals.items():
            m = statistics.mean(col(arm, key))
            facts.add('env01r.media_%s_%s' % (arm, key), m, sf.fmt_number(m, d), src + ', média das seeds')
        best = max(col(arm, 'successes'))
        facts.add('env01r.melhor_%s' % arm, best, sf.fmt_number(best), src + ', a seed com mais sucessos')

    # the limits: the control's worst seed, read before the arms (D7)
    worst = {'collisions': max(col('controle', 'collisions')), 'grasps': min(col('controle', 'grasps')),
             'transports': min(col('controle', 'transports'))}
    for key, value in worst.items():
        facts.add('env01r.pior_%s' % key, value, sf.fmt_number(value, decimals[key]),
                  src + ', a pior seed do controle')
    for key, value in worst.items():
        who = [s for s in seeds if ctl[s][key] == value]
        facts.add('env01r.pior_%s_seed' % key, who[0], 'seed %s' % who[0], src + ', a pior seed do controle em %s' % key)
    slower = sum(esq[s]['reach'] > ctl[s]['reach'] for s in seeds)
    facts.add('env01r.reach_mais_lento', slower, '%d de %d' % (slower, n), src + ', seeds em que o esquecimento chega ao cubo mais devagar que o controle')
    # the same limits with the first three seeds (entry 55): more seeds, a worse worst seed
    first = [s for s in seeds if int(s) <= 3]
    worst3 = {'collisions': max(col('controle', 'collisions', first)),
              'grasps': min(col('controle', 'grasps', first)),
              'transports': min(col('controle', 'transports', first))}
    for key, value in worst3.items():
        facts.add('env01r.pior3_%s' % key, value, sf.fmt_number(value, decimals[key]),
                  src + ', a pior seed do controle entre as seeds 1-3')
    for arm in MAIN_ARMS:
        total = sum(col(arm, 'successes'))
        facts.add('env01r.soma_%s_successes' % arm, total, sf.fmt_number(total), src + ', soma das seeds')
        with_any = sum(v > 0 for v in col(arm, 'successes'))
        facts.add('env01r.com_sucesso_%s' % arm, with_any, '%d de %d' % (with_any, n), src + ', seeds com algum sucesso')

    # condition 1: more successes than the control, same seed, in 2 of every 3 seeds
    need = -(-2 * n // 3)
    for arm in ('so_grupo', 'esquecimento'):
        more = sum(arms[arm][s]['successes'] > ctl[s]['successes'] for s in seeds)
        facts.add('env01r.c1_%s' % arm, more, '%d de %d' % (more, n), src + ', mesma seed')
        facts.add('env01r.c1_%s_marca' % arm, more >= need, OK if more >= need else NO, 'precisa de %d' % need)
    facts.add('env01r.c1_precisa', need, str(need), 'spec ENV-01, D7: 2 de 3 seeds, na mesma proporção')
    m_esq, m_ctl = statistics.mean(col('esquecimento', 'successes')), statistics.mean(col('controle', 'successes'))
    facts.add('env01r.c1_media_marca', m_esq > m_ctl, OK if m_esq > m_ctl else NO, 'média de sucessos')

    # conditions 2 and 3, two columns (D10): no seed past the control's worst; the mean
    def seeds_text(found):
        return 'nenhuma' if not found else 'seed ' + ', '.join(found) if len(found) == 1 else \
            'seeds ' + ', '.join(found)
    rules = {'collisions': lambda v, lim: v > lim, 'grasps': lambda v, lim: v < lim,
             'transports': lambda v, lim: v < lim}
    for key, past in rules.items():
        for arm in ('so_grupo', 'esquecimento'):
            found = [s for s in seeds if past(arms[arm][s][key], worst[key])]
            facts.add('env01r.c_%s_%s_seeds' % (key, arm), found, seeds_text(found), src)
            facts.add('env01r.c_%s_%s_pior_marca' % (key, arm), not found, OK if not found else NO, src)
            m_arm, m_c = statistics.mean(col(arm, key)), statistics.mean(col('controle', key))
            ok = not past(m_arm, m_c)
            facts.add('env01r.c_%s_%s_media_marca' % (key, arm), ok, OK if ok else NO, 'média contra média')
    for arm in ('so_grupo', 'esquecimento'):
        found = sorted({s for key in ('grasps', 'transports') for s in seeds
                        if rules[key](arms[arm][s][key], worst[key])}, key=int)
        facts.add('env01r.c3_%s_seeds' % arm, found, seeds_text(found), src + ', pegas ou transportes abaixo do limite')
        if arm == 'esquecimento':
            names = {'grasps': 'pelas pegas', 'transports': 'pelos transportes'}
            by_mean = [names[k] for k in ('grasps', 'transports')
                       if statistics.mean(col(arm, k)) < statistics.mean(col('controle', k))]
            worst_part = 'falha pela ' + seeds_text(found) if found else 'passa na pior seed'
            mean_part = ('na média, ' + ' e '.join(by_mean)) if by_mean else 'na média, passa'
            facts.add('env01r.c3_frase', [found, by_mean], '%s e, %s' % (worst_part, mean_part),
                      src + ', a terceira condição nas duas colunas (D10)')
            for s in found:
                for key, d in decimals.items():
                    d = 0 if key == 'successes' else d
                    facts.add('env01r.esq_s%s_%s' % (s, key), esq[s][key], sf.fmt_number(esq[s][key], d), src + ', esquecimento, seed ' + s)
                    facts.add('env01r.ctl_s%s_%s' % (s, key), ctl[s][key], sf.fmt_number(ctl[s][key], d), src + ', controle, seed ' + s)

    # prediction: the open comes back ~250 episodes after its last use
    for arm in MAIN_ARMS:
        back, gaps, total = 0, [], 0
        for s in seeds:
            eps = arms[arm][s]['opens']
            total += len(eps)
            g = [b - a for a, b in zip(eps, eps[1:]) if b - a >= RETURN_GAP]
            gaps += g
            back += bool(g)
        facts.add('env01r.voltou_%s' % arm, back, '%d de %d' % (back, n),
                  src + ', seeds em que o abrir voltou depois de %d+ episódios sem uso' % RETURN_GAP)
        facts.add('env01r.aberturas_%s' % arm, total, sf.fmt_number(total), src + ', episódios com o abrir no release com o cubo, eps. 0–999')
        if gaps:
            facts.add('env01r.intervalo_%s' % arm, gaps, sf.fmt_number_range(min(gaps), max(gaps)),
                      src + ', intervalos de %d+ episódios entre aberturas' % RETURN_GAP)
            med = statistics.median(gaps)
            facts.add('env01r.intervalo_med_%s' % arm, med, sf.fmt_number(med), src + ', mediana dos intervalos')
    facts.add('env01r.volta_gap', RETURN_GAP, str(RETURN_GAP), 'regra desta contagem: %d+ episódios entre aberturas' % RETURN_GAP)

    # the predictions' marks (spec ENV-01, Testing): the open comes back; "only the group" equals the
    # control (it fails when it has fewer successes than the control in 2 of every 3 seeds, the mirror
    # of condition 1); collisions rise a little without passing the limit
    back = sum(any(b - a >= RETURN_GAP for a, b in zip(esq[s]['opens'], esq[s]['opens'][1:])) for s in seeds)
    facts.add('env01r.prev_volta_marca', back >= need, OK if back >= need else NO, 'voltou em 2 de cada 3 seeds')
    # "equal" read over the seeds where the two arms differ (a seed with 0 and 0 says nothing): it
    # fails when one side wins in 2 of every 3 of them, the proportion of condition 1
    grp = arms['so_grupo']
    fewer = sum(grp[s]['successes'] < ctl[s]['successes'] for s in seeds)
    more = sum(grp[s]['successes'] > ctl[s]['successes'] for s in seeds)
    differ = fewer + more
    one_side = differ and max(fewer, more) >= -(-2 * differ // 3)
    facts.add('env01r.prev_grupo_menos', fewer, '%d de %d' % (fewer, differ),
              src + ', seeds com menos sucessos que o controle, entre as que não empatam')
    facts.add('env01r.prev_grupo_mais', more, '%d de %d' % (more, differ),
              src + ', seeds com mais sucessos que o controle, entre as que não empatam')
    facts.add('env01r.prev_grupo_empates', n - differ, '%d de %d' % (n - differ, n), src + ', seeds que empatam')
    facts.add('env01r.prev_grupo_marca', not one_side, NO if one_side else OK,
              'igual = nenhum lado vence em 2 de cada 3 das seeds que não empatam')
    m_e, m_c = statistics.mean(col('esquecimento', 'collisions')), statistics.mean(col('controle', 'collisions'))
    rose = m_e > m_c and not [s for s in seeds if esq[s]['collisions'] > worst['collisions']]
    facts.add('env01r.prev_colisoes_marca', rose, OK if rose else NO, 'subiram na média, nenhuma seed acima do limite')
    facts.add('env01r.prev_colisoes_texto', m_e > m_c, 'subiram' if m_e > m_c else 'caíram', 'média contra média')

    # successes per block of 200 episodes, summed over the seeds (the comparison chart)
    sums = {arm: [sum(sum(arms[arm][s]['blocks'][2 * b:2 * b + 2]) for s in seeds) for b in range(5)]
            for arm in MAIN_ARMS}
    top = max(max(v) for v in sums.values()) or 1
    for arm, values in sums.items():
        for b, v in enumerate(values):
            facts.add('env01r.bloco_%s_%d' % (arm, b), v, sf.fmt_number(v), src + ', soma das seeds, eps. %d–%d' % (200 * b, 200 * b + 199))
            facts.add('env01r.h_bloco_%s_%d' % (arm, b), v, '%.1f%%' % (100.0 * v / top), 'altura da barra')
    for arm in MAIN_ARMS:
        half1 = sum(sum(arms[arm][s]['blocks'][:5]) for s in seeds)
        half2 = sum(sum(arms[arm][s]['blocks'][5:]) for s in seeds)
        facts.add('env01r.metade1_%s' % arm, half1, sf.fmt_number(half1), src + ', eps. 0–499, soma das seeds')
        facts.add('env01r.metade2_%s' % arm, half2, sf.fmt_number(half2), src + ', eps. 500–999, soma das seeds')
    facts.add('env01r.bloco_tam', 200, '200', 'tamanho do bloco do gráfico')
    for b in range(5):
        facts.add('env01r.bloco_eixo_%d' % b, b, sf.fmt_number_range(200 * b, 200 * b + 199), 'eixo')

    # which piece: seeds the forgetting-alone arm reached 999 in, all four arms on those seeds
    alone = sorted(arms.get('so_esquecimento', {}), key=int)
    alone = [s for s in alone if all(s in arms[a] for a in MAIN_ARMS)]
    facts.add('env01r.n_sozinho', len(alone), str(len(alone)), src + ', seeds do só esquecimento com o ep. 999')
    if alone:
        facts.add('env01r.seeds_sozinho', alone, sf.fmt_number_range(int(alone[0]), int(alone[-1])), src)
        for arm in MAIN_ARMS + ('so_esquecimento',):
            for key, d in decimals.items():
                m = statistics.mean(col(arm, key, alone))
                facts.add('env01r.p_%s_%s' % (arm, key), m, sf.fmt_number(m, d), src + ', média das seeds %s' % ', '.join(alone))
            per_seed = ' / '.join(sf.fmt_number(arms[arm][s]['successes']) for s in alone)
            facts.add('env01r.p_%s_successes_seeds' % arm, col(arm, 'successes', alone), per_seed,
                      src + ', sucessos por seed (%s)' % ', '.join(alone))
            per_seed = ' / '.join(sf.fmt_number(arms[arm][s]['collisions']) for s in alone)
            facts.add('env01r.p_%s_collisions_seeds' % arm, col(arm, 'collisions', alone), per_seed,
                      src + ', colisões por seed (%s)' % ', '.join(alone))
            facts.add('env01r.p_%s_voltou' % arm,
                      sum(any(b - a >= RETURN_GAP for a, b in zip(arms[arm][s]['opens'], arms[arm][s]['opens'][1:])) for s in alone),
                      '%d de %d' % (sum(any(b - a >= RETURN_GAP for a, b in zip(arms[arm][s]['opens'], arms[arm][s]['opens'][1:])) for s in alone), len(alone)),
                      src + ', seeds em que o abrir voltou')

    if alone:
        # the extra arm against both limits: the control's worst among seeds 1-3 (the test as fixed)
        # and among all seeds (entry 56)
        lone = arms['so_esquecimento']
        for name, limits in (('pior3', worst3), ('pior', worst)):
            for key, past in rules.items():
                found = [s for s in alone if past(lone[s][key], limits[key])]
                facts.add('env01r.so_esq_%s_%s_seeds' % (key, name), found, seeds_text(found),
                          src + ', só esquecimento contra o limite %s' % name)

    # every mark gets its colour class (ok / no), so a mark that flips with new seeds keeps its colour
    for key, fact in list(facts.facts.items()):
        if key.startswith('env01r.') and key.endswith('_marca'):
            facts.add(key[:-len('_marca')] + '_cls', fact['valor'], 'ok' if fact['valor'] else 'no',
                      'classe da marca ' + key)

    facts.add('env01r.ctl_s1_sucessos', ctl['1']['successes'], sf.fmt_number(ctl['1']['successes']), src + ', controle, seed 1')
    # the video of the result
    with open(os.path.join(HERE, 'media', 'esq_s1_sucesso.mp4.json'), encoding='utf-8') as f:
        video = json.load(f)
    vsrc = 'media/esq_s1_sucesso.mp4.json (midia.sh)'
    facts.add('env01r.video_ep', video['episode'], 'ep. %d' % video['episode'], vsrc)
    facts.add('env01r.video_regra', video['rule'], video['rule'], vsrc)
    facts.add('env01r.video_vel', video['stride'], '%d×' % video['stride'], vsrc + ', stride')
    s1 = arms['esquecimento'].get('1', {}).get('opens', [])
    before = [e for e in s1 if e < video['episode']]
    if before:
        facts.add('env01r.video_pausa', video['episode'] - before[-1], sf.fmt_number(video['episode'] - before[-1]),
                  src + ', episódios entre a abertura anterior da seed 1 e o do vídeo')

def main():
    facts = sf.FactSheet()
    for key, text, source in MANUAL:
        facts.add_manual(key, text, source)
    rule = 'regra da D1: fator %.3f, −%.3f a cada %d episódios sem uso' % (START, STEP, EVERY)
    facts.add('env01.fator_inicio', START, sf.fmt_number(START, 3), SPEC + ', D1')
    facts.add('env01.fator_passo', STEP, sf.fmt_number(STEP, 3), SPEC + ', D1')
    facts.add('env01.fator_n', EVERY, str(EVERY), SPEC + ', D1')
    facts.add('env01.constante', CONSTANT, sf.fmt_number(CONSTANT, 3), SPEC + ', alternativa "esquecimento constante"')

    for age in AGES:
        gradient, constant = weight(age), CONSTANT ** age
        facts.add('env01.idade_%d' % age, age, str(age), 'episódios sem uso (eixo)')
        facts.add('env01.w_grad_%d' % age, gradient, sf.fmt_number(gradient, 2), rule)
        facts.add('env01.w_const_%d' % age, constant, sf.fmt_number(constant, 2), 'γ = %.3f por episódio sem uso' % CONSTANT)
        facts.add('env01.h_grad_%d' % age, gradient, '%.1f%%' % (100.0 * gradient), 'altura da barra: env01.w_grad_%d' % age)
        facts.add('env01.h_const_%d' % age, constant, '%.1f%%' % (100.0 * constant), 'altura da barra: env01.w_const_%d' % age)

    w200 = weight(200)
    facts.add('env01.abrir_ep200', -LOSS * w200, sf.fmt_number(-LOSS * w200, 2), '−0,78 × W(200), ' + rule)
    after = (-LOSS * w200 + GAIN) / (w200 + 1.0)
    facts.add('env01.abrir_acerto', after, '+' + sf.fmt_number(after, 2), '(−0,78 W(200) + 0,22) / (W(200) + 1)')
    today = (-LOSS + GAIN) / 2.0
    facts.add('env01.hoje_acerto', today, sf.fmt_number(today, 2), '(−0,78 + 0,22) / 2: a falha antiga volta inteira')
    facts.add('env01.idade_ex', 200, '200', 'o exemplo: 200 episódios sem uso')

    # the bonus today and with the first D1 at episode 200 (spec, correction note)
    today_bonus = bonus(PRIOR)
    discount_bonus = bonus(DISCOUNT ** 200)
    facts.add('env01.bonus_hoje', today_bonus, sf.fmt_number(today_bonus, 3), 'c · spread · √(2 ln N / 2), N = %d' % VISITS)
    facts.add('env01.bonus_desconto', discount_bonus, sf.fmt_number(discount_bonus, 3),
              'o mesmo com n = 0,99^200 (desconto + D2 no ep. 200)')
    facts.add('env01.vezes_hoje', GAP / today_bonus, '%d×' % two_figures(GAP / today_bonus), 'valor ÷ bônus de hoje')
    facts.add('env01.vezes_desconto', GAP / discount_bonus, '%d×' % two_figures(GAP / discount_bonus), 'valor ÷ bônus com o desconto')

    # when the open comes back
    back = {
        'desconto': comes_back(lambda a: -GAP, lambda a: 0.995 ** a),
        'constante': comes_back(lambda a: -GAP * CONSTANT ** a, lambda a: CONSTANT ** a),
        'gradiente': comes_back(lambda a: -GAP * weight(a), lambda a: weight(a)),
        'sem_d2': comes_back(lambda a: -GAP * weight(a), lambda a: PRIOR),
    }
    how = 'primeira idade em que valor + bônus ≥ 0 (os movimentos), entradas da decisão da s1 ep. 203, N = %d' % VISITS
    for key, age in back.items():
        shown = round(age, -2) if age >= 1000 else round(age, -1)
        facts.add('env01.volta_' + key, age, '~' + sf.fmt_number(shown), how)

    # D2: the group's weight, min(2, its aged count)
    group = [1.0, w200, w200 + 1.0, w200 + 2.0, (w200 + 2.0) * weight(100)]
    for i, count in enumerate(group):
        facts.add('env01.grupo_cont_%d' % i, count, sf.fmt_number(count, 2), 'contagem do grupo, ' + rule)
        facts.add('env01.grupo_peso_%d' % i, min(PRIOR, count), sf.fmt_number(min(PRIOR, count), 2),
                  'min(2, contagem do grupo), spec ENV-01, D2')

    with open(VIDEO, encoding='utf-8') as f:
        video = json.load(f)
    source = 'media/c4_s1_release.mp4.json (midia.sh)'
    facts.add('env01.video_ep', video['episode'], 'ep. %d' % video['episode'], source)
    facts.add('env01.video_regra', video['rule'], video['rule'], source)
    facts.add('env01.video_vel', video['stride'], '%d×' % video['stride'], source + ', stride')
    facts.add('env01.video_transporte', video['fired']['transport'], 'tick %d' % video['fired']['transport'],
              source + ', fired')
    result_facts(facts)
    facts.write(os.path.join(HERE, 'fatos.json'), 'python3 slides/mudancas/2026-11-10-env-01/fatos.py')
    for key, fact in facts.facts.items():
        print('%-24s %s' % (key, fact['texto']))


if __name__ == '__main__':
    main()

"""Facts of the TEN-01 slides (vault spec TEN-01, "A tensão de terminar"): every number the slides
show, with its source.

    bash slides/mudancas/2026-11-16-ten-01/midia.sh          # first: the episodes come from the sidecars
    python3 slides/mudancas/2026-11-16-ten-01/fatos.py       # -> fatos.json beside this file

The spec slides (ten.*) were made before the tension ran, so they compute it from the Task level
each step logged, by the spec's rule (D2): 1 minus the lowest Task level so far in the episode, and 0
at success. Their episodes are the ones midia.sh picked by rule, in seed 1 of the ENV-01 "forgetting
only" arm, the twin of the "both" arm up to its first success.

The result slides (tenr.*, code_notes entry 61) read resultado.json, written by resultado.py from the
"both" batch and its twin, and the result video's sidecar; the reference seeds of the other arms come
from the ENV-01 slides' resultado_2000.json.

What the slides compare comes from the spec's arithmetic over the credit rules (score = sum of drive
level x the habit's credit in that drive), with the open's +0.22 / -0.78 of entry 52 and each seed's
fraction of opens that ended in a success of entry 59. Those inputs are typed by hand, marked manual,
citing where.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, '..', '..', '..', 'tools')
sys.path.insert(0, TOOLS)
import episode_pick                             # noqa: E402
import slide_facts as sf                        # noqa: E402

SPEC = 'spec TEN-01 (vault Rafael/Specs)'
E52 = 'code_notes entrada 52'
E59 = 'code_notes entrada 59'
RUNS = os.environ.get('SIM_RUNS', os.path.expanduser('~/Mestrado/Simulation/runs'))
ESQ = 'runs/2026-11-10_2342_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento'
LOG = os.path.join(RUNS, os.path.basename(ESQ), 's1', 'log.jsonl.gz')
SUCCESS_VIDEO = os.path.join(HERE, 'media', 'esq_s1_sucesso.mp4.json')
RESULT = os.path.join(HERE, 'resultado.json')
RESULT_VIDEO = os.path.join(HERE, 'media', 'osd_s6_sucesso.mp4.json')
ENV01_RESULT = os.path.join(HERE, '..', '2026-11-10-env-01', 'resultado_2000.json')
OSD = 'runs/2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois'
E61 = 'code_notes entrada 61'
OK, NO = '✓', '✗'
BOUNCE_VIDEO = os.path.join(HERE, 'media', 'esq_s1_quique.mp4.json')
ESQ_S49 = 'runs/2026-11-13_1327_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento-s4-9'
PAD_VIDEO_ESQ = os.path.join(HERE, 'media', 'esq_s6_ultimo_pad.mp4.json')
PAD_VIDEO_OSD = os.path.join(HERE, 'media', 'osd_s6_ultimo_pad.mp4.json')
FACE = os.path.join(HERE, 'cara.json')
FACE_VIDEOS = {'5': os.path.join(HERE, 'media', 'osd_s5_larga.mp4.json'),
               '9': os.path.join(HERE, 'media', 'osd_s9_tarde.mp4.json')}

# The open in release with the cube, in the Task's credit (entry 52): the Task level before it is
# the hit's credit, and a bounce sends the stage back to reach, at level ~1
GAIN, LOSS = 0.22, 0.78
STAGES, STAGE_WEIGHT = 4, 1.0                    # TaskStages.DONE, Config.taskStageWeight (CRE-01)
REWEIGHED = (1.0, 1.0, 1.0, 4.0)                 # the reweighing example of the spec (alternative 1)
LAMBDA, TRACE_FLOOR = 0.5, 0.01                  # Config.lambda, Config.traceFloor

# Entry 59, table 4: fraction of the opens that fell in successful episodes, by seed (forgetting only)
HIT_FRACTION = {1: 0.76, 2: 0.74, 3: 0.79, 4: 0.76, 5: 0.87, 6: 0.63, 7: 0.85, 8: 0.80, 9: 0.69}
# Entry 59: successes in episodes 500-1999 of the two seeds under the break-even and the two highest
SUCCESSES = {6: 25, 9: 27, 5: 147, 7: 209}

MANUAL = [
    ('ten.ganho', '+0,22', E52 + ' (soma: +0,218 e +0,220 nos acertos)'),
    ('ten.perda', '−0,78', E52 + ' (o cubo quica para fora: −0,772 a −0,783)'),
    ('ten.com_valor_pos', '13,7', E59 + ': sucessos a cada 100 eps seguintes, com o valor do abrir positivo'),
    ('ten.com_valor_neg', '1,7', E59 + ': o mesmo, com o valor negativo'),
    ('ten.base_1exec', '6', E59 + ', item 2: seeds da base com 1 execução do abrir no grupo do release em 2000 eps'),
    ('ten.base_1exec_val', '−0,64 a −0,78', E59 + ', item 2: o valor dessas seeds (quicou)'),
    ('ten.base_2exec', '2', E59 + ', item 2: seeds da base com 2 execuções'),
    ('ten.base_2exec_val', '−0,24 e −0,33', E59 + ', item 2: o valor dessas duas seeds'),
    ('ten.base_s5_aberturas', '23', E59 + ', item 2: aberturas da s5 na base até o ep. ~1300'),
    ('ten.base_s5_val', '−0,08', E59 + ', item 2: o valor do abrir da s5 na base'),
    ('ten.explore_pct', '0,1%', SPEC + ', D4: ticks com o goal explore, s1 do só esquecimento, eps. 300–700 (contagem de 16/11)'),
    ('ten.recover_pct', '~8%', SPEC + ', D4: ticks com o goal recover, mesma contagem'),
    ('ten.n_seeds', '9', SPEC + ', Testing (seeds 1–9)'),
    ('ten.n_eps', '2000', SPEC + ', Testing (até o ep. 2000)'),
    ('ten.n_corridas_novas', '18', SPEC + ', Testing (2 braços novos × 9 seeds)'),
    ('ten.n_lotes', '2', SPEC + ', Testing (lotes de 9, pela memória da máquina)'),
    ('ten.cond1_seeds', '6 de 9', SPEC + ', D8, condição 1'),
    ('ten.janela1', '500–999', SPEC + ', Testing (janelas do ENV-01)'),
    ('ten.janela2', '1000–1999', SPEC + ', Testing (janelas do ENV-01)'),
]


def signed(value, decimals=2):
    """+0,22 / −0,78 / 0 (a positive gets its sign: these are credits and scores)."""
    text = sf.fmt_number(value, decimals)
    return '+' + text if value > 0 and text.strip('0,') else text


def scores(task_level, tension_level, task_credit, tension_credit):
    """Score = sum of drive level x the habit's credit in that drive (BehaviorGeneratorCodelet)."""
    return task_level * task_credit + tension_level * tension_credit


def break_even(hit_score, bounce_score):
    """The hit fraction p where p hit + (1 - p) bounce = 0; 0 when a bounce pays too."""
    if bounce_score >= 0:
        return 0.0
    return -bounce_score / (hit_score - bounce_score)


def open_score_today(p):
    return GAIN * (p * GAIN - (1 - p) * LOSS)


def open_score_tension(p):
    return open_score_today(p) + LOSS * (p * LOSS)


def tension_track(records):
    """[(step, task level, tension)] for the records with drives, then the terminal record at
    (step, 0, 0): done's Task level is 0 (TaskStages.taskLevel) and the tension zeroes (D2)."""
    lowest, track = 1.0, []
    for record in records:
        if record.get('done'):
            track.append((record['step'], 0.0, 0.0))
            break
        drives = record.get('drives')
        if not drives:
            continue
        lowest = min(lowest, drives['task'])
        track.append((record['step'], drives['task'], 1.0 - lowest))
    return track


def at_step(track, step):
    """The track entry at `step`, or the last one before it."""
    return [entry for entry in track if entry[0] <= step][-1]


def episode_facts(facts):
    with open(SUCCESS_VIDEO, encoding='utf-8') as f:
        success_video = json.load(f)
    with open(BOUNCE_VIDEO, encoding='utf-8') as f:
        bounce_video = json.load(f)
    records = episode_pick.extract_episodes(LOG, {success_video['episode'], bounce_video['episode']})

    # --- the success: the tension climbs with the best point so far and discharges at the end
    episode = success_video['episode']
    track = tension_track(records[episode])
    source = '%s/s1, ep. %d (%s): nível da Task do log; tensão pela regra da D2' % (
        ESQ, episode, success_video['rule'])
    facts.add('ten.suc_ep', episode, 'ep. %d' % episode, 'media/esq_s1_sucesso.mp4.json (midia.sh)')
    facts.add('ten.suc_regra', success_video['rule'], success_video['rule'],
              'media/esq_s1_sucesso.mp4.json (midia.sh)')
    let_go = episode_pick.release_over_pad_step(records[episode])
    # 'fired' is the last step of a stage; the step after it shows the stage done
    fired = success_video['fired']
    moments = [('inicio', 0), ('reach', fired['reach'] + 1), ('pega', fired['grasp'] + 1),
               ('alvo', fired['transport'] + 1), ('fim', track[-1][0])]
    for name, step in moments:
        _, task, tension = at_step(track, step)
        facts.add('ten.suc_%s_task' % name, task, sf.fmt_number(task, 2), source + ', passo %d' % step)
        facts.add('ten.suc_%s_ten' % name, tension, sf.fmt_number(tension, 2), source + ', passo %d' % step)
        facts.add('ten.suc_%s_htask' % name, task, '%.1f%%' % (100 * task), 'altura da barra')
        facts.add('ten.suc_%s_hten' % name, tension, '%.1f%%' % (100 * tension), 'altura da barra')
    before_end = at_step(track, track[-1][0] - 1)
    facts.add('ten.suc_descarga', before_end[2], signed(before_end[2]),
              source + ': o nível da tensão antes do sucesso, a descarga (D5)')
    height = [r for r in records[episode] if r.get('step') == let_go][0]['obs']['derived']['cubeHeightAboveTable']
    facts.add('ten.suc_altura', height, sf.fmt_number(100 * height) + ' cm',
              source + ', altura do cubo sobre a mesa quando a garra o solta')

    # --- the bounce: the Task jumps back, the tension stays
    episode = bounce_video['episode']
    episode_records = records[episode]
    track = tension_track(episode_records)
    source = '%s/s1, ep. %d (%s): nível da Task do log; tensão pela regra da D2' % (
        ESQ, episode, bounce_video['rule'])
    facts.add('ten.qui_ep', episode, 'ep. %d' % episode, 'media/esq_s1_quique.mp4.json (midia.sh)')
    facts.add('ten.qui_regra', bounce_video['rule'], bounce_video['rule'],
              'media/esq_s1_quique.mp4.json (midia.sh)')
    let_go = episode_pick.release_over_pad_step(episode_records)
    after = [r for r in episode_records if r.get('step', -1) > let_go and r.get('goal') == 'reach']
    back_at = after[0]['step']
    before = at_step(track, let_go - 1)
    back = at_step(track, back_at)
    facts.add('ten.qui_antes_task', before[1], sf.fmt_number(before[1], 2), source + ', passo %d (antes de abrir)' % before[0])
    facts.add('ten.qui_antes_ten', before[2], sf.fmt_number(before[2], 2), source + ', passo %d' % before[0])
    facts.add('ten.qui_depois_task', back[1], sf.fmt_number(back[1], 2), source + ', passo %d (a etapa voltou ao reach)' % back[0])
    facts.add('ten.qui_depois_ten', back[2], sf.fmt_number(back[2], 2), source + ', passo %d' % back[0])
    for key, entry in (('antes', before), ('depois', back)):
        facts.add('ten.qui_%s_htask' % key, entry[1], '%.1f%%' % (100 * entry[1]), 'altura da barra')
        facts.add('ten.qui_%s_hten' % key, entry[2], '%.1f%%' % (100 * entry[2]), 'altura da barra')
    cost = before[1] - back[1]
    facts.add('ten.qui_custo', cost, signed(cost), source + ': crédito da Task do abrir (nível antes − depois)')
    tension_change = max(0.0, before[2] - back[2])
    facts.add('ten.qui_credito_ten', tension_change, signed(tension_change, 0),
              source + ': crédito da tensão, max(0, antes − depois) (D5)')
    height = [r for r in episode_records if r.get('step') == let_go][0]['obs']['derived']['cubeHeightAboveTable']
    facts.add('ten.qui_altura', height, sf.fmt_number(100 * height) + ' cm',
              source + ', altura do cubo sobre a mesa quando a garra o solta')


def rule_facts(facts):
    rule = SPEC + ', As contas'
    facts.add('ten.empate_hoje', break_even(GAIN * GAIN, -GAIN * LOSS),
              sf.fmt_percent(break_even(GAIN * GAIN, -GAIN * LOSS)), 'perda / (ganho + perda), ' + E52)
    facts.add('ten.task_fim', GAIN, sf.fmt_number(GAIN, 2), 'o nível da Task no release: ' + E52)
    facts.add('ten.tensao_fim', LOSS, sf.fmt_number(LOSS, 2), '1 − o nível da Task no release (D2)')

    # the versions side by side: score of the open if it hits / if it bounces, and the break-even
    reweighed_total = sum(REWEIGHED) + 1.0
    distance_term = GAIN * (STAGES * STAGE_WEIGHT + 1.0) - STAGE_WEIGHT     # the 0.22 = (1 + d) / 5
    release_level = (REWEIGHED[-1] + distance_term) / reweighed_total
    versions = {
        'hoje': (GAIN * GAIN, -GAIN * LOSS, 'nível 0,22 × crédito da Task (+0,22 / −0,78)'),
        'ingenua': (scores(GAIN, LOSS, GAIN, LOSS), scores(GAIN, LOSS, -LOSS, LOSS),
                    'fração feita = 1 − Task: o quique também a faz cair (0,78 → 0)'),
        'remendo': (GAIN * GAIN, 0.0, 'robosuite: sobre o pad, abrir não perde a etapa (o quique não custa)'),
        'modif': (1.0 * GAIN, -1.0 * LOSS, 'peso da Task 0,22 + 0,78 = 1 × crédito da Task'),
        'reeq': (release_level * release_level, -release_level * (1.0 - release_level),
                 'pesos %s por etapa: nível no release (4 + d) / 8, quique volta a 1' % '/'.join(
                     '%g' % w for w in REWEIGHED)),
        'tensao': (scores(GAIN, LOSS, GAIN, LOSS), scores(GAIN, LOSS, -LOSS, 0.0),
                   'Task 0,22 e tensão 0,78; o quique não baixa a tensão (crédito 0)'),
    }
    for key, (hit, bounce, how) in versions.items():
        facts.add('ten.v_%s_acerto' % key, hit, signed(hit), rule + ': ' + how)
        facts.add('ten.v_%s_quique' % key, bounce, signed(bounce), rule + ': ' + how)
        even = break_even(hit, bounce)
        facts.add('ten.v_%s_empate' % key, even, sf.fmt_percent(even), rule + ': p acerto + (1 − p) quique = 0')
    facts.add('ten.reeq_reach', 1.0 / reweighed_total, sf.fmt_number(1.0 / reweighed_total, 3),
              rule + ': o que completar o reach passa a valer com os pesos %s' % '/'.join('%g' % w for w in REWEIGHED))
    facts.add('ten.reach_hoje', STAGE_WEIGHT / (STAGES * STAGE_WEIGHT + 1.0),
              sf.fmt_number(STAGE_WEIGHT / (STAGES * STAGE_WEIGHT + 1.0), 1), 'TaskStages.taskLevel: w / (4w + 1), w = 1')
    even = break_even(*versions['tensao'][:2])
    facts.add('ten.quiques_por_acerto', (1 - even) / even, '~' + sf.fmt_number((1 - even) / even),
              rule + ': (1 − empate) / empate, quiques aceitos por acerto')

    # each seed's open, today and with the tension
    for seed, p in HIT_FRACTION.items():
        facts.add_manual('ten.p_s%d' % seed, sf.fmt_percent(p), E59 + ', tabela 4 (aproximação: aberturas em episódios de sucesso)', p)
        facts.add('ten.h_s%d' % seed, p, '%.1f%%' % (100 * p), 'altura da barra: ten.p_s%d' % seed)
        facts.add('ten.hoje_s%d' % seed, open_score_today(p), signed(open_score_today(p), 3),
                  rule + ': 0,22 × [p × 0,22 − (1 − p) × 0,78]')
        facts.add('ten.depois_s%d' % seed, open_score_tension(p), signed(open_score_tension(p)),
                  rule + ': o de hoje + 0,78 × p × 0,78')
    today_even = break_even(GAIN * GAIN, -GAIN * LOSS)
    below = [s for s, p in HIT_FRACTION.items() if p < today_even]
    facts.add('ten.abaixo_hoje', below, '%d de %d' % (len(below), len(HIT_FRACTION)),
              E59 + ', tabela 4: seeds com acerto abaixo do empate de hoje')
    facts.add('ten.abaixo_hoje_lista', below, ', '.join('s%d' % s for s in below), 'as mesmas')
    tension_even = break_even(*versions['tensao'][:2])
    above = [s for s, p in HIT_FRACTION.items() if p >= tension_even]
    facts.add('ten.acima_tensao', above, '%d de %d' % (len(above), len(HIT_FRACTION)),
              E59 + ', tabela 4: seeds com acerto acima do empate com a tensão')
    facts.add('ten.ref_hoje', today_even, '%.1f%%' % (100 * today_even), 'altura da linha: ten.empate_hoje')
    facts.add('ten.ref_tensao', tension_even, '%.1f%%' % (100 * tension_even), 'altura da linha: ten.v_tensao_empate')
    for seed, count in SUCCESSES.items():
        facts.add_manual('ten.suc_s%d' % seed, sf.fmt_number(count), E59 + ', tabela 4: sucessos nos eps. 500–1999', count)

    # the base with the tension (spec, "Só a tensão, sem o esquecimento")
    one_each_task = GAIN * (GAIN - LOSS) / 2.0
    one_each_tension = LOSS * (LOSS / 2.0)
    facts.add('ten.base_1e1_task', one_each_task, signed(one_each_task), rule + ': 0,22 × (0,22 − 0,78) / 2')
    facts.add('ten.base_1e1_ten', one_each_tension, signed(one_each_tension), rule + ': 0,78 × 0,78 / 2')
    s5_value = -0.08
    s5_p = (s5_value + LOSS) / (GAIN + LOSS)
    facts.add('ten.base_s5_p', s5_p, '~' + sf.fmt_percent(s5_p), rule + ': p × 0,22 − (1 − p) × 0,78 = −0,08')
    s5_score = GAIN * s5_value + LOSS * (s5_p * LOSS)
    facts.add('ten.base_s5_score', s5_score, signed(s5_score), rule + ': 0,22 × (−0,08) + 0,78 × p × 0,78')
    facts.add('ten.base_max_seeds', 3, '3 de 9', rule + ': a s5 e as 2 seeds com 2 tentativas')

    # who gets the discharge: the trace drops under the floor after this many cycles
    cycles = 0
    while LAMBDA ** cycles >= TRACE_FLOOR:
        cycles += 1
    facts.add('ten.traco_ciclos', cycles, str(cycles),
              'Config.lambda %.1f, traceFloor %.2f: o 1º n com λ^n abaixo do piso' % (LAMBDA, TRACE_FLOOR))


def result_facts(facts):
    """The "both" batch against its twin, eps. 1000-1999 (spec TEN-01, D8; entrada 61)."""
    with open(RESULT, encoding='utf-8') as f:
        result = json.load(f)
    read = result['read']
    osd, esq = result['arms']['os_dois'], result['arms']['so_esquecimento']
    seeds = sorted(osd, key=int)
    src = E61 + ' · resultado.py → resultado.json'

    def w(arm, seed, field, window=read):
        return arm[seed]['windows'][window][field]

    def mean(arm, field, window=read):
        return sum(w(arm, s, field, window) for s in seeds) / len(seeds)

    facts.add('tenr.n_seeds', len(seeds), str(len(seeds)), src)
    facts.add('tenr.janela', read, read.replace('-', '–'), SPEC + ', D8')
    facts.add('tenr.n_eps_janela', 1000, '1000', SPEC + ', D8: eps. 1000–1999')

    # condition 1: more successes than the twin in the same seed
    won = [s for s in seeds if w(osd, s, 'successes') > w(esq, s, 'successes')]
    lost = [s for s in seeds if w(osd, s, 'successes') < w(esq, s, 'successes')]
    need = 6
    facts.add('tenr.c1_ganhou', len(won), '%d de %d' % (len(won), len(seeds)), src + ': seeds com mais sucessos')
    facts.add('tenr.c1_perdeu', lost, ', '.join('s%d' % int(s) for s in lost), src + ': seeds com menos')
    facts.add('tenr.c1_marca', len(won) >= need, OK if len(won) >= need else NO, SPEC + ', D8: 6 de 9')
    total = {name: sum(w(arm, s, 'successes') for s in seeds) for name, arm in (('osd', osd), ('esq', esq))}
    for name, value in total.items():
        facts.add('tenr.soma_%s_suc' % name, value, sf.fmt_number(value), src + ': sucessos somados nas seeds')
    gain = total['osd'] / total['esq'] - 1
    facts.add('tenr.ganho_pct', gain, sf.fmt_percent(gain), src + ': soma os dois / soma gêmeo − 1')
    for name, arm in (('osd', osd), ('esq', esq)):
        facts.add('tenr.media_%s_suc' % name, mean(arm, 'successes'), sf.fmt_number(mean(arm, 'successes')), src)

    # condition 2: drops mid-transport per 100 eps, none above the twin's worst seed
    drops = {name: {s: w(arm, s, 'drops') / 10.0 for s in seeds} for name, arm in (('osd', osd), ('esq', esq))}
    limit = max(drops['esq'].values())
    above = [s for s in seeds if drops['osd'][s] > limit]
    facts.add('tenr.c2_limite', limit, sf.fmt_number(limit, 1), src + ': pior seed do gêmeo, quedas a cada 100 eps')
    facts.add('tenr.c2_pior_osd', max(drops['osd'].values()), sf.fmt_number(max(drops['osd'].values()), 1), src)
    facts.add('tenr.c2_acima', above, ', '.join('s%d' % int(s) for s in above) or 'nenhuma', src)
    facts.add('tenr.c2_marca', not above, OK if not above else NO, SPEC + ', D8')
    for name in drops:
        m = sum(drops[name].values()) / len(seeds)
        facts.add('tenr.media_%s_drops' % name, m, sf.fmt_number(m, 1), src)
    total_drops = sum(w(osd, s, 'drops') for s in seeds) + sum(w(esq, s, 'drops') for s in seeds)
    facts.add('tenr.drops_total', total_drops, sf.fmt_number(total_drops), src + ': quedas nos dois braços, eps. ' + read)

    # condition 3: reach ticks (higher is worse), grasps and transports per 100 (lower is worse)
    worse_than = {'reach': lambda a, b: a > b, 'grasps': lambda a, b: a < b, 'transports': lambda a, b: a < b}
    decimals = {'reach': 0, 'grasps': 1, 'transports': 1}
    failed_any = False
    for field, worse in worse_than.items():
        values = [w(esq, s, field) for s in seeds]
        limit = max(values) if field == 'reach' else min(values)
        bad = [s for s in seeds if worse(w(osd, s, field), limit)]
        failed_any = failed_any or bool(bad)
        facts.add('tenr.c3_%s_limite' % field, limit, sf.fmt_number(limit, decimals[field]), src + ': pior seed do gêmeo')
        facts.add('tenr.c3_%s_piores' % field, bad, ', '.join(
            's%d (%s)' % (int(s), sf.fmt_number(w(osd, s, field), decimals[field])) for s in bad) or 'nenhuma', src)
        facts.add('tenr.c3_%s_marca' % field, not bad, OK if not bad else NO, SPEC + ', D8')
        for name, arm in (('osd', osd), ('esq', esq)):
            m = mean(arm, field)
            facts.add('tenr.media_%s_%s' % (name, field), m, sf.fmt_number(m, decimals[field]), src + ' (média das seeds)')
    facts.add('tenr.c3_marca', not failed_any, OK if not failed_any else NO, SPEC + ', D8')

    # condition 4: the open's tension credit in release with the cube, at the end of the run
    credits = {s: osd[s]['open_tension_credit'] for s in seeds}
    hit_after_open = [s for s in seeds if osd[s]['windows']['0-499']['hits_open'] + sum(
        osd[s]['windows'][k]['hits_open'] for k in ('500-999', '1000-1999')) > 0]
    positive = [s for s in hit_after_open if (credits[s] or 0) > 0]
    facts.add('tenr.c4_faixa', credits, '%s a %s' % (signed(min(credits.values())), signed(max(credits.values()))),
              src + ': grab_open em release|h1, tensão, soma / agedCount, checkpoint do ep. 1999')
    facts.add('tenr.c4_positivas', positive, '%d de %d' % (len(positive), len(hit_after_open)), src)
    facts.add('tenr.c4_marca', len(positive) == len(hit_after_open), OK if len(positive) == len(hit_after_open) else NO,
              SPEC + ', D8')
    task_credits = [osd[s]['open_task_credit'] for s in seeds]
    facts.add('tenr.c4_task_faixa', task_credits, '%s a %s' % (signed(min(task_credits)), signed(max(task_credits))),
              src + ': o mesmo, componente da Task')
    passed = sum(1 for k in ('tenr.c1_marca', 'tenr.c2_marca', 'tenr.c3_marca', 'tenr.c4_marca')
                 if facts.facts[k]['valor'])
    facts.add('tenr.passou', passed, '%d das 4' % passed, src)

    # comparison: successes per seed (bars) and per window of 500 (summed)
    top = max(max(w(osd, s, 'successes'), w(esq, s, 'successes')) for s in seeds)
    for s in seeds:
        for name, arm in (('osd', osd), ('esq', esq)):
            value = w(arm, s, 'successes')
            facts.add('tenr.suc_%s_s%s' % (name, s), value, sf.fmt_number(value), src)
            facts.add('tenr.h_suc_%s_s%s' % (name, s), value, '%.1f%%' % (100.0 * value / top), 'altura da barra')
    blocks = ['0-499', '500-999', '1000-1499', '1500-1999']
    facts.add('tenr.bloco_tam', 500, '500', 'resultado.py: janelas de 500 episódios')
    top = max(sum(w(arm, s, 'successes', b) for s in seeds) for b in blocks for arm in (osd, esq))
    for i, b in enumerate(blocks):
        facts.add('tenr.bloco_eixo_%d' % i, b, b.replace('-', '–'), 'janela')
        for name, arm in (('osd', osd), ('esq', esq)):
            value = sum(w(arm, s, 'successes', b) for s in seeds)
            facts.add('tenr.bloco_%s_%d' % (name, i), value, sf.fmt_number(value), src + ', eps. ' + b)
            facts.add('tenr.h_bloco_%s_%d' % (name, i), value, '%.1f%%' % (100.0 * value / top), 'altura da barra')
    for name, arm in (('osd', osd), ('esq', esq)):
        carried = sum(w(arm, s, 'transports') * 10.0 for s in seeds)     # per 100 -> in 1000 eps
        rate = total[name] / carried
        facts.add('tenr.conv_%s' % name, rate, '~' + sf.fmt_percent(rate),
                  src + ': sucessos / episódios com transporte (transportes a cada 100 × 10), eps. ' + read)

    # predictions (spec TEN-01, Previsões)
    for name, arm in (('osd', osd), ('esq', esq)):
        opens = sum(w(arm, s, 'opens') for s in seeds)
        facts.add('tenr.aberturas_%s' % name, opens, sf.fmt_number(opens), src + ': solturas no release por grab_open')
        early = sum(w(arm, s, 'opens', '0-499') for s in seeds)
        facts.add('tenr.aberturas_cedo_%s' % name, early, sf.fmt_number(early), src + ': o mesmo, eps. 0–499')
        hits = sum(w(arm, s, 'hits') for s in seeds)
        releases = sum(w(arm, s, 'releases') for s in seeds)
        facts.add('tenr.quiques_por_suc_%s' % name, (releases - hits) / hits,
                  sf.fmt_number((releases - hits) / hits, 2), src + ': (solturas no release − acertos) / acertos')
        heights = [w(arm, s, 'open_height') for s in seeds]
        m = sum(heights) / len(heights)
        facts.add('tenr.altura_%s' % name, m, sf.fmt_number(m, 1) + ' cm', src + ': altura do cubo ao abrir, média das seeds')
    lower = [s for s in seeds if w(osd, s, 'open_height') < w(esq, s, 'open_height')]
    facts.add('tenr.altura_mais_baixa', lower, '%d de %d' % (len(lower), len(seeds)), src)
    opens_more = facts.facts['tenr.aberturas_osd']['valor'] > facts.facts['tenr.aberturas_esq']['valor'] and \
        facts.facts['tenr.aberturas_cedo_osd']['valor'] > facts.facts['tenr.aberturas_cedo_esq']['valor']
    facts.add('tenr.prev_abre_marca', opens_more, OK if opens_more else NO, 'mais aberturas, e mais nos eps. 0–499')
    higher = facts.facts['tenr.altura_osd']['valor'] > facts.facts['tenr.altura_esq']['valor']
    facts.add('tenr.prev_altura_marca', higher, OK if higher else NO, 'altura média maior')
    more_bounces = facts.facts['tenr.quiques_por_suc_osd']['valor'] > facts.facts['tenr.quiques_por_suc_esq']['valor']
    facts.add('tenr.prev_quiques_marca', more_bounces, OK if more_bounces else NO, 'quiques por sucesso maiores')
    others = sorted(w(osd, s, 'successes') for s in seeds if s not in ('6', '9'))
    facts.add('tenr.outras_min', others[0], sf.fmt_number(others[0]), src + ': a seed mais baixa fora a s6 e a s9')
    facts.add('tenr.outras_faixa', others, sf.fmt_number_range(others[0], others[-1]), src)
    for s in ('6', '9'):
        rose = w(osd, s, 'successes') >= others[0]
        facts.add('tenr.prev_s%s_marca' % s, rose, OK if rose else NO, 'chega à faixa das outras seeds')
    same_start = all(not facts.facts['tenr.c3_%s_piores' % f]['valor'] for f in worse_than)
    facts.add('tenr.prev_comeco_marca', same_start, OK if same_start else NO, 'nenhuma seed pior que o gêmeo no começo')
    facts.add('tenr.prev_suc_marca', facts.facts['tenr.c1_marca']['valor'], facts.facts['tenr.c1_marca']['texto'],
              'a condição 1')

    # condition 3 up close: s5 and s9, before the both arm's first success and by window
    for s in ('5', '9'):
        before = {name: arm[s]['antes'] for name, arm in (('osd', osd), ('esq', esq))}
        last = before['osd']['last']
        facts.add('tenr.s%s_antes_janela' % s, last, '0–%d' % last, src + ': até o 1º sucesso do os dois')
        facts.add('tenr.s%s_primeiro' % s, osd[s]['firstSuccess'], sf.fmt_number(osd[s]['firstSuccess']), src)
        for name in before:
            for field in ('reach', 'transports'):
                facts.add('tenr.s%s_antes_%s_%s' % (s, name, field), before[name][field],
                          sf.fmt_number(before[name][field], decimals[field]), src + ': eps. 0–%d' % last)
            for i, b in enumerate(blocks):
                arm = osd if name == 'osd' else esq
                for field in ('reach', 'transports'):
                    facts.add('tenr.s%s_%s_%s_%d' % (s, name, field, i), w(arm, s, field, b),
                              sf.fmt_number(w(arm, s, field, b), decimals[field]), src + ', eps. ' + b)

    # R5: who receives the discharge, at the end of the run
    shares, reach_share = [], 0.0
    for s in seeds:
        by_habit = osd[s]['tension_by_habit']
        tot = sum(by_habit.values())
        shares.append(by_habit.get('grab_open', 0.0) / tot)
        reach_share += sum(v for g, v in osd[s]['tension_by_goal'].items() if g.startswith(('reach', 'grasp', 'transport')))
    facts.add('tenr.r5_open_faixa', shares, sf.fmt_percent_range(min(shares), max(shares)),
              src + ': parte da tensão (soma do checkpoint final) que está no grab_open')
    facts.add('tenr.r5_reach', reach_share, sf.fmt_number(reach_share), src + ': tensão em contextos reach, grasp e transport, 9 seeds')

    # the other arms also have a seed this slow (ENV-01 slides, resultado_2000.json, eps. 500-1999)
    with open(ENV01_RESULT, encoding='utf-8') as f:
        env01 = json.load(f)['arms']['controle']
    slowest = max(env01, key=lambda s: min(env01[s]['w'][k]['reach'] for k in env01[s]['w']))
    reaches = [env01[slowest]['w'][k]['reach'] for k in sorted(env01[slowest]['w'], key=int)]
    facts.add('tenr.base_lenta_seed', slowest, 's' + slowest, 'ENV-01, resultado_2000.json: a seed da base mais lenta em toda janela')
    facts.add('tenr.base_lenta_faixa', reaches, sf.fmt_number_range(min(reaches), max(reaches)),
              'ENV-01, resultado_2000.json: reach dela nos eps. 500–1999, janelas de 500')

    # the video: a success with the tension, by rule
    with open(RESULT_VIDEO, encoding='utf-8') as f:
        video = json.load(f)
    episode = video['episode']
    log = os.path.join(RUNS, os.path.basename(OSD), 's6', 'log.jsonl.gz')
    records = episode_pick.extract_episodes(log, {episode})[episode]
    levels = [r['drives']['tension'] for r in records if r.get('drives')]
    facts.add('tenr.video_ep', episode, 'ep. %d' % episode, 'media/osd_s6_sucesso.mp4.json (midia.sh)')
    facts.add('tenr.video_regra', video['rule'], video['rule'], 'media/osd_s6_sucesso.mp4.json (midia.sh)')
    facts.add('tenr.video_descarga', levels[-1], signed(levels[-1]), OSD + '/s6, ep. %d: a tensão do log antes do sucesso' % episode)
    let_go = episode_pick.release_over_pad_step(records)
    height = [r for r in records if r.get('step') == let_go][0]['obs']['derived']['cubeHeightAboveTable']
    facts.add('tenr.video_altura', height, sf.fmt_number(100 * height) + ' cm', OSD + '/s6, ep. %d: altura do cubo ao soltar' % episode)
    facts.add('tenr.video_seg', video['seconds'], sf.fmt_number(video['seconds'], 1) + ' s', 'media/osd_s6_sucesso.mp4.json')

    chart_facts(facts, osd, esq, seeds, src)

    for key in [k for k in facts.facts if k.startswith('tenr.') and k.endswith('_marca')]:
        facts.add(key[:-len('_marca')] + '_cls', facts.facts[key]['valor'],
                  'ok' if facts.facts[key]['valor'] else 'no', 'classe da marca')


def axis(values, step):
    """A round axis around the values, with a step of margin on each side: (low, high)."""
    low = step * math.floor(min(values) / step - 1)
    return max(0, low), step * math.ceil(max(values) / step + 1)


def dot_facts(facts, metric, osd, esq, limit, worse, decimals, step, src):
    """One row per seed of a dot chart (.dots): the twin's dot, the both arm's dot, the segment
    between them and the dashed limit; the both arm's dot is .fora when it is worse than the limit."""
    seeds = sorted(osd, key=int)
    low, high = axis(list(osd.values()) + list(esq.values()) + [limit], step)

    def x(value):
        return '%.1f%%' % (100.0 * (value - low) / (high - low))

    places = 0 if float(step).is_integer() else 1
    facts.add('tenr.d_%s_lo' % metric, low, sf.fmt_number(low, places), 'eixo')
    facts.add('tenr.d_%s_hi' % metric, high, sf.fmt_number(high, places), 'eixo')
    facts.add('tenr.d_%s_lim_x' % metric, limit, x(limit), 'posição do limite')
    for s in seeds:
        a, b = esq[s], osd[s]
        facts.add('tenr.d_%s_s%s_esq' % (metric, s), a, x(a), 'posição')
        facts.add('tenr.d_%s_s%s_osd' % (metric, s), b, x(b), 'posição')
        facts.add('tenr.d_%s_s%s_l' % (metric, s), min(a, b), x(min(a, b)), 'início do segmento')
        facts.add('tenr.d_%s_s%s_w' % (metric, s), abs(a - b), '%.1f%%' % (100.0 * abs(a - b) / (high - low)),
                  'largura do segmento')
        out = worse(b, limit)
        facts.add('tenr.d_%s_s%s_cls' % (metric, s), out, 'fora' if out else 'dentro', 'pior que o limite?')
        facts.add('tenr.d_%s_s%s_v' % (metric, s), b, sf.fmt_number(b, decimals), src + ' (o tema só mostra o rótulo fora do limite)')


def chart_facts(facts, osd, esq, seeds, src):
    """What the result charts draw: dots per seed (conditions 2 and 3), the open's credit per seed
    (condition 4), the slow seeds before the first success, and the seed 6 videos."""
    read = '1000-1999'

    def w(arm, s, field):
        return arm[s]['windows'][read][field]

    def per_seed(arm, field, scale=1.0):
        return {s: w(arm, s, field) * scale for s in seeds}

    dot_facts(facts, 'drops', per_seed(osd, 'drops', 0.1), per_seed(esq, 'drops', 0.1),
              facts.facts['tenr.c2_limite']['valor'], lambda a, b: a > b, 1, 0.5, src)
    for metric, worse, step in (('reach', lambda a, b: a > b, 5), ('grasps', lambda a, b: a < b, 5),
                                ('transports', lambda a, b: a < b, 5)):
        dot_facts(facts, metric, per_seed(osd, metric), per_seed(esq, metric),
                  facts.facts['tenr.c3_%s_limite' % metric]['valor'], worse, 0 if metric == 'reach' else 1, step, src)
    bad = sorted(set(facts.facts['tenr.c3_reach_piores']['valor']) | set(facts.facts['tenr.c3_transports_piores']['valor'])
                 | set(facts.facts['tenr.c3_grasps_piores']['valor']), key=int)
    facts.add('tenr.c3_seeds', bad, ' e '.join('s%d' % int(s) for s in bad), src + ': seeds fora de algum limite da condição 3')

    # condition 4: the open's credit in release with the cube, tension and Task, per seed
    top = max(osd[s]['open_tension_credit'] for s in seeds)
    for s in seeds:
        for name, field in (('ten', 'open_tension_credit'), ('task', 'open_task_credit')):
            value = osd[s][field]
            facts.add('tenr.c4_%s_s%s' % (name, s), value, signed(value), src + ': grab_open em release|h1, soma / agedCount')
            facts.add('tenr.h_c4_%s_s%s' % (name, s), value, '%.1f%%' % (100.0 * max(0.0, value) / top), 'altura da barra')

    # the slow seeds before the both arm's first success: bars
    for field in ('reach', 'transports'):
        values = {(s, name): arm[s]['antes'][field] for s in ('5', '9') for name, arm in (('osd', osd), ('esq', esq))}
        top = max(values.values())
        for (s, name), value in values.items():
            facts.add('tenr.h_s%s_antes_%s_%s' % (s, name, field), value, '%.1f%%' % (100.0 * value / top), 'altura da barra')

    # seed 6: how often each arm got the cube to the pad and hit, and the two videos by one rule
    for name, arm in (('osd', osd), ('esq', esq)):
        carried = round(w(arm, '6', 'transports') * 10)
        facts.add('tenr.s6_pad_%s' % name, carried, sf.fmt_number(carried), src + ': episódios da s6 com transporte (a cada 100 × 10)')
    for name, batch, sidecar in (('esq', ESQ_S49, PAD_VIDEO_ESQ), ('osd', OSD, PAD_VIDEO_OSD)):
        with open(sidecar, encoding='utf-8') as f:
            video = json.load(f)
        episode = video['episode']
        log = os.path.join(RUNS, os.path.basename(batch), 's6', 'log.jsonl.gz')
        records = episode_pick.extract_episodes(log, {episode})[episode]
        opened = episode_pick.release_over_pad_step(records)
        success = any((r.get('episode_summary') or {}).get('success') for r in records if r.get('done'))
        holding = [r for r in records if r.get('obs')][-1]['obs']['innerSense']['gripper']['isHolding']
        # the caption says what happens: the twin holds the cube to the end, the both arm opens and misses
        expected = (opened is None and holding and not success) if name == 'esq' else (opened is not None and not success)
        if not expected:
            raise SystemExit('%s s6 ep. %d: o vídeo não mostra o que a legenda diz' % (name, episode))
        facts.add('tenr.pad_video_%s_ep' % name, episode, 'ep. %d' % episode, os.path.basename(sidecar) + ' (midia.sh)')
        facts.add('tenr.pad_video_%s_regra' % name, video['rule'], video['rule'], os.path.basename(sidecar) + ' (midia.sh)')


def face_facts(facts):
    """Seeds 5 and 9 of the "both" arm up close (cara.py -> cara.json): where the episode goes, how
    the cube is lost, and the two videos, each checked against what its caption says."""
    with open(FACE, encoding='utf-8') as f:
        face = json.load(f)
    src = E61 + ' · cara.py → cara.json, eps. 1000–1999'
    with open(os.path.join(RUNS, os.path.basename(OSD), 's5', 'agent.json'), encoding='utf-8') as f:
        limit = json.load(f)['bridge']['stepLimit']
    facts.add('tenr.passos_ep', limit, sf.fmt_number(limit), OSD + '/s5/agent.json: bridge.stepLimit')
    for s in ('5', '9'):
        for name, arm in (('osd', 'os_dois'), ('esq', 'so_esquecimento')):
            e = face['arms'][arm][s]
            reach, hold = e['grasp_goal_median'], e['hold_median']
            key = 'tenr.cara_s%s_%s_' % (s, name)
            facts.add(key + 'chega', reach, sf.fmt_number(reach), src + ': passo em que o goal vira grasp (mediana)')
            facts.add(key + 'segura', hold, sf.fmt_number(hold), src + ': 1º passo com o cubo na mão (mediana)')
            facts.add(key + 'sobra', limit - hold, sf.fmt_number(limit - hold), src + ': passos que sobram depois de segurar')
            facts.add(key + 'tl_a', reach, '%.1f%%' % (100.0 * reach / limit), 'largura do trecho')
            facts.add(key + 'tl_b', hold - reach, '%.1f%%' % (100.0 * (hold - reach) / limit), 'largura do trecho')
            facts.add(key + 'tl_c', limit - hold, '%.1f%%' % (100.0 * (limit - hold) / limit), 'largura do trecho')
            for field in ('grasped', 'carried', 'timed_out_holding', 'recover_letgo_events',
                          'recover_letgo_episodes', 'recover_letgo_collision'):
                facts.add(key + field, e[field], sf.fmt_number(e[field]), src)
    osd5 = face['arms']['os_dois']['5']['open_in_recover']
    facts.add('tenr.cara_s5_abrir_seg', osd5['mean']['safety'], signed(osd5['mean']['safety']),
              E61 + ' · cara.json: grab_open em recover com o cubo, Segurança, soma / agedCount, checkpoint final')
    facts.add('tenr.cara_s5_abrir_ten', osd5['mean']['tension'], signed(osd5['mean']['tension']), 'o mesmo, tensão')
    facts.add('tenr.cara_s5_abrir_task', osd5['mean']['task'], signed(osd5['mean']['task']), 'o mesmo, Task')
    esq5 = face['arms']['so_esquecimento']['5']['open_in_recover']['count']
    facts.add('tenr.cara_s5_esq_abrir_n', esq5, sf.fmt_number(esq5), 'cara.json: execuções do mesmo abrir no gêmeo, a corrida toda')

    for s, sidecar in FACE_VIDEOS.items():
        with open(sidecar, encoding='utf-8') as f:
            video = json.load(f)
        episode = video['episode']
        log = os.path.join(RUNS, os.path.basename(OSD), 's' + s, 'log.jsonl.gz')
        records = episode_pick.extract_episodes(log, {episode})[episode]
        steps = [r for r in records if r.get('obs')]
        end = steps[-1]['obs']
        if s == '5':        # the caption: it lets go in recover, away from the pad
            drop = episode_pick.drop_away_step(records)
            before = [r for r in steps if r['step'] == drop - 1][0]
            if before.get('goal') != 'recover':
                raise SystemExit('s5 ep. %d: o cubo não cai no recover' % episode)
        else:               # the caption: it holds the cube late and the time runs out away from the pad
            if not (end['innerSense']['gripper']['isHolding'] and end['derived']['cubeToPadXY'] > 0.05):
                raise SystemExit('s9 ep. %d: o episódio não acaba com o cubo na mão, longe do pad' % episode)
            hold = next(r['step'] for r in steps if r['obs']['innerSense']['gripper']['isHolding'])
            facts.add('tenr.cara_video_s9_segura', hold, sf.fmt_number(hold), sidecar + ': 1º passo com o cubo na mão')
        facts.add('tenr.cara_video_s%s_ep' % s, episode, 'ep. %d' % episode, os.path.basename(sidecar) + ' (midia.sh)')
        facts.add('tenr.cara_video_s%s_regra' % s, video['rule'], video['rule'], os.path.basename(sidecar) + ' (midia.sh)')
        facts.add('tenr.cara_video_s%s_fim_pad' % s, end['derived']['cubeToPadXY'],
                  sf.fmt_number(100 * end['derived']['cubeToPadXY']) + ' cm', 'distância do cubo ao pad no fim do episódio')


def main():
    facts = sf.FactSheet()
    for key, text, source in MANUAL:
        facts.add_manual(key, text, source)
    episode_facts(facts)
    rule_facts(facts)
    result_facts(facts)
    face_facts(facts)
    facts.write(os.path.join(HERE, 'fatos.json'), 'python3 slides/mudancas/2026-11-16-ten-01/fatos.py')
    for key, fact in facts.facts.items():
        print('%-24s %s' % (key, fact['texto']))


if __name__ == '__main__':
    main()

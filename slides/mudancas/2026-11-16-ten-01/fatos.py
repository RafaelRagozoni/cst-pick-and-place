"""Facts of the TEN-01 slides (vault spec TEN-01, "A tensão de terminar"): every number the slides
show, with its source.

    bash slides/mudancas/2026-11-16-ten-01/midia.sh          # first: the episodes come from the sidecars
    python3 slides/mudancas/2026-11-16-ten-01/fatos.py       # -> fatos.json beside this file

Slides of a spec (nothing run with the tension yet). The tension is not implemented, so it is
computed here from the Task level each step logged, by the spec's rule (D2): 1 minus the lowest Task
level so far in the episode, and 0 at success. The episodes are the ones midia.sh picked by rule, in
seed 1 of the ENV-01 "forgetting only" arm, the twin of the "both" arm up to its first success.

What the slides compare comes from the spec's arithmetic over the credit rules (score = sum of drive
level x the habit's credit in that drive), with the open's +0.22 / -0.78 of entry 52 and each seed's
fraction of opens that ended in a success of entry 59. Those inputs are typed by hand, marked manual,
citing where.
"""
import json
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
BOUNCE_VIDEO = os.path.join(HERE, 'media', 'esq_s1_quique.mp4.json')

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


def main():
    facts = sf.FactSheet()
    for key, text, source in MANUAL:
        facts.add_manual(key, text, source)
    episode_facts(facts)
    rule_facts(facts)
    facts.write(os.path.join(HERE, 'fatos.json'), 'python3 slides/mudancas/2026-11-16-ten-01/fatos.py')
    for key, fact in facts.facts.items():
        print('%-24s %s' % (key, fact['texto']))


if __name__ == '__main__':
    main()

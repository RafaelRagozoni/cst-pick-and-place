"""Facts of the VAL-01 slides (vault spec VAL-01, "O estado da garra e o valor do contexto"): every
number the slides show, with its source.

    bash slides/mudancas/2026-12-08-val-01/midia.sh          # first: the episode comes from the sidecar
    python3 slides/mudancas/2026-12-08-val-01/contas.py      # the arithmetic of the spec (contas.json)
    python3 slides/mudancas/2026-12-08-val-01/fatos.py       # -> fatos.json beside this file

Slides of a spec: nothing has run with VAL-01 yet. The problem's numbers were measured on 08/12 over the
36 TEN-01 logs and checkpoints (code_notes entry 65); they are typed here by hand, marked manual,
citing the entry. The values of "fechar" and of the wrist with the context value come from contas.json,
computed by contas.py over the same logs. The replayed episode is read from its log.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, '..', '..', '..', 'tools')
sys.path.insert(0, TOOLS)
import runlog                                   # noqa: E402
import slide_facts as sf                        # noqa: E402

SPEC = 'spec VAL-01 (vault Rafael/Specs)'
E65 = 'code_notes entrada 65'
RUNS = os.environ.get('SIM_RUNS', os.path.expanduser('~/Mestrado/Simulation/runs'))
DOIS = '2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois'
VIDEO = os.path.join(HERE, 'media', 'dois_s1_sem_pegar.mp4.json')
CONTAS = os.path.join(HERE, 'contas.json')

LAMBDA, TRACE_FLOOR = 0.5, 0.01                 # Config.lambda, Config.traceFloor
GRASP_WAIT = 16                                 # ticks from "fechar" to the grasp, median (entry 65, item 2)

MANUAL = [
    ('val.pegada', '29–44%', E65 + ': episódios com pegada, por estratégia, eps. 0–1999 (as quatro do TEN-01)'),
    ('val.chega', '~94%', E65 + ', item 1: episódios em que a mão chega a ≤ 5 cm do cubo, eps. 1500–1999'),
    ('val.espera', '~16', E65 + ', item 2: ticks do comando de fechar até a pegada, mediana'),
    ('val.n_pegadas', '7.389', E65 + ', item 2: pegadas medidas'),
    ('val.tick', '50 ms', 'tools/replay.py: 1× = 20 passos/s'),
    ('val.passo_fechar', '4–5', E65 + ', item 6: duração mediana do passo de fechar, em ticks'),
    ('val.pulso_escolhas', '77–84%', E65 + ', item 4: escolhas de giro do pulso no goal grasp, episódios que chegam e não pegam'),
    ('val.cred_pulso', '−0,0002 a −0,0004', E65 + ', item 5: crédito médio de Task por execução, pulso, ep. 2000'),
    ('val.cred_fechar', '−0,0014 a −0,0035', E65 + ', item 5: o mesmo, fechar'),
    ('val.pegada_task', '~0,02', E65 + ', item 7: queda do nível da Task na pegada (0,61 → 0,59)'),
    ('val.fecha_vazio', '13–18%', SPEC + ', prior art (G1): fechamentos perto do cubo que acabam fechados no vazio'),
    ('val.v0_lambda', '0,87', SPEC + ', prior art (V0): λ para o rastro chegar à pegada'),
    ('val.v0_fracao', '~10%', SPEC + ', prior art (V0): o que o fechar receberia da pegada'),
    ('val.larg_aberta', '10,5 cm', 'grasp_rule.py / ' + SPEC + ', A regra: abertura da garra aberta'),
    ('val.larg_cubo', '~5 cm', 'o mesmo: abertura com os dedos no cubo'),
    ('val.larg_vazia', '0,45 cm', 'o mesmo: abertura da garra fechada sem nada'),
    ('val.limiar', '2 cm', SPEC + ', D6: fechada no vazio = dedos a ≤ 2 cm'),
    ('val.n_seeds', '9', SPEC + ', D3: seeds por bateria'),
    ('val.n_eps', '2000', SPEC + ', D3: episódios por seed'),
    ('val.fumaca', '1 seed × 200 episódios', SPEC + ', Testing: fumaça de cada variante'),
    ('val.horas', '~8 h', SPEC + ', Testing: tempo de cada bateria, seeds em paralelo'),
    ('val.passos_ep', '~150', SPEC + ', R6: passos por episódio, mediana 151 ("os dois", seeds 1–3, eps. 1500–1999)'),
    ('val.limite', '500', 'Config: ticks por episódio'),
    ('val.timeout', '85–88%', SPEC + ', R6: episódios que acabam no limite de ticks'),
    ('val.acerta_depois', '42%', SPEC + ', R4: dos que pegam, os que acertam, "os dois"'),
    ('val.acerta_depois_base', '2%', SPEC + ', R4: o mesmo, base'),
]


def signed(value, decimals=3):
    return ('+' if value >= 0 else '−') + sf.fmt_number(abs(value), decimals)


def trace_facts(facts):
    vanish = math.ceil(math.log(TRACE_FLOOR) / math.log(LAMBDA))
    facts.add('val.lambda', LAMBDA, sf.fmt_number(LAMBDA, 1), 'Config.lambda')
    facts.add('val.piso', TRACE_FLOOR, sf.fmt_number(TRACE_FLOOR, 2), 'Config.traceFloor')
    facts.add('val.rastro_some', vanish, str(vanish),
              'menor k com λ^k < piso: o rastro de um hábito some depois de k ciclos')
    weight = LAMBDA ** GRASP_WAIT
    facts.add('val.rastro_pegada', weight, sf.fmt_number(weight, 5),
              'λ^%d: o peso do fechar quando a pegada chega (entrada 65, item 6)' % GRASP_WAIT)


def contas_facts(facts):
    with open(CONTAS) as handle:
        contas = json.load(handle)
    source = 'contas.json (contas.py): queda da Task do tick até o fim do episódio, goal grasp, garra aberta, mão a ≤ 5 cm, eps. 1500–1999'
    for arm, short in (('base', 'base'), ('os_dois', 'dois')):
        values = {}
        for habit in ('fechar', 'pulso'):
            count, task, tension = contas[arm]['aberta|' + habit]
            values[habit] = task / count
            facts.add('val.mc_%s_%s' % (short, habit), task / count, signed(task / count), source + ', ' + arm)
            facts.add('val.mc_%s_%s_n' % (short, habit), count, sf.fmt_number(count), source + ', ticks, ' + arm)
            if tension:
                facts.add('val.mc_%s_%s_ten' % (short, habit), tension / count, signed(tension / count),
                          source.replace('queda da Task', 'descarga da tensão') + ', ' + arm)
        ratio = values['fechar'] / values['pulso']
        facts.add('val.mc_%s_vezes' % short, ratio, '%s×' % sf.fmt_number(ratio, 0), 'fechar / pulso, ' + arm)
        top = max(values.values())
        for habit, value in values.items():
            facts.add('val.mc_%s_%s_h' % (short, habit), value, '%.1f%%' % (100 * value / top), 'largura da barra')


def episode_facts(facts):
    with open(VIDEO) as handle:
        video = json.load(handle)
    episode, seed = video['episode'], video['seed']
    facts.add('val.sp_ep', episode, 'ep. %d' % episode, 'media/dois_s1_sem_pegar.mp4.json (midia.sh)')
    facts.add('val.sp_regra', video['rule'], video['rule'], 'media/dois_s1_sem_pegar.mp4.json (midia.sh)')
    stills = video['stills']
    facts.add('val.sp_chegou', stills[0]['step'], 'tick %d' % stills[0]['step'], 'quadro 1: o tick em que chegou ao cubo')
    gap = stills[1]['step'] - stills[0]['step']
    facts.add('val.sp_depois', gap, '%d ticks depois' % gap, 'quadro 2: ' + stills[1]['spec'])
    facts.add('val.sp_fim', stills[2]['step'], 'tick %d' % stills[2]['step'], 'quadro 3: o último tick')
    log = os.path.join(RUNS, DOIS, seed, 'log.jsonl.gz')
    grasp_ticks = wrist = wrist_open = closings = 0
    was_open = None
    for record in runlog.records(log):
        if record['episode'] < episode:
            continue
        if record['episode'] > episode or record.get('done'):
            break
        gripper = record['obs']['innerSense']['gripper']
        if was_open and not gripper['commanded_open'] and record['obs']['derived']['eefToCube'] <= 0.1:
            closings += 1
        was_open = gripper['commanded_open']
        if record.get('goal') != 'grasp':
            continue
        grasp_ticks += 1
        if (record.get('habit_id') or '').startswith('move_j5'):
            wrist += 1
            wrist_open += gripper['commanded_open']
    source = '%s/%s, ep. %d' % (DOIS, seed, episode)
    facts.add('val.sp_grasp_ticks', grasp_ticks, str(grasp_ticks), source + ': ticks no goal grasp')
    facts.add('val.sp_pulso', wrist / grasp_ticks, sf.fmt_percent(wrist / grasp_ticks),
              source + ': fração desses ticks girando o pulso')
    facts.add('val.sp_pulso_aberta', wrist_open, str(wrist_open), source + ': ticks girando o pulso com a garra aberta')
    facts.add('val.sp_fechou', closings, str(closings),
              source + ': vezes que a garra passou de aberta a fechar com a mão a ≤ 10 cm do cubo')


def main():
    facts = sf.FactSheet()
    for key, text, source in MANUAL:
        facts.add_manual(key, text, source)
    trace_facts(facts)
    contas_facts(facts)
    episode_facts(facts)
    facts.write(os.path.join(HERE, 'fatos.json'), 'slides/mudancas/2026-12-08-val-01/fatos.py')


if __name__ == '__main__':
    main()

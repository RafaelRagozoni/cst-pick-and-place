"""Facts of the slides of the MAC-01 amendment 1 (vault spec MAC-01, section "Emenda 1", decisions
E1–E8): every number the slides show, with its source.

    python3 slides/mudancas/2026-11-06-mac-01-emenda/fatos.py       # -> fatos.json beside this file

A deck of its own, outside the weekly meeting: one slide per decision. The numbers were measured on
2026-11-06 with one-off scripts over the 2026-11-03 exploratory runs and checkpoints
(runs/2026-11-03_1242_C0_ucb-0.1_lp_macro-{copy,sum}) and the C4 batch of the amended P1, and written
into the spec, decision by decision; here they are typed by hand, marked manual, citing the spec
section. The pass-test numbers of E8 are tools/macro_report.py --window 400 499 --seeds 1 2 3 at
e995493 (the terminal-collision fix). Examples marked "ilustrativo" are illustrations, not data.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import slide_facts as sf                        # noqa: E402

SPEC = 'spec MAC-01 (vault Rafael/Specs), emenda 1'

# (key, text, source)
MANUAL = [
    # the problem (entries 42, 44, 45)
    ('em1.garra_ticks', '74–80%', 'code_notes entrada 42, "Em 30 segundos" (soma s1 e s3)'),
    ('em1.travou_eps', '478', 'code_notes entrada 42 (cópia s1)'),
    ('em1.reach_soma', '407 / 173 / 356', 'code_notes entrada 42; macro_report, eps. 400–499'),
    ('em1.reach_c4', '93 / 95 / 100', 'code_notes entrada 42; macro_report, eps. 400–499'),

    # E1
    ('em1.e1_passos', '19', SPEC + ', E1 (macro_reach_8, soma s1, checkpoint)'),
    ('em1.e1_trocas', '9', SPEC + ', E1 (macro_reach_8: comandos da garra)'),
    ('em1.e1_ticks_hoje', '~440', SPEC + ', E1 (estimativa pelos comandos)'),
    ('em1.e1_ticks_garra', '~390', SPEC + ', E1 (estimativa pelos comandos)'),
    ('em1.e1_ticks_depois', '~27', SPEC + ', E1 (giro líquido de 31° a 0,4 rad/s)'),
    ('em1.e1_garra_tick', '~43', 'code_notes entrada 42'),
    ('em1.e1_grasp_hoje', '~89', SPEC + ', E1 (macro_grasp_5, soma s1)'),
    ('em1.e1_grasp_depois', '~87', SPEC + ', E1 (macro_grasp_5 com a garra pelo efeito)'),
    ('em1.e1_paralelo', '~390', SPEC + ', E1 (as 9 trocas, cada uma junto do giro vizinho)'),
    ('em1.e1_previsao', 'menos de ~50', SPEC + ', E8, previsões'),

    # E2
    ('em1.e2_macro', '0,325', SPEC + ', E2 (macro_reach_8, Task por execução, soma s1)'),
    ('em1.e2_macro_ticks', '~408', SPEC + ', E2 (ticks por execução, eps. 400–499)'),
    ('em1.e2_primitivo', '0,003', SPEC + ', E2 (move_j1_neg, contexto inicial do reach)'),
    ('em1.e2_copia', '0,112', SPEC + ', E2 (cópia s1, macro_reach_1)'),
    ('em1.e2_grasp_exec', '0,045', SPEC + ', E2 (macro_grasp_3, soma s1)'),
    ('em1.e2_grasp_tick', '0,0010', SPEC + ', E2 (0,045 ÷ ~45 ticks)'),
    ('em1.e2_grasp_unidade', '0,022', SPEC + ', E2 (0,045 ÷ 2 unidades)'),
    ('em1.e2_giro', '0,005', SPEC + ', E2 (move_j1_neg, contexto do macro_grasp_3)'),
    ('em1.e2_copia_unidade', '0,0004', SPEC + ', E2 (cópia s1: 0,112 ÷ 314 unidades)'),
    ('em1.e2_origem_ticks', '498', SPEC + ', E2 / R9 (trecho de origem da cópia s1)'),

    # E3
    ('em1.e3_antes', '26,00°', SPEC + ', E3 (macro_transport_1, j0)'),
    ('em1.e3_depois', '25,92°', SPEC + ', E3 (macro_transport_2, j0)'),
    ('em1.e3_trocas', '4', SPEC + ', E3 (soma s1)'),
    ('em1.e3_ran', '2.204', SPEC + ', E3 (exists + repeated de execuções completas, soma, 3 seeds)'),
    ('em1.e3_tolerancia', '0,1°', SPEC + ', E3 (alternativa descartada)'),
    ('em1.e3_corte', '0,5°', SPEC + ', E3 (ilustrativo)'),

    # E4
    ('em1.e4_a', '5 passos e 119 ticks → 9 passos e 9 ticks', SPEC + ', E4 (macro_reach_7, ep. 24)'),
    ('em1.e4_b', '11 passos e 12 ticks → 8 passos e 65 ticks', SPEC + ', E4 (macro_reach_3, ep. 23)'),
    ('em1.e4_c', '24 ticks → 23 ticks', SPEC + ', E4 (macro_grasp_3)'),
    ('em1.e4_c_vezes', '233', SPEC + ', E4 (soma s1)'),
    ('em1.e4_discordam', '~10%', SPEC + ', E4 (272 de 2.673 decisões, 6 corridas)'),

    # E5
    ('em1.e5_exists', '7', SPEC + ', E5 (6 corridas, fora das execuções completas)'),

    # E6 (the table is illustrative; the streak is data)
    ('em1.e6_raro', '0,04%', SPEC + ', E6 (passos de 1° que travam)'),
    ('em1.e6_seguidos', '45', SPEC + ', E6 (C4 do P1, seed 1, ep. 1512, j2)'),
    ('em1.e6_normal', '0,95°', SPEC + ', E6 (ilustrativo)'),
    ('em1.e6_zero', '0°', SPEC + ', E6 (ilustrativo)'),
    ('em1.e6_meio', '0,5°', SPEC + ', E6 (ilustrativo)'),
    ('em1.e6_pedido', '1°', SPEC + ', E6 (ilustrativo)'),
    ('em1.e6_soma_hoje', '3°', SPEC + ', E6 (ilustrativo)'),
    ('em1.e6_soma_1', '1,45°', SPEC + ', E6 (ilustrativo)'),
    ('em1.e6_soma_2', '1,5°', SPEC + ', E6 (ilustrativo)'),
    ('em1.e6_soma_3', '1°', SPEC + ', E6 (ilustrativo)'),

    # E7
    ('em1.e7_fio', '0,18°', 'code_notes entrada 45 (cópia s2, j0)'),
    ('em1.e7_copia_s2', '483', SPEC + ', E7 (cópia s2, reach: cumpriu logo depois)'),
    ('em1.e7_soma_s3', '483', SPEC + ', E7 (soma s3, reach: cumpriu logo depois)'),
    ('em1.e7_ticks', '1', SPEC + ', E7 (mediana dos ticks até cumprir, nos quatro casos medidos)'),

    # E8 (macro_report at e995493, episodes 400–499)
    ('em1.e8_reach', '407 / 173 / 356', 'macro_report e995493, soma, eps. 400–499'),
    ('em1.e8_grasps', '100 / 0 / 100', 'macro_report e995493, soma, eps. 400–499'),
    ('em1.e8_transp', '98 / 0 / 0', 'macro_report e995493, soma, eps. 400–499'),
    ('em1.e8_colisoes', '13 / 0 / 296', 'macro_report e995493, soma, eps. 400–499'),
    ('em1.e8_lim_grasps', '48', SPEC + ', E8 (o pior dos 3 seeds do C4)'),
    ('em1.e8_lim_transp', '8', SPEC + ', E8 (o pior dos 3 seeds do C4)'),
    ('em1.e8_lim_colisoes', '535', SPEC + ', E8 (o pior dos 3 seeds do C4; entrada 46)'),
    ('em1.e8_n_seeds', '3', SPEC + ', E8 (seeds 1–3)'),
    ('em1.e8_episodios', '500', SPEC + ', E8 (--emax 500 --eref 500)'),
    ('em1.janela', '400–499', SPEC + ', E8 (a janela do critério)'),
    ('em1.e8_custo', '~70%', SPEC + ', E8 (seeds 1–5 em vez de 1–3)'),
]


RESULT = 'spec MAC-01, emenda 1, "Resultado das exploratórias da emenda" (entrada 51; macro_report d1b4c3d, eps. 400–499)'
# (key, text, source): the exploratory runs of 2026-11-06, runs/2026-11-06_2025_C0_ucb-0.1_lp_macro-*_emenda1
RESULTS = [
    ('r1.reach_soma', '27 / 18 / 29', RESULT),
    ('r1.reach_copia', '88 / 93 / 92', RESULT),
    ('r1.grasps_soma', '96 / 98 / 98', RESULT),
    ('r1.transp_soma', '81 / 94 / 98', RESULT),
    ('r1.colisoes_soma', '867 / 73 / 16', RESULT),
    ('r1.colisoes_s1', '867', RESULT),
    ('r1.ran_soma', '735 / 884 / 952', RESULT + ', eventos "ran"'),
    ('r1.trocas_1_unidade', '~15%', RESULT + ' (10 / 5 / 13 de 65 / 54 / 77 trocas da soma)'),
    ('r1.quase_soma', '≤ 1%', RESULT + ' (goal cumprido logo depois do macro)'),
    ('r1.quase_s1_transp', '10%', RESULT + ' (soma s1, transporte)'),
    ('r1.copia_s1_reach', '88', RESULT + ' (cópia s1)'),
    ('r1.primeiro_soma', '44 / 78 / 59', 'code_notes entrada 51 (1º episódio com sucesso)'),
    ('r1.primeiro_copia', '41 / 130 / 308', 'code_notes entrada 51'),
    ('r1.primeiro_c4', '194–741', 'code_notes entrada 42 (9 seeds do P1 da emenda do CRE-01, uma sem nenhum)'),
    ('r1.sucesso_soma', '0,19 / 0 / 0', 'code_notes entrada 51 (sucesso nos últimos 100 episódios)'),
    ('r1.sucesso_copia', '0 / 0 / 0', 'code_notes entrada 51'),
    ('r1.ultimos', '100', 'code_notes entrada 51 (a janela do sucesso: os últimos episódios da corrida)'),
    ('r1.altura', '~0,55 m', 'code_notes entrada 51 (cubo a z ≈ 1,27 m, pad a ~0,72 m)'),
    ('r1.abrir_vezes', '3', 'checkpoint da soma s2: grab_open em contextos de release com o cubo'),
    ('r1.abrir_task', '−0,115', 'checkpoint da soma s2: Task médio do grab_open no release com o cubo'),
    ('r1.giros_task', '−0,002 a −0,003', 'checkpoint da soma s2: move_j4_pos, move_j1_pos no release com o cubo'),
    ('r1.teto', '100', 'spec MAC-01, D10'),
    ('r1.abrir_ganho', '+0,22', 'checkpoints da soma: grab_open no release, sucesso (s2: +0,218 e +0,220)'),
    ('r1.abrir_perda', '−0,78', 'checkpoints da soma: grab_open no release, o cubo quicou para fora (−0,772, −0,783, −0,777)'),
    ('r1.empate', '~78%', 'acertos para o abrir valer zero: 0,22 p = 0,78 (1 − p)'),
    ('r1.quiques', '3 de 6', 'logs da soma, 3 seeds: aberturas no release de ~0,3 a 0,57 m em que o cubo saiu do pad'),
    ('r1.c4_s2_abrir', '10 de 13', 'C4 do P1, seed 2: aberturas no release com o cubo que acertaram'),
    ('r1.c4_s2_credito', '−0,061', 'checkpoint do C4 do P1, seed 2: grab_open em release|h1'),
    ('r1.recusas_soma', '630 / 760 / 319', RESULT + ', eventos "refused"'),
    ('r1.recusas_copia', '380 / 417 / 58', RESULT + ', eventos "refused"'),
    ('r1.colisoes_primitivos', '2.800', 'code_notes entrada 51 (soma s1, começos de colisão sob a Task)'),
    ('r1.colisoes_macros', '634', 'code_notes entrada 51 (soma s1)'),
    ('r1.colisoes_blocos', '253–867', 'code_notes entrada 51 (soma s1, por bloco de 100 episódios)'),
]
# reach ticks per seed, for the grouped bars (top of the axis: CHART_TOP ticks)
REACH = {'c4': (93, 95, 100), 'copia': (88, 93, 92), 'soma': (27, 18, 29)}
PREDICTED_REACH = 50
CHART_TOP = 110.0
VIDEO = os.path.join(HERE, 'media', 'soma_s2_release.mp4.json')


def main():
    facts = sf.FactSheet()
    for key, text, source in MANUAL + RESULTS:
        facts.add_manual(key, text, source)
    for series, values in REACH.items():
        for seed, value in enumerate(values, 1):
            facts.add('r1.reach_%s_s%d' % (series, seed), value, sf.fmt_number(value), RESULT)
            facts.add('r1.h_reach_%s_s%d' % (series, seed), value, '%.1f%%' % (100.0 * value / CHART_TOP),
                      'altura da barra: r1.reach_%s_s%d sobre %d ticks' % (series, seed, CHART_TOP))
    facts.add('r1.previsto_reach', PREDICTED_REACH, sf.fmt_number(PREDICTED_REACH), SPEC + ', E8, previsões')
    facts.add('r1.h_previsto_reach', PREDICTED_REACH, '%.1f%%' % (100.0 * PREDICTED_REACH / CHART_TOP),
              'posição da linha: r1.previsto_reach sobre %d ticks' % CHART_TOP)
    facts.add('r1.eixo_reach', CHART_TOP, sf.fmt_number(CHART_TOP), 'o topo do eixo do gráfico')
    with open(VIDEO, encoding='utf-8') as f:
        video = json.load(f)
    facts.add('r1.video_ep', video['episode'], 'ep. %d' % video['episode'], 'media/soma_s2_release.mp4.json (midia.sh)')
    facts.add('r1.video_regra', video['rule'], video['rule'], 'media/soma_s2_release.mp4.json (midia.sh)')
    facts.add('r1.video_vel', video['stride'], '%d×' % video['stride'], 'media/soma_s2_release.mp4.json, stride')
    facts.add('r1.video_transporte', video['fired']['transport'], 'tick %d' % video['fired']['transport'],
              'media/soma_s2_release.mp4.json, fired')
    facts.write(os.path.join(HERE, 'fatos.json'),
                'python3 slides/mudancas/2026-11-06-mac-01-emenda/fatos.py')
    for key, fact in facts.facts.items():
        print('%-24s %s' % (key, fact['texto']))


if __name__ == '__main__':
    main()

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


def main():
    facts = sf.FactSheet()
    for key, text, source in MANUAL:
        facts.add_manual(key, text, source)
    facts.write(os.path.join(HERE, 'fatos.json'),
                'python3 slides/mudancas/2026-11-06-mac-01-emenda/fatos.py')
    for key, fact in facts.facts.items():
        print('%-24s %s' % (key, fact['texto']))


if __name__ == '__main__':
    main()

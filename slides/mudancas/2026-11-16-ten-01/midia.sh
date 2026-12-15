#!/usr/bin/env bash
# Media of the TEN-01 slides (vault spec TEN-01, "A tensão de terminar"): replayed from the run logs,
# each episode chosen by a named rule that goes into the caption.
#   bash slides/mudancas/2026-11-16-ten-01/midia.sh        (SIM_RUNS: where the runs are)
# Then fatos.py, which reads the episodes and stills from the .json sidecars.
#
# The spec slides use runs without the tension (it was not implemented yet): they compute it from the
# Task level each step logged. Seed 1 of the "forgetting only" arm of ENV-01 is the twin of the
# "both" arm up to its first success.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../../../tools"
RUNS="${SIM_RUNS:-$HOME/Mestrado/Simulation/runs}"
ESQ="$RUNS/2026-11-10_2342_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento"
mkdir -p "$HERE/media"

# Problema: o abrir sobre o pad que não acerta (o cubo quica para fora): o 1º da seed 1
python3 "$TOOLS/video.py" episode "$ESQ/s1" --rule first-release-miss:0 --stride 2 \
    --title "Só esquecimento · seed 1" --out "$HERE/media/esq_s1_quique.mp4" \
    --stills grasp,transport,last --stills-prefix "$HERE/media/esq_s1_quique"

# Como funciona: um sucesso limpo, onde a tensão sobe e descarrega (o de menor energia da seed 1)
python3 "$TOOLS/video.py" episode "$ESQ/s1" --rule min-energy-success --stride 2 \
    --title "Só esquecimento · seed 1" --out "$HERE/media/esq_s1_sucesso.mp4" \
    --stills grasp,transport,last --stills-prefix "$HERE/media/esq_s1_sucesso"

# Resultado (lote "os dois", entrada 61): um sucesso com a tensão, na seed 6, a seed em que o gêmeo
# quase não acerta (o de menor energia da corrida inteira)
OSD="$RUNS/2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois"
python3 "$TOOLS/video.py" episode "$OSD/s6" --rule min-energy-success --stride 2 \
    --title "Os dois (esquecimento + tensão) · seed 6" --out "$HERE/media/osd_s6_sucesso.mp4" \
    --stills grasp,transport,last --stills-prefix "$HERE/media/osd_s6_sucesso"

# Resultado: o que cada braço faz ao chegar ao pad na seed 6, pela mesma regra nos dois (o último
# episódio da corrida que chega a levar ao pad). O gêmeo segura o cubo até o fim; os dois abrem.
TWIN49="$RUNS/2026-11-13_1327_C4_ucb-0.1_lp_forget0.999-0.001-10_env01-so-esquecimento-s4-9"
python3 "$TOOLS/video.py" episode "$TWIN49/s6" --rule last-with-stage:transport --stride 2 \
    --title "Gêmeo (só esquecimento) · seed 6" --out "$HERE/media/esq_s6_ultimo_pad.mp4" \
    --stills grasp,transport,last --stills-prefix "$HERE/media/esq_s6_ultimo_pad"
python3 "$TOOLS/video.py" episode "$OSD/s6" --rule last-with-stage:transport --stride 2 \
    --title "Os dois (esquecimento + tensão) · seed 6" --out "$HERE/media/osd_s6_ultimo_pad.mp4" \
    --stills grasp,transport,last --stills-prefix "$HERE/media/osd_s6_ultimo_pad"

# Resultado: a "cara" das duas seeds que falham na condição 3, nos últimos 500 episódios. A s5 larga
# o cubo no recover (a Segurança paga o abrir ali); a s9 pega tarde e o tempo acaba com o cubo na mão.
python3 "$TOOLS/video.py" episode "$OSD/s5" --rule first-drop-away:1500 --stride 2 \
    --title "Os dois · seed 5" --out "$HERE/media/osd_s5_larga.mp4" \
    --stills grasp,drop,last --stills-prefix "$HERE/media/osd_s5_larga"
python3 "$TOOLS/video.py" episode "$OSD/s9" --rule first-grasp-not-carried:1500 --stride 2 \
    --title "Os dois · seed 9" --out "$HERE/media/osd_s9_tarde.mp4" \
    --stills grasp,last --stills-prefix "$HERE/media/osd_s9_tarde"

#!/usr/bin/env bash
# Media of the TEN-01 slides (vault spec TEN-01, "A tensão de terminar"): replayed from the run logs,
# each episode chosen by a named rule that goes into the caption.
#   bash slides/mudancas/2026-11-16-ten-01/midia.sh        (SIM_RUNS: where the runs are)
# Then fatos.py, which reads the episodes and stills from the .json sidecars.
#
# The runs have no tension (it is not implemented yet): the slides compute it afterwards from the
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

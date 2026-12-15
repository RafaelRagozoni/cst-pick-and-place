#!/usr/bin/env bash
# Media of the ENV-01 slides (vault spec APR-01): replayed from the run logs, the episode chosen by a
# named rule that goes into the caption.
#   bash slides/mudancas/2026-11-10-env-01/midia.sh        (SIM_RUNS: where the runs are)
# Then fatos.py, which reads the episode and stride from the .json sidecar.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../../../tools"
RUNS="${SIM_RUNS:-$HOME/Mestrado/Simulation/runs}"
C4="$RUNS/2026-10-28_1803_C4_ucb-0.1_lp_P1"
mkdir -p "$HERE/media"

# Problema: o agente base leva o cubo até o pad e não abre a garra (o último episódio da seed 1
# que chegou ao release)
python3 "$TOOLS/video.py" episode "$C4/s1" --rule last-with-stage:transport --stride 2 \
    --title "Agente base (C4) · seed 1" --out "$HERE/media/c4_s1_release.mp4" \
    --stills grasp,transport,last --stills-prefix "$HERE/media/c4_s1"

# Resultado: com o esquecimento, o abrir volta e o cubo fica no pad (o 1º sucesso da seed 1 do braço
# esquecimento + grupo, que veio depois de 239 episódios sem abrir no release)
ESQ="$RUNS/2026-11-10_1015_C4_ucb-0.1_lp_forget0.999-0.001-10_capped_env01-esquecimento"
python3 "$TOOLS/video.py" episode "$ESQ/s1" --rule first-success --stride 2 \
    --title "Esquecimento + grupo · seed 1" --out "$HERE/media/esq_s1_sucesso.mp4" \
    --stills grasp,transport,last --stills-prefix "$HERE/media/esq_s1"

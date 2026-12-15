#!/usr/bin/env bash
# Media of the MAC-01 amendment's result slides (vault spec APR-01): replayed from the exploratory
# runs' logs, the episode chosen by a named rule that goes into the caption.
#   bash slides/mudancas/2026-11-06-mac-01-emenda/midia.sh        (SIM_RUNS: where the runs are)
# Then fatos.py, which reads the episode and stride from the .json sidecar.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../../../tools"
RUNS="${SIM_RUNS:-$HOME/Mestrado/Simulation/runs}"
SUM="$RUNS/2026-11-06_2025_C0_ucb-0.1_lp_macro-sum_emenda1"
mkdir -p "$HERE/media"

# O release que não acontece: o último episódio da seed 2 que chegou ao transporte
python3 "$TOOLS/video.py" episode "$SUM/s2" --rule last-with-stage:transport --stride 1 \
    --title "MAC-01 emenda · soma · seed 2" --out "$HERE/media/soma_s2_release.mp4" \
    --stills transport,last --stills-prefix "$HERE/media/soma_s2"

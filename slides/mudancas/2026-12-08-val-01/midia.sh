#!/usr/bin/env bash
# Media of the VAL-01 slides (vault spec VAL-01, "O estado da garra e o valor do contexto"): replayed
# from the TEN-01 "os dois" logs (forgetting + tension), the strategy VAL-01 builds on. Each episode is
# chosen by a named rule that goes into the caption.
#   bash slides/mudancas/2026-12-08-val-01/midia.sh        (SIM_RUNS: where the runs are)
# Then fatos.py, which reads the episode and stills from the .json sidecar.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../../../tools"
RUNS="${SIM_RUNS:-$HOME/Mestrado/Simulation/runs}"
DOIS="$RUNS/2026-11-16_1815_C4_ucb-0.1_lp_forget0.999-0.001-10_tension_ten01-os-dois"
mkdir -p "$HERE/media"

# Problema: chega ao cubo e não pega, na segunda metade da corrida (entrada 65 lê os eps. 1500-1999)
python3 "$TOOLS/video.py" episode "$DOIS/s1" --rule first-reach-not-grasped:1500 --stride 2 \
    --title "Os dois · seed 1" --out "$HERE/media/dois_s1_sem_pegar.mp4" \
    --stills reach,reach+60,last --stills-prefix "$HERE/media/dois_s1_sem_pegar"

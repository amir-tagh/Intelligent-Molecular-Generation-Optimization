#!/bin/bash
#SBATCH --job-name=V8_PKA
#SBATCH --partition=hpg-turin
#SBATCH --account=scripps-dept
#SBATCH --qos=scripps-dept
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=v8_pka_%j.out
#SBATCH --error=v8_pka_%j.err

set -euo pipefail

ROOT="${IMGO_ROOT:-/blue/mdisney/a.taghavi/REINVENT4}"
PY="${IMGO_PKA_PY:-/blue/mdisney/share/.conda/envs/cns_mpo/bin/python}"

cd "$ROOT"

export PYTHONPATH="$ROOT/scripts:${PYTHONPATH:-}"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=4
export MKL_NUM_THREADS=4

INPUT=${1:-results/v8/ADMET_Recovery_Test_128/ADMET_Predictions.csv}
OUT=${2:-results/v8/PKA_Recovery_Test_128}
BATCH=${3:-64}

mkdir -p "$OUT"

nvidia-smi

"$PY" -u -m v8.optimization.pka \
    --input "$INPUT" \
    --output "$OUT/ADMET_pKa.csv" \
    --checkpoint-dir "$OUT/checkpoints" \
    --batch-size "$BATCH" \
    --device cuda

#!/bin/bash
#SBATCH --job-name=V8_ADMET
#SBATCH --account=scripps-dept
#SBATCH --qos=scripps-dept
#SBATCH --partition=hpg-turin
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=v8_admet_%j.out
#SBATCH --error=v8_admet_%j.err

set -euo pipefail

ROOT="${IMGO_ROOT:-/blue/mdisney/a.taghavi/REINVENT4}"

cd "$ROOT"

PY="${IMGO_ADMET_PY:-/blue/mdisney/a.taghavi/admet_ai_env/bin/python}"

export PYTHONPATH="$ROOT/scripts:${PYTHONPATH:-}"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-4}
export MKL_NUM_THREADS=${SLURM_CPUS_PER_TASK:-4}

INPUT=${1:-results/v7/Tau_Production_1000/generation/combined_generated.csv}

OUT=${2:-results/v8/ADMET_Benchmark_8000}

BATCH=${3:-512}

test -s "$INPUT"

mkdir -p "$OUT"

echo "===== V8 ADMET BENCHMARK ====="
echo "Started: $(date)"
echo "Input: $INPUT"
echo "Output: $OUT"
echo "Batch size: $BATCH"

nvidia-smi

"$PY" -u -m v8.optimization.admet \
    --input "$INPUT" \
    --output "$OUT/ADMET_Predictions.csv" \
    --checkpoint-dir "$OUT/checkpoints" \
    --batch-size "$BATCH"

echo "===== V8 ADMET BENCHMARK COMPLETE ====="
echo "Finished: $(date)"


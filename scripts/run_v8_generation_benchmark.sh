#!/bin/bash
#SBATCH --job-name=V8_GEN_TEST
#SBATCH --account=scripps-dept
#SBATCH --qos=scripps-dept
#SBATCH --partition=hpg-turin
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=v8_generation_%j.out
#SBATCH --error=v8_generation_%j.err

set -euo pipefail

ROOT="${IMGO_ROOT:-/blue/mdisney/a.taghavi/REINVENT4}"
cd "$ROOT"

PY="${IMGO_REINVENT_PY:-/blue/mdisney/a.taghavi/reinvent4_env/bin/python}"

export PYTHONPATH="$ROOT/scripts:${PYTHONPATH:-}"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-4}
export MKL_NUM_THREADS=${SLURM_CPUS_PER_TASK:-4}

INPUT=${1:-inputs/Tau-hits.txt}
N=${2:-100}
OUT=${3:-results/v8/Generation_Benchmark_100}

shift "$(( $# < 3 ? $# : 3 ))"

echo "===== V8 GENERATION BENCHMARK ====="
echo "Input: $INPUT"
echo "Target per parent: $N"
echo "Output: $OUT"
echo "Started: $(date)"

nvidia-smi

"$PY" -u -m v8.generation.scaffold_libinvent \
    --input "$INPUT" \
    --num-molecules "$N" \
    --out "$OUT" \
    --model priors/libinvent.prior \
    --device cuda:0 \
    --qed-min 0.5 \
    --sa-max 4.0 \
    --sc-max 5.0 \
    --scscore-repo ./scscore \
    --scscore-model scscore/models/full_reaxys_model_1024bool/model.ckpt-10654.as_numpy.json.gz \
    --max-rounds 30 \
    --batch-size 512 \
    --min-samples 128 \
    --sampling-retries 5 \
    --minimum-recovery-batch 32 \
    --seed 42 \
    "$@"

echo "===== V8 GENERATION COMPLETE ====="
echo "Finished: $(date)"

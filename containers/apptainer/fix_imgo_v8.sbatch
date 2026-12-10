#!/bin/bash
#SBATCH --job-name=IMGO_Fix
#SBATCH --account=scripps-dept
#SBATCH --qos=scripps-dept
#SBATCH --partition=hpg-turin
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=fix_imgo_v8_%j.out
#SBATCH --error=fix_imgo_v8_%j.err

set -euo pipefail

cd /blue/mdisney/a.taghavi/REINVENT4/containers/build

export APPTAINER_CACHEDIR="$PWD/cache"
export APPTAINER_TMPDIR="${SLURM_TMPDIR:-$PWD/tmp}"

mkdir -p "$APPTAINER_TMPDIR"

echo "=== Verify original container ==="
sha256sum -c imgo_v8.0.0.sif.sha256

echo "=== Add system dependencies ==="

apptainer build --fakeroot \
    imgo_v8.0.0_fixed.sif \
    imgo_v8_system_fix.def

echo "=== Verify scientific imports ==="

apptainer test \
    --cleanenv \
    --containall \
    --no-mount hostfs,bind-paths,cwd \
    imgo_v8.0.0_fixed.sif

echo "=== Generate checksum ==="

sha256sum imgo_v8.0.0_fixed.sif \
    > imgo_v8.0.0_fixed.sif.sha256

ls -lh imgo_v8.0.0_fixed.sif*

echo "=== CONTAINER REPAIR COMPLETE ==="

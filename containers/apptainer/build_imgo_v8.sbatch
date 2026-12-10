#!/bin/bash
#SBATCH --job-name=IMGO_Build
#SBATCH --account=scripps-dept
#SBATCH --qos=scripps-dept
#SBATCH --partition=hpg-turin
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=build_imgo_v8_%j.out
#SBATCH --error=build_imgo_v8_%j.err

set -euo pipefail

BUILD=/blue/mdisney/a.taghavi/REINVENT4/containers/build

cd "$BUILD"

export APPTAINER_CACHEDIR="$BUILD/cache"
export APPTAINER_TMPDIR="${SLURM_TMPDIR:-$BUILD/tmp}"

mkdir -p "$APPTAINER_TMPDIR"

echo "=== Temporary storage ==="
df -h "$APPTAINER_TMPDIR"

AVAILABLE=$(df -Pk "$APPTAINER_TMPDIR" | awk 'END {print $4}')

if [ "$AVAILABLE" -lt 62914560 ]; then
    echo "ERROR: Less than 60 GiB of temporary space available"
    exit 1
fi

echo "=== Retrieve released source code ==="

if [ ! -d source/.git ]; then
    git clone --depth 1 --branch v8.0.0 \
        https://github.com/amir-tagh/Intelligent-Molecular-Generation-Optimization.git \
        source
fi

EXPECTED=2d9b00087eb4d4dbef9b922df7fce385680d0911

ACTUAL=$(git -C source rev-parse HEAD)

test "$ACTUAL" = "$EXPECTED"
test -z "$(git -C source status --porcelain)"

echo "Source commit: $ACTUAL"

echo "=== Verify archives ==="

sha256sum -c packages/*.sha256

echo "=== Build IMGO V8 container ==="

apptainer build --fakeroot \
    imgo_v8.0.0.sif \
    imgo_v8.def

echo "=== Generate container checksum ==="

sha256sum imgo_v8.0.0.sif > imgo_v8.0.0.sif.sha256

ls -lh imgo_v8.0.0.sif*

echo "=== IMGO V8 CONTAINER BUILD COMPLETE ==="

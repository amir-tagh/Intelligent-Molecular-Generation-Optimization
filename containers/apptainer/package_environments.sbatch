#!/bin/bash
#SBATCH --job-name=IMGO_Package
#SBATCH --account=scripps-dept
#SBATCH --qos=scripps-dept
#SBATCH --partition=hpg-turin
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=package_environments_%j.out
#SBATCH --error=package_environments_%j.err

set -euo pipefail

BUILD=/blue/mdisney/a.taghavi/REINVENT4/containers/build

export PYTHONPATH="$BUILD/tools"
export PYTHONUNBUFFERED=1

PY=/blue/mdisney/a.taghavi/reinvent4_env/bin/python

cd "$BUILD"

mkdir -p packages

NAMES=(reinvent4 admet_ai cns_mpo)

ENVS=(
    /blue/mdisney/a.taghavi/reinvent4_env
    /blue/mdisney/a.taghavi/admet_ai_env
    /blue/mdisney/share/.conda/envs/cns_mpo
)

echo "=== Packaging utility ==="
"$PY" -c "import conda_pack; print(conda_pack.__version__)"

echo "=== Preflight: editable installations ==="

for i in "${!NAMES[@]}"; do
    echo "Checking ${NAMES[$i]}"

    EDITABLE=$(
        "${ENVS[$i]}/bin/python" \
            -m pip list --editable --format=json
    )

    echo "$EDITABLE"

    "$PY" -c '
import json
import sys

packages = json.loads(sys.argv[1])

if packages:
    print("Editable installations require explicit packaging.")
    sys.exit(1)
' "$EDITABLE"

done

echo "=== Packaging environments ==="

for i in "${!NAMES[@]}"; do

    NAME="${NAMES[$i]}"
    PREFIX="${ENVS[$i]}"
    OUTPUT="$BUILD/packages/${NAME}.tar.gz"

    echo "========================================"
    echo "Environment: $NAME"
    echo "Source: $PREFIX"
    echo "Destination: /opt/imgo/envs/$NAME"
    echo "Started: $(date)"
    echo "========================================"

    "$PY" -m conda_pack.cli \
        --prefix "$PREFIX" \
        --dest-prefix "/opt/imgo/envs/$NAME" \
        --output "${OUTPUT}.partial" \
        --format tar.gz \
        --compress-level 3 \
        --n-threads 8

    mv "${OUTPUT}.partial" "$OUTPUT"

    sha256sum "$OUTPUT" > "${OUTPUT}.sha256"

    ls -lh "$OUTPUT"

    echo "Finished: $(date)"

done

echo "=== Packaging summary ==="

du -sh packages
ls -lh packages

echo "=== ALL ENVIRONMENTS PACKAGED ==="

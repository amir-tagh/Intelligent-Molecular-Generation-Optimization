#!/bin/bash

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

IMAGE="${IMGO_IMAGE:-$HERE/imgo_v8.0.0.sif}"
ROOT="${IMGO_DATA_ROOT:-$(realpath "$HERE/../..")}"

test -s "$IMAGE"
test -s "$ROOT/priors/libinvent.prior"
test -d "$ROOT/scscore"

mkdir -p "$ROOT"/{inputs,results,databases}
mkdir -p "$ROOT/containers/runtime"/{cache,config,home}

cp -an "$ROOT/config/." "$ROOT/containers/runtime/config/"

exec apptainer exec \
    --cleanenv \
    --containall \
    --nv \
    --pwd /opt/imgo \
    --bind /etc/resolv.conf:/etc/resolv.conf:ro \
    --home "$ROOT/containers/runtime/home:/home/imgo" \
    --bind "$ROOT/inputs:/opt/imgo/inputs:ro" \
    --bind "$ROOT/results:/opt/imgo/results" \
    --bind "$ROOT/databases:/opt/imgo/databases" \
    --bind "$ROOT/priors:/opt/imgo/priors:ro" \
    --bind "$ROOT/scscore:/opt/imgo/scscore:ro" \
    --bind "$ROOT/containers/runtime/config:/opt/imgo/config" \
    --bind "$ROOT/containers/runtime/cache:/opt/imgo/cache" \
    --env IMGO_ROOT=/opt/imgo \
    --env IMGO_REINVENT_PY=/opt/imgo/envs/reinvent4/bin/python \
    --env IMGO_ADMET_PY=/opt/imgo/envs/admet_ai/bin/python \
    --env IMGO_PKA_PY=/opt/imgo/envs/cns_mpo/bin/python \
    --env PYTHONPATH=/opt/imgo/scripts \
    --env MPLCONFIGDIR=/opt/imgo/cache/matplotlib \
    --env XDG_CACHE_HOME=/opt/imgo/cache \
    "$IMAGE" \
    /bin/bash /opt/imgo/scripts/run_reinvent_v8.sh "$@"

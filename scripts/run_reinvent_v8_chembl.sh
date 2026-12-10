#!/bin/bash

set -euo pipefail

ROOT="${IMGO_ROOT:-/blue/mdisney/a.taghavi/REINVENT4}"
PYTHON="${IMGO_REINVENT_PY:-/blue/mdisney/a.taghavi/reinvent4_env/bin/python}"

cd "$ROOT"

export PYTHONPATH="$ROOT/scripts:${PYTHONPATH:-}"
export PYTHONUNBUFFERED=1

SELECTED=${1:?Provide selected CSV}
OUT=${2:?Provide output directory}
ANNOTATION_INPUT=${3:-$SELECTED}
SIMILARITY=${4:-60}
MAX_ANALOGS=${5:-20}
CONFIDENCE=${6:-8}

[[ -s "$SELECTED" ]]
[[ -s "$ANNOTATION_INPUT" ]]

CHEMBL="$OUT/chembl"
FINAL="$OUT/final"

DATABASE="$ROOT/databases/chembl/bioactivity_cache.sqlite"

mkdir -p "$CHEMBL" "$FINAL"

exec 9>"$OUT/.chembl_pipeline.lock"
flock -n 9 || {
    echo "Another ChEMBL pipeline is running"
    exit 1
}

echo
echo "STAGE 10: CHEMBL MOLECULAR SCREENING"

"$PYTHON" -u -m v8.chembl.chembl_screening \
    --input "$SELECTED" \
    --output "$CHEMBL" \
    --database "$DATABASE" \
    --minimum-similarity "$SIMILARITY" \
    --maximum-analogs "$MAX_ANALOGS"

test -s "$CHEMBL/ChEMBL_Matches.csv"
test -s "$CHEMBL/ChEMBL_Query_Summary.csv"

echo
echo "STAGE 11: CHEMBL EXPERIMENTAL BIOACTIVITY"

"$PYTHON" -u -m v8.chembl.chembl_bioactivity \
    --input "$CHEMBL/ChEMBL_Matches.csv" \
    --output "$CHEMBL" \
    --database "$DATABASE"

test -s "$CHEMBL/ChEMBL_Bioactivities.csv"
test -s "$CHEMBL/ChEMBL_Bioactivity_Summary.csv"

echo
echo "STAGE 12: CHEMBL ANNOTATION INTEGRATION"

"$PYTHON" -u -m v8.chembl.chembl_integration \
    --input "$ANNOTATION_INPUT" \
    --screening-dir "$CHEMBL" \
    --output "$FINAL/CMOS_V2_ChEMBL_Annotated.csv" \
    --minimum-assay-confidence "$CONFIDENCE"

test -s "$FINAL/CMOS_V2_ChEMBL_Annotated.csv"

"$PYTHON" - "$ANNOTATION_INPUT" \
    "$FINAL/CMOS_V2_ChEMBL_Annotated.csv" <<'PY'

import sys
import pandas as pd

original = pd.read_csv(sys.argv[1])
annotated = pd.read_csv(sys.argv[2])

pd.testing.assert_frame_equal(
    original,
    annotated[original.columns]
)

assert len(original) == len(annotated)

assert len(annotated.columns) == len(original.columns) + 18

assert annotated["ChEMBL_Screening_Status"].eq(
    "COMPLETE"
).all()

print("ChEMBL final integrity validation: PASS")
print("Original columns:", len(original.columns))
print("Final columns:", len(annotated.columns))

PY

echo
echo "CHEMBL PIPELINE COMPLETE"
echo "Screening results: $CHEMBL"
echo "Final library: $FINAL/CMOS_V2_ChEMBL_Annotated.csv"


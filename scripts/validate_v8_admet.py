import argparse
import numpy as np
import pandas as pd

parser = argparse.ArgumentParser()

parser.add_argument("--reference", required=True)
parser.add_argument("--candidate", required=True)
parser.add_argument("--rtol", type=float, default=1e-5)
parser.add_argument("--atol", type=float, default=1e-6)

args = parser.parse_args()

ref = pd.read_csv(args.reference)
new = pd.read_csv(args.candidate)

print("=" * 80)
print("V8 ADMET NUMERICAL EQUIVALENCE VALIDATION")
print("=" * 80)

print(f"Reference shape: {ref.shape}")
print(f"Candidate shape: {new.shape}")

assert len(ref) == len(new), "Row count mismatch"

missing = sorted(set(ref.columns) - set(new.columns))
extra = sorted(set(new.columns) - set(ref.columns))

print(f"Missing columns: {missing}")
print(f"Additional columns: {extra}")

assert not missing, "Reference columns missing"

identity_columns = [
    "ParentID",
    "GeneratedID",
    "SMILES",
    "ADMET_SMILES",
]

for col in identity_columns:

    assert col in ref.columns, f"Missing identity: {col}"

    pd.testing.assert_series_equal(
        ref[col],
        new[col],
        check_names=False,
    )

    print(f"IDENTITY PASS: {col}")

assert not new["ADMET_SMILES"].isna().any()

print(
    "Unique canonical molecules:",
    new["ADMET_SMILES"].nunique()
)

results = []

for col in ref.columns:

    a = ref[col]
    b = new[col]

    if (
        pd.api.types.is_numeric_dtype(a)
        and pd.api.types.is_numeric_dtype(b)
    ):

        x = a.to_numpy(dtype=float)
        y = b.to_numpy(dtype=float)

        finite = np.isfinite(x) & np.isfinite(y)

        differences = np.abs(x[finite] - y[finite])

        equivalent = np.isclose(
            x,
            y,
            rtol=args.rtol,
            atol=args.atol,
            equal_nan=True,
        )

        results.append({
            "Column": col,
            "Type": "Numeric",
            "Compared": len(x),
            "Mismatches": int((~equivalent).sum()),
            "Max_Absolute_Difference": (
                float(differences.max())
                if differences.size else 0.0
            ),
            "Mean_Absolute_Difference": (
                float(differences.mean())
                if differences.size else 0.0
            ),
            "Status": (
                "PASS" if equivalent.all() else "FAIL"
            ),
        })

    else:

        equivalent = (
            a.eq(b).fillna(False)
            | (a.isna() & b.isna())
        )

        results.append({
            "Column": col,
            "Type": "Non-numeric",
            "Compared": len(a),
            "Mismatches": int((~equivalent).sum()),
            "Max_Absolute_Difference": np.nan,
            "Mean_Absolute_Difference": np.nan,
            "Status": (
                "PASS" if equivalent.all() else "FAIL"
            ),
        })

report = pd.DataFrame(results)

report.to_csv(
    "V8_ADMET_Equivalence_Report.csv",
    index=False,
)

failed = report[report["Status"] == "FAIL"]

print("\n===== VALIDATION SUMMARY =====")

print(f"Total columns: {len(report)}")
print(f"Numeric columns: {(report.Type == 'Numeric').sum()}")
print(f"Passed columns: {(report.Status == 'PASS').sum()}")
print(f"Failed columns: {len(failed)}")

print("\n===== KEY SCIENTIFIC ENDPOINTS =====")

important = [
    "LogS_ESOL",
    "LogS_ADMETAI",
    "LogD_7_4_ADMETAI",
    "LogS_Consensus",
    "Score_Solubility_ESOL",
    "Score_Solubility_ADMETAI",
    "Score_Solubility_Consensus",
]

print(
    report[
        report["Column"].isin(important)
    ].to_string(index=False)
)

if not failed.empty:

    print("\n===== DIFFERENCES REQUIRING REVIEW =====")
    print(failed.to_string(index=False))

    raise SystemExit(1)

print("\nOVERALL VALIDATION: PASS")

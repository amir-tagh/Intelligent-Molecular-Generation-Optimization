import numpy as np
import pandas as pd

REF = (
    "results/v7/Tau_Production_1000/"
    "admet/ADMET_Predictions.csv"
)

NEW = (
    "results/v8/ADMET_Benchmark_8000/"
    "ADMET_Predictions.csv"
)

ref = pd.read_csv(REF)
new = pd.read_csv(NEW)

assert ref.shape == new.shape
assert list(ref.columns) == list(new.columns)

for col in [
    "ParentID",
    "GeneratedID",
    "SMILES",
    "ADMET_SMILES",
]:
    pd.testing.assert_series_equal(ref[col], new[col])

assert ref["ADMET_SMILES"].nunique() == 8000

regression_columns = {
    "ADMETAI_Clearance_Hepatocyte_AZ",
    "ADMETAI_Clearance_Microsome_AZ",
    "ADMETAI_Half_Life_Obach",
}

suffix = "_drugbank_approved_percentile"

results = []
percentile_details = []

for col in ref.columns:

    a = ref[col]
    b = new[col]

    if (
        pd.api.types.is_numeric_dtype(a)
        and pd.api.types.is_numeric_dtype(b)
    ):

        x = a.to_numpy(dtype=float)
        y = b.to_numpy(dtype=float)

        rtol = 1e-5
        atol = 1e-6

        category = "Standard"

        if col in regression_columns:
            atol = 5e-5
            category = "Regression"

        elif col.endswith(suffix):
            rtol = 0
            atol = 0.071
            category = "Percentile"

            strict = np.isclose(
                x, y,
                rtol=1e-5,
                atol=1e-6,
                equal_nan=True,
            )

            raw_col = col.removesuffix(suffix)

            for i in np.flatnonzero(~strict):

                assert raw_col in ref.columns

                raw_ref = float(ref.iloc[i][raw_col])
                raw_new = float(new.iloc[i][raw_col])

                raw_pass = np.isclose(
                    raw_ref,
                    raw_new,
                    rtol=1e-5,
                    atol=1e-6,
                    equal_nan=False,
                )

                percentile_details.append({
                    "GeneratedID": ref.iloc[i]["GeneratedID"],
                    "Endpoint": raw_col,
                    "Reference_Prediction": raw_ref,
                    "V8_Prediction": raw_new,
                    "Raw_Difference": abs(raw_ref - raw_new),
                    "Percentile_Difference": abs(x[i] - y[i]),
                    "Raw_Equivalent": bool(raw_pass),
                })

        equivalent = np.isclose(
            x, y,
            rtol=rtol,
            atol=atol,
            equal_nan=True,
        )

        results.append({
            "Column": col,
            "Category": category,
            "RTOL": rtol,
            "ATOL": atol,
            "Mismatches": int((~equivalent).sum()),
            "Status": "PASS" if equivalent.all() else "FAIL",
        })

    else:

        equivalent = (
            a.eq(b).fillna(False)
            | (a.isna() & b.isna())
        )

        results.append({
            "Column": col,
            "Category": "Non-numeric",
            "RTOL": 0,
            "ATOL": 0,
            "Mismatches": int((~equivalent).sum()),
            "Status": "PASS" if equivalent.all() else "FAIL",
        })

report = pd.DataFrame(results)

report.to_csv(
    "V8_ADMET_Scientific_Equivalence.csv",
    index=False,
)

details = pd.DataFrame(percentile_details)

details.to_csv(
    "V8_ADMET_Percentile_Analysis.csv",
    index=False,
)

print("\n===== PERCENTILE DIFFERENCE ANALYSIS =====")
print(details.to_string(index=False))

print("\n===== SCIENTIFIC EQUIVALENCE =====")

failed = report[report["Status"] == "FAIL"]

print("Total columns:", len(report))
print("Passed columns:", (report.Status == "PASS").sum())
print("Failed columns:", len(failed))

raw_failures = (
    int((~details["Raw_Equivalent"]).sum())
    if not details.empty else 0
)

print("Percentile-associated raw prediction failures:", raw_failures)

if not failed.empty:
    print(failed.to_string(index=False))

if not failed.empty or raw_failures:
    raise SystemExit("SCIENTIFIC EQUIVALENCE: FAIL")

print("SCIENTIFIC EQUIVALENCE: PASS")

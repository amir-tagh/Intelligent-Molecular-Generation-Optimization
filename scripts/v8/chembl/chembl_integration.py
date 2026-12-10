"""Integrate ChEMBL annotations without modifying CMOS scores."""

import argparse
from pathlib import Path

import pandas as pd

from v8.chembl.molecular_identity import molecular_identity
from v8.core.reliability import atomic_output, output_lock


def integrate(source, queries, matches, activities, summaries,
              minimum_confidence=8):

    if not queries["Query_SMILES"].is_unique:
        raise ValueError("Duplicate screening queries")

    if not summaries["ChEMBL_ID"].is_unique:
        raise ValueError("Duplicate bioactivity summaries")

    if not activities["activity_id"].is_unique:
        raise ValueError("Duplicate activity identifiers")

    if matches.duplicated(
        ["Query_SMILES", "ChEMBL_ID"]
    ).any():
        raise ValueError("Duplicate molecular matches")

    if set(matches["ChEMBL_ID"]) != set(summaries["ChEMBL_ID"]):
        raise ValueError("Incomplete bioactivity coverage")

    releases = set()

    for table in [queries, matches, activities, summaries]:
        releases.update(table["ChEMBL_Release"].dropna())

    if len(releases) != 1:
        raise ValueError("Inconsistent ChEMBL releases")

    release = next(iter(releases))

    query_map = queries.set_index("Query_SMILES")

    annotations = []

    for smiles in source["SMILES"]:

        canonical = molecular_identity(smiles)["canonical_smiles"]

        if canonical not in query_map.index:
            raise ValueError(
                f"Missing screening result: {canonical}"
            )

        query = query_map.loc[canonical]

        if query["Screening_Status"] != "COMPLETE":
            raise ValueError("Incomplete screening")

        subset = matches[
            matches["Query_SMILES"] == canonical
        ]

        exact = subset[
            subset["Match_Type"] == "EXACT_MATCH"
        ]

        analogs = subset[
            subset["Match_Type"] == "STRUCTURAL_ANALOG"
        ]

        special = subset[
            ~subset["Match_Type"].isin([
                "EXACT_MATCH",
                "STRUCTURAL_ANALOG",
            ])
        ]

        exact_ids = set(exact["ChEMBL_ID"])
        analog_ids = set(analogs["ChEMBL_ID"])

        exact_activity = activities[
            activities["molecule_chembl_id"].isin(exact_ids)
        ]

        analog_activity = activities[
            activities["molecule_chembl_id"].isin(analog_ids)
        ]

        confidence = pd.to_numeric(
            analog_activity["Assay_Confidence"],
            errors="coerce"
        )

        high_confidence = analog_activity[
            (confidence >= minimum_confidence)
            & analog_activity["target_chembl_id"].notna()
        ]

        if len(exact):
            status = "EXACT_MATCH_FOUND"

        elif len(analogs):
            status = "ANALOGS_FOUND"

        elif len(special):
            status = "SPECIAL_MATCHES_ONLY"

        else:
            status = "NO_MATCH_RETURNED"

        annotations.append({
            "ChEMBL_Release": release,
            "ChEMBL_Screening_Status": "COMPLETE",
            "ChEMBL_Match_Status": status,
            "ChEMBL_Similarity_Threshold":
                query["Similarity_Threshold"],
            "ChEMBL_Exact_Count": len(exact),
            "ChEMBL_Exact_IDs":
                ";".join(sorted(exact_ids)),
            "ChEMBL_Analog_Count": len(analogs),
            "ChEMBL_Analog_IDs":
                ";".join(sorted(analog_ids)),
            "ChEMBL_Special_Count": len(special),
            "ChEMBL_Max_Analog_Similarity":
                analogs["ChEMBL_Similarity"].max(),
            "ChEMBL_Exact_Activity_Records":
                len(exact_activity),
            "ChEMBL_Analog_Activity_Records":
                len(analog_activity),
            "ChEMBL_Analogs_With_Activity":
                analog_activity["molecule_chembl_id"].nunique(),
            "ChEMBL_Analog_Target_Count":
                analog_activity["target_chembl_id"].nunique(),
            "ChEMBL_Analog_High_Confidence_Records":
                len(high_confidence),
            "ChEMBL_Analog_High_Confidence_Targets":
                high_confidence["target_chembl_id"].nunique(),
            "ChEMBL_Analog_Publication_Count":
                analog_activity["document_chembl_id"].nunique(),
            "ChEMBL_Assay_Confidence_Threshold":
                minimum_confidence,
        })

    annotation_df = pd.DataFrame(annotations)

    overlap = set(source.columns) & set(annotation_df.columns)

    if overlap:
        raise ValueError(
            f"Existing annotation columns: {overlap}"
        )

    result = pd.concat(
        [
            source.reset_index(drop=True),
            annotation_df,
        ],
        axis=1,
    )

    pd.testing.assert_frame_equal(
        source.reset_index(drop=True),
        result[source.columns],
    )

    return result


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--screening-dir", required=True)
    parser.add_argument("--output", required=True)

    parser.add_argument(
        "--minimum-assay-confidence",
        type=int,
        default=8,
        choices=range(10),
    )

    args = parser.parse_args()

    root = Path(args.screening_dir)

    source = pd.read_csv(args.input)

    if source.empty:
        raise ValueError("Empty input library")

    queries = pd.read_csv(
        root / "ChEMBL_Query_Summary.csv"
    )

    matches = pd.read_csv(
        root / "ChEMBL_Matches.csv"
    )

    activities = pd.read_csv(
        root / "ChEMBL_Bioactivities.csv"
    )

    summaries = pd.read_csv(
        root / "ChEMBL_Bioactivity_Summary.csv"
    )

    result = integrate(
        source,
        queries,
        matches,
        activities,
        summaries,
        args.minimum_assay_confidence,
    )

    output = Path(args.output).resolve()

    if output == Path(args.input).resolve():
        raise ValueError("Cannot overwrite original input")

    output.parent.mkdir(parents=True, exist_ok=True)

    with output_lock(output):

        with atomic_output(output) as temporary:

            result.to_csv(temporary, index=False)

    print("\nChEMBL integration complete")
    print("Input molecules:", len(source))
    print("Output molecules:", len(result))
    print("Original columns:", len(source.columns))
    print("Added columns:", len(result.columns) - len(source.columns))
    print("Original columns preserved: PASS")

    print("\nMatch status:")

    print(
        result["ChEMBL_Match_Status"]
        .value_counts()
        .to_string()
    )


if __name__ == "__main__":
    main()

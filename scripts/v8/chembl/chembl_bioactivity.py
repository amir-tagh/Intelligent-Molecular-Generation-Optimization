"""Experimental bioactivity and provenance extraction."""

import argparse
from pathlib import Path

import pandas as pd

from v8.chembl.chembl_client import ChEMBLClient
from v8.core.reliability import atomic_output, output_lock


ACTIVITY_FIELDS = [
    "activity_id",
    "molecule_chembl_id",
    "parent_molecule_chembl_id",
    "target_chembl_id",
    "assay_chembl_id",
    "document_chembl_id",
    "standard_type",
    "standard_relation",
    "standard_value",
    "standard_units",
    "standard_flag",
    "type",
    "relation",
    "value",
    "units",
    "pchembl_value",
    "data_validity_comment",
    "potential_duplicate",
    "activity_comment",
    "bao_endpoint",
]

METADATA_FIELDS = [
    "Target_Name",
    "Target_Type",
    "Target_Organism",
    "Assay_Type",
    "Assay_Description",
    "Assay_Confidence",
    "Assay_Organism",
    "Publication_Title",
    "Publication_Year",
    "Publication_Journal",
    "DOI",
    "PubMed_ID",
    "ChEMBL_Release",
]


def extract_bioactivity(client, chembl_id):

    activities = client.activities(chembl_id)

    rows = []
    seen = set()

    for activity in activities:

        activity_id = activity.get("activity_id")

        if activity_id is None:
            raise ValueError("Missing activity identifier")

        if activity_id in seen:
            raise ValueError(
                f"Duplicate activity ID: {activity_id}"
            )

        seen.add(activity_id)

        if activity.get("molecule_chembl_id") != chembl_id:
            raise ValueError("Molecule identity mismatch")

        target_id = activity.get("target_chembl_id")
        assay_id = activity.get("assay_chembl_id")
        document_id = activity.get("document_chembl_id")

        target = client.target(target_id) if target_id else {}
        assay = client.assay(assay_id) if assay_id else {}

        document = (
            client.document(document_id)
            if document_id else {}
        )

        row = {
            field: activity.get(field)
            for field in ACTIVITY_FIELDS
        }

        row.update({
            "Target_Name": target.get("pref_name"),
            "Target_Type": target.get("target_type"),
            "Target_Organism": target.get("organism"),
            "Assay_Type": assay.get("assay_type"),
            "Assay_Description": assay.get("description"),
            "Assay_Confidence": assay.get("confidence_score"),
            "Assay_Organism": assay.get("assay_organism"),
            "Publication_Title": document.get("title"),
            "Publication_Year": document.get("year"),
            "Publication_Journal": document.get("journal"),
            "DOI": document.get("doi"),
            "PubMed_ID": document.get("pubmed_id"),
            "ChEMBL_Release": client.release,
        })

        rows.append(row)

    return rows


def run(args):

    matches = pd.read_csv(args.input)

    required = {"ChEMBL_ID", "ChEMBL_Release"}

    if not required.issubset(matches.columns):
        raise ValueError("Invalid ChEMBL match table")

    if matches["ChEMBL_ID"].isna().any():
        raise ValueError("Missing ChEMBL identifiers")

    ids = list(dict.fromkeys(matches["ChEMBL_ID"]))

    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)

    client = ChEMBLClient(args.database)

    releases = set(matches["ChEMBL_Release"].dropna())

    if releases and releases != {client.release}:
        raise ValueError(
            "Screening and bioactivity releases differ"
        )

    records = []
    summaries = []

    with output_lock(output):

        for index, chembl_id in enumerate(ids, 1):

            rows = extract_bioactivity(
                client,
                chembl_id,
            )

            records.extend(rows)

            summaries.append({
                "ChEMBL_ID": chembl_id,
                "Bioactivity_Status": (
                    "ACTIVITY_FOUND" if rows
                    else "NO_QUALIFYING_ACTIVITY"
                ),
                "Activity_Records": len(rows),
                "Unique_Targets": len({
                    row["target_chembl_id"]
                    for row in rows
                    if row["target_chembl_id"]
                }),
                "Unique_Assays": len({
                    row["assay_chembl_id"]
                    for row in rows
                    if row["assay_chembl_id"]
                }),
                "Unique_Publications": len({
                    row["document_chembl_id"]
                    for row in rows
                    if row["document_chembl_id"]
                }),
                "ChEMBL_Release": client.release,
            })

            print(
                f"Bioactivity {index}/{len(ids)} | "
                f"{chembl_id} | Records={len(rows)}",
                flush=True,
            )

        activity_df = pd.DataFrame(
            records,
            columns=ACTIVITY_FIELDS + METADATA_FIELDS,
        )

        summary_df = pd.DataFrame(
            summaries,
            columns=[
                "ChEMBL_ID",
                "Bioactivity_Status",
                "Activity_Records",
                "Unique_Targets",
                "Unique_Assays",
                "Unique_Publications",
                "ChEMBL_Release",
            ],
        )

        with atomic_output(
            output / "ChEMBL_Bioactivities.csv"
        ) as temporary:

            activity_df.to_csv(temporary, index=False)

        with atomic_output(
            output / "ChEMBL_Bioactivity_Summary.csv"
        ) as temporary:

            summary_df.to_csv(temporary, index=False)

    print("\nChEMBL bioactivity extraction complete")
    print("Unique ChEMBL compounds:", len(ids))
    print("Activity records:", len(activity_df))
    print("API statistics:", client.statistics())


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)

    parser.add_argument(
        "--database",
        default="databases/chembl/bioactivity_cache.sqlite",
    )

    run(parser.parse_args())


if __name__ == "__main__":
    main()

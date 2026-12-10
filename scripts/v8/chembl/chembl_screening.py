"""ChEMBL exact and structural similarity screening."""

import argparse
import math

from pathlib import Path

import pandas as pd

from v8.chembl.chembl_client import ChEMBLClient

from v8.chembl.molecular_identity import (
    molecular_identity,
    classify_match,
)

from v8.core.reliability import atomic_output, output_lock


MATCH_COLUMNS = [
    "Query_SMILES",
    "Query_InChIKey",
    "ChEMBL_ID",
    "ChEMBL_Name",
    "ChEMBL_SMILES",
    "ChEMBL_InChIKey",
    "ChEMBL_Similarity",
    "Match_Type",
    "Search_Sources",
    "Molecule_Type",
    "Max_Phase",
    "Fragment_Count",
    "ChEMBL_Release",
]


def screen_molecule(
    client,
    smiles,
    threshold=80,
    maximum_analogs=20,
):

    query = molecular_identity(smiles)

    canonical = query["canonical_smiles"]

    candidates = {}

    searches = [
        (
            "Canonical_SMILES",
            client.exact_search(canonical),
        ),
        (
            "InChIKey",
            client.inchikey_search(query["inchikey"]),
        ),
        (
            "Similarity",
            client.similarity_search(
                canonical,
                threshold,
            ),
        ),
    ]

    for source, molecules in searches:

        for molecule in molecules:

            chembl_id = molecule["molecule_chembl_id"]

            if chembl_id not in candidates:

                candidates[chembl_id] = {
                    "molecule": molecule,
                    "sources": set(),
                    "similarity": None,
                }

            entry = candidates[chembl_id]

            entry["sources"].add(source)

            if source == "Similarity":

                similarity = float(molecule["similarity"])

                if not math.isfinite(similarity):
                    raise ValueError("Invalid similarity")

                if not 0 <= similarity <= 100:
                    raise ValueError("Similarity outside 0-100")

                entry["similarity"] = similarity

    exact = []
    analogs = []
    special = []
    missing_structures = 0

    for chembl_id, entry in candidates.items():

        molecule = entry["molecule"]

        structures = molecule.get(
            "molecule_structures"
        ) or {}

        candidate_smiles = structures.get(
            "canonical_smiles"
        )

        if not candidate_smiles:

            missing_structures += 1
            continue

        candidate = molecular_identity(candidate_smiles)

        similarity = entry["similarity"]

        match_type = classify_match(
            query,
            candidate,
            similarity,
        )

        row = {
            "Query_SMILES": canonical,
            "Query_InChIKey": query["inchikey"],
            "ChEMBL_ID": chembl_id,
            "ChEMBL_Name": molecule.get("pref_name"),
            "ChEMBL_SMILES": candidate["canonical_smiles"],
            "ChEMBL_InChIKey": candidate["inchikey"],
            "ChEMBL_Similarity": similarity,
            "Match_Type": match_type,
            "Search_Sources": ";".join(
                sorted(entry["sources"])
            ),
            "Molecule_Type": molecule.get("molecule_type"),
            "Max_Phase": molecule.get("max_phase"),
            "Fragment_Count": candidate["fragment_count"],
            "ChEMBL_Release": client.release,
        }

        if match_type == "EXACT_MATCH":

            exact.append(row)

        elif match_type == "STRUCTURAL_ANALOG":

            if similarity is not None and similarity >= threshold:

                analogs.append(row)

        else:

            special.append(row)

    analogs.sort(
        key=lambda row: (
            -row["ChEMBL_Similarity"],
            row["ChEMBL_ID"],
        )
    )

    retained = analogs[:maximum_analogs]

    exact.sort(key=lambda row: row["ChEMBL_ID"])
    special.sort(key=lambda row: row["ChEMBL_ID"])

    matches = exact + special + retained

    summary = {
        "Query_SMILES": canonical,
        "Query_InChIKey": query["inchikey"],
        "Screening_Status": "COMPLETE",
        "Total_ChEMBL_Candidates": len(candidates),
        "Exact_Matches": len(exact),
        "Special_Matches": len(special),
        "Available_Analogs": len(analogs),
        "Retained_Analogs": len(retained),
        "Missing_Structures": missing_structures,
        "Similarity_Threshold": threshold,
        "ChEMBL_Release": client.release,
    }

    return matches, summary


def run(args):

    if not 0 <= args.minimum_similarity <= 100:
        raise ValueError("Similarity must be 0-100")

    if args.maximum_analogs < 0:
        raise ValueError("Maximum analogs cannot be negative")

    source = pd.read_csv(args.input)

    if args.smiles_column not in source.columns:
        raise ValueError("Missing SMILES column")

    if source.empty:
        raise ValueError("Empty input library")

    if source[args.smiles_column].isna().any():
        raise ValueError("Missing input SMILES")

    queries = list(dict.fromkeys(
        molecular_identity(smiles)["canonical_smiles"]
        for smiles in source[args.smiles_column]
    ))

    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)

    client = ChEMBLClient(args.database)

    matches = []
    summaries = []

    with output_lock(output):

        for index, smiles in enumerate(queries, 1):

            rows, summary = screen_molecule(
                client,
                smiles,
                args.minimum_similarity,
                args.maximum_analogs,
            )

            matches.extend(rows)
            summaries.append(summary)

            print(
                f"ChEMBL {index}/{len(queries)} | "
                f"Exact={summary['Exact_Matches']} | "
                f"Special={summary['Special_Matches']} | "
                f"Analogs={summary['Retained_Analogs']}",
                flush=True,
            )

        match_df = pd.DataFrame(
            matches,
            columns=MATCH_COLUMNS,
        )

        summary_df = pd.DataFrame(summaries)

        with atomic_output(
            output / "ChEMBL_Matches.csv"
        ) as temporary:

            match_df.to_csv(temporary, index=False)

        with atomic_output(
            output / "ChEMBL_Query_Summary.csv"
        ) as temporary:

            summary_df.to_csv(temporary, index=False)

    print("\nChEMBL screening complete")
    print("Input molecules:", len(source))
    print("Unique queries:", len(queries))
    print("Match records:", len(match_df))
    print("API statistics:", client.statistics())


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)

    parser.add_argument(
        "--database",
        default="databases/chembl/bioactivity_cache.sqlite",
    )

    parser.add_argument(
        "--smiles-column",
        default="SMILES",
    )

    parser.add_argument(
        "--minimum-similarity",
        type=int,
        default=80,
    )

    parser.add_argument(
        "--maximum-analogs",
        type=int,
        default=20,
    )

    run(parser.parse_args())


if __name__ == "__main__":
    main()

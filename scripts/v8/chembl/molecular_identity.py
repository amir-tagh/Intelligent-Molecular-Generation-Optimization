"""Independent molecular identity verification for ChEMBL."""

import math

from rdkit import Chem


def molecular_identity(smiles):

    if not isinstance(smiles, str) or not smiles.strip():
        raise ValueError("Missing molecular structure")

    mol = Chem.MolFromSmiles(smiles)

    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles}")

    canonical = Chem.MolToSmiles(
        mol,
        canonical=True,
        isomericSmiles=True
    )

    inchikey = Chem.MolToInchiKey(mol)

    if not inchikey:
        raise ValueError("InChIKey generation failed")

    connectivity = Chem.Mol(mol)

    Chem.RemoveStereochemistry(connectivity)

    connectivity_smiles = Chem.MolToSmiles(
        connectivity,
        canonical=True,
        isomericSmiles=True
    )

    stereo = Chem.FindPotentialStereo(mol)

    unspecified = sum(
        x.specified == Chem.StereoSpecified.Unspecified
        for x in stereo
    )

    return {
        "canonical_smiles": canonical,
        "inchikey": inchikey,
        "connectivity_smiles": connectivity_smiles,
        "unspecified_stereo": unspecified,
        "fragment_count": len(Chem.GetMolFrags(mol)),
    }


def classify_match(query, candidate, similarity=None):

    if similarity is not None:

        similarity = float(similarity)

        if not math.isfinite(similarity):
            raise ValueError("Nonfinite similarity")

        if not 0 <= similarity <= 100:
            raise ValueError("Invalid ChEMBL similarity")

    if (
        query["canonical_smiles"]
        == candidate["canonical_smiles"]
        and query["inchikey"]
        == candidate["inchikey"]
    ):

        if (
            query["unspecified_stereo"] > 0
            or candidate["unspecified_stereo"] > 0
        ):
            return "EXACT_REPORTED_STRUCTURE"

        return "EXACT_MATCH"

    if (
        query["connectivity_smiles"]
        == candidate["connectivity_smiles"]
    ):
        return "STEREOCHEMISTRY_MISMATCH"

    if query["inchikey"] == candidate["inchikey"]:
        return "STANDARD_INCHI_EQUIVALENT"

    if similarity is not None and similarity == 100:
        return "FINGERPRINT_ONLY_MATCH"

    return "STRUCTURAL_ANALOG"

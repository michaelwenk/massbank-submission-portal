from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors


def complete_structure(row: dict[str, str]) -> dict[str, str]:
    smiles = row.get("smiles", "").strip()
    inchi = row.get("inchi", "").strip()
    if not smiles and not inchi:
        raise ValueError("Provide at least one of 'smiles' or 'inchi'; InChIKey alone is not sufficient.")

    smiles_mol = Chem.MolFromSmiles(smiles) if smiles else None
    inchi_mol = Chem.MolFromInchi(inchi) if inchi else None
    if smiles and (smiles_mol is None or smiles_mol.GetNumAtoms() == 0):
        raise ValueError("Invalid SMILES structure.")
    if inchi and (inchi_mol is None or inchi_mol.GetNumAtoms() == 0):
        raise ValueError("Invalid InChI structure.")

    mol = smiles_mol if smiles_mol is not None else inchi_mol
    if mol is None:
        raise ValueError("Cannot parse the supplied chemical structure.")
    generated_inchi = Chem.MolToInchi(mol)
    if not generated_inchi:
        raise ValueError("Cannot generate an InChI for the supplied structure.")
    inchikey = Chem.InchiToInchiKey(generated_inchi)
    if not inchikey:
        raise ValueError("Cannot generate an InChIKey for the supplied structure.")
    if smiles_mol is not None and inchi_mol is not None:
        if Chem.MolToInchiKey(inchi_mol) != inchikey:
            raise ValueError("SMILES and InChI describe different structures.")
    if row.get("inchikey", "").strip() not in ("", inchikey):
        raise ValueError("InChIKey does not match the supplied structure.")

    formula = rdMolDescriptors.CalcMolFormula(mol)
    charge = Chem.GetFormalCharge(mol)
    if charge:
        sign = "+" if charge > 0 else "-"
        count = str(abs(charge)) if abs(charge) > 1 else ""
        formula = f"[{formula.removesuffix(sign + count)}]{count}{sign}"

    return {
        **row,
        "smiles": smiles or Chem.MolToSmiles(mol, isomericSmiles=True),
        "inchi": inchi or generated_inchi,
        "inchikey": inchikey,
        "formula": formula,
        "exact_mass": f"{Descriptors.ExactMolWt(mol):.5f}",
    }

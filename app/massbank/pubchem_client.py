import requests
from datetime import datetime, timezone

PUBCHEM_BASE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"


def _fetch_from_pubchem(inchikey: str) -> dict:
    """Call PubChem API directly. Returns empty values on failure."""
    try:
        cid_url = f"{PUBCHEM_BASE_URL}/compound/inchikey/{inchikey}/cids/JSON"
        cid_response = requests.get(cid_url, timeout=20)

        if cid_response.status_code != 200:
            return {"formula": "", "exact_mass": "", "synonyms": []}

        cids = cid_response.json().get("IdentifierList", {}).get("CID", [])
        if not cids:
            return {"formula": "", "exact_mass": "", "synonyms": []}

        cid = cids[0]

        properties_url = (
            f"{PUBCHEM_BASE_URL}/compound/cid/{cid}/property/"
            "MolecularFormula,ExactMass/JSON"
        )
        properties_response = requests.get(properties_url, timeout=20)

        formula = ""
        exact_mass = ""

        if properties_response.status_code == 200:
            props = properties_response.json().get("PropertyTable", {}).get("Properties", [])
            if props:
                formula = str(props[0].get("MolecularFormula", "")).strip()
                exact_mass = str(props[0].get("ExactMass", "")).strip()

        synonyms_url = f"{PUBCHEM_BASE_URL}/compound/cid/{cid}/synonyms/JSON"
        synonyms_response = requests.get(synonyms_url, timeout=20)

        synonyms = []
        if synonyms_response.status_code == 200:
            info = synonyms_response.json().get("InformationList", {}).get("Information", [])
            if info:
                for synonym in info[0].get("Synonym", []):
                    synonym = str(synonym).strip()
                    if synonym and synonym not in synonyms:
                        synonyms.append(synonym)

        return {
            "cid": cid,
            "formula": formula,
            "exact_mass": exact_mass,
            "synonyms": synonyms[:2],
        }

    except requests.RequestException:
        return {"formula": "", "exact_mass": "", "synonyms": []}


def get_pubchem_data_by_inchikey(inchikey: str, db=None) -> dict:
    """
    Fetch compound data by InChIKey.
    If db is provided, checks the pubchem_cache table first before
    calling the API. Saves new results to cache.
    """
    inchikey = (inchikey or "").strip()
    if not inchikey:
        return {"formula": "", "exact_mass": "", "synonyms": []}

    # --- Check cache if db session is available ---
    if db is not None:
        from app.db.models import PubChemCache
        cached = db.get(PubChemCache, inchikey)
        if cached:
            return {
                "formula": cached.formula or "",
                "exact_mass": cached.exact_mass or "",
                "synonyms": cached.synonyms or [],
            }

    # --- Call PubChem API ---
    result = _fetch_from_pubchem(inchikey)

    # --- Save to cache if db session is available ---
    if db is not None:
        from app.db.models import PubChemCache
        cache_entry = PubChemCache(
            inchikey=inchikey,
            formula=result.get("formula", ""),
            exact_mass=result.get("exact_mass", ""),
            synonyms=result.get("synonyms", []),
            raw_response=result,
        )
        db.merge(cache_entry)
        db.commit()

    return result
from pathlib import Path
import csv
import re
from datetime import datetime
from typing import TYPE_CHECKING

from app.massbank.pubchem_client import get_pubchem_data_by_inchikey
from app.massbank.splash_generator import generate_splash
from app.massbank.structure import complete_structure

if TYPE_CHECKING:
    from app.db.models import Submission

BASE_DIR = Path(__file__).resolve().parents[2]


def clean_row(row: dict) -> dict:
    return {
        str(key).strip().lower(): str(value).strip() if value is not None else ""
        for key, value in row.items()
        if key is not None
    }


def get_value(row: dict, key: str, default: str = "") -> str:
    return row.get(key.lower(), default).strip()


def submission_value(row: dict, submission: "Submission | None", attribute: str, csv_key: str) -> str:
    value = getattr(submission, attribute, None) if submission is not None else None
    value = value.strip() if value else ""
    return " ".join((value or get_value(row, csv_key)).splitlines()).strip()


def add_optional_line(lines: list[str], label: str, value: str):
    if value:
        lines.append(f"{label}: {value}")

# MSBNK-<contributor>-<id>: letters, digits, "_", "-", "." only, so an
# accession from the CSV can never act as a path (no "/", "\\", "..").
_ACCESSION_RE = re.compile(r"^MSBNK-[A-Za-z0-9_.-]+$")


def _check_accession(accession: str) -> str:
    if not _ACCESSION_RE.match(accession) or ".." in accession:
        raise ValueError(
            f"Invalid accession '{accession}': only letters, digits, '_', '-' and '.' are allowed."
        )
    return accession


def build_accession(row: dict, submission=None) -> str:
    """
    Returns a MassBank-standard accession: MSBNK-<CONTRIBUTOR>-<ID>
    If the CSV already provides a full MSBNK-... accession, it's used as-is.
    Otherwise it's constructed from the submission's contributor and the
    short ID given in the CSV.
    """
    raw_accession = get_value(row, "accession").strip()

    if raw_accession.upper().startswith("MSBNK-"):
        return _check_accession(raw_accession)

    contributor = (submission.contributor if submission else "").strip().upper()

    if not contributor:
        raise ValueError(
            f"Cannot build accession for '{raw_accession}': no contributor set."
        )

    return _check_accession(f"MSBNK-{contributor}-{raw_accession}")


def parse_peaks(row: dict) -> list[dict]:
    peak_text = get_value(row, "peaks")
    base_peak_intensity = float(get_value(row, "base_peak_intensity", "0") or 0)

    peaks = []

    if not peak_text:
        return peaks

    for item in peak_text.split(":"):
        item = item.strip()

        if not item:
            continue

        mz, intensity = item.split(";", 1)

        intensity_value = float(intensity.strip())

        if base_peak_intensity > 0:
            rel_int = round((intensity_value / base_peak_intensity) * 999)
        else:
            rel_int = 0

        peaks.append({
            "mz": mz.strip(),
            "intensity": intensity_value,
            "rel_int": rel_int
        })

    return peaks


def build_record_title(row: dict) -> str:
    parts = [
        get_value(row, "name"),
        get_value(row, "instrument_type"),
        get_value(row, "ms_type"),
    ]
    collision_energy = get_value(row, "ms_collision_energy")
    if collision_energy:
        parts.append(f"CE: {collision_energy}")
    adduct = get_value(row, "precursor_type_adduct")
    if adduct:
        parts.append(adduct)
    return "; ".join(parts)


def generate_record(row: dict, pubchem_cache: dict | None = None, submission: "Submission | None" = None) -> str:
    row = complete_structure(clean_row(row))

    inchikey = get_value(row, "inchikey")
    pubchem = (pubchem_cache or {}).get(inchikey, {
        "formula": "",
        "exact_mass": "",
        "synonyms": [],
    })

    formula = pubchem.get("formula") or row["formula"]
    exact_mass = pubchem.get("exact_mass") or row["exact_mass"]
    synonyms = pubchem.get("synonyms", [])

    peaks = parse_peaks(row)
    splash_key = generate_splash(peaks)

    compound_name = get_value(row, "name")

    lines = [
        f"ACCESSION: {build_accession(row, submission)}",
        f"RECORD_TITLE: {build_record_title(row)}",
        f"DATE: {datetime.today().strftime('%Y.%m.%d')}",
        f"AUTHORS: {submission_value(row, submission, 'authors', 'authors')}",
        f"LICENSE: {submission_value(row, submission, 'license', 'license')}",
    ]

    add_optional_line(lines, "COPYRIGHT", submission_value(row, submission, "copyright", "copyright"))
    add_optional_line(lines, "PUBLICATION", submission_value(row, submission, "publication", "publication"))
    add_optional_line(lines, "PROJECT", submission_value(row, submission, "project", "project"))

    lines.append(f"CH$NAME: {compound_name}")

    for synonym in synonyms:
        if synonym.lower() != compound_name.lower():
            lines.append(f"CH$NAME: {synonym}")

    lines.extend([
        f"CH$COMPOUND_CLASS: {get_value(row, 'compound_class', 'N/A')}",
        f"CH$FORMULA: {formula}",
        f"CH$EXACT_MASS: {exact_mass}",
        f"CH$SMILES: {get_value(row, 'smiles')}",
        f"CH$IUPAC: {get_value(row, 'inchi')}",
        f"CH$LINK: INCHIKEY {get_value(row, 'inchikey')}",
        f"AC$INSTRUMENT: {get_value(row, 'instrument')}",
        f"AC$INSTRUMENT_TYPE: {get_value(row, 'instrument_type')}",
        f"AC$MASS_SPECTROMETRY: MS_TYPE {get_value(row, 'ms_type')}",
        f"AC$MASS_SPECTROMETRY: ION_MODE {get_value(row, 'ms_ion_mode')}",
    ])

    for label, csv_key in (
        ("COLLISION_ENERGY", "ms_collision_energy"),
        ("FRAGMENTATION_MODE", "ms_fragmentation_mode"),
        ("IONIZATION", "ms_ionization"),
    ):
        value = get_value(row, csv_key)
        if value:
            add_optional_line(lines, "AC$MASS_SPECTROMETRY", f"{label} {value}")

    for label, attribute, csv_key in (
        ("COLUMN_NAME", "column_name", "chromatography_column_name"),
        ("FLOW_GRADIENT", "flow_gradient", "flow_gradient"),
        ("FLOW_RATE", "flow_rate", "flow_rate"),
        ("SOLVENT A", "solvent_a", "solvent_a"),
        ("SOLVENT B", "solvent_b", "solvent_b"),
    ):
        value = get_value(row, csv_key) or (getattr(submission, attribute, None) or "").strip()
        value = " ".join(value.splitlines()).strip()
        if value:
            add_optional_line(lines, "AC$CHROMATOGRAPHY", f"{label} {value}")

    retention_time = get_value(row, "chromatography_retention_time")
    if retention_time:
        add_optional_line(lines, "AC$CHROMATOGRAPHY", f"RETENTION_TIME {retention_time}")

    lines.extend([
        f"PK$SPLASH: {splash_key}",
        f"PK$NUM_PEAK: {len(peaks)}",
        "PK$PEAK: m/z int. rel.int.",
    ])

    for peak in peaks:
        lines.append(f"  {peak['mz']} {peak['intensity']} {peak['rel_int']}")

    lines.append("//")

    return "\n".join(lines) + "\n"


def generate_records_from_csv(csv_path: str, output_dir: str | Path, submission=None, db=None):
    csv_path = Path(csv_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with open(csv_path, newline="", encoding="utf-8-sig") as file:
        rows = []
        for row_number, row in enumerate(csv.DictReader(file), start=2):
            try:
                rows.append(complete_structure(clean_row(row)))
            except ValueError as exc:
                raise ValueError(f"Row {row_number}: {exc}") from exc

    unique_inchikeys = sorted({
        get_value(row, "inchikey")
        for row in rows
        if get_value(row, "inchikey")
    })

    pubchem_cache = {
        inchikey: get_pubchem_data_by_inchikey(inchikey, db=db)
        for inchikey in unique_inchikeys
    }

    generated_files = []

    for row in rows:
        accession = build_accession(row, submission)

        if not accession:
            raise ValueError("Missing ACCESSION value in CSV row.")

        record_text = generate_record(row, pubchem_cache, submission=submission)

        output_file = output_dir / f"{accession}.txt"
        # second safeguard: every record lands directly in the contributor's folder
        if output_file.resolve().parent != output_dir.resolve():
            raise ValueError(f"Invalid accession '{accession}': record would be written outside {output_dir.name}/")
        output_file.write_text(record_text, encoding="utf-8")

        generated_files.append(output_file)

    return generated_files
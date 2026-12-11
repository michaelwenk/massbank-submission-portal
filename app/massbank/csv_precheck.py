import csv
from pathlib import Path

from app.massbank.structure import complete_structure


# Record requirements: https://github.com/MassBank/MassBank-documentation/blob/dev/MassBankRecordFormat.md
# Authors/license come from the form; title/date/SPLASH/peak count
# are generated. SMILES or InChI is required per row; the missing identifiers
# are computed locally. Base peak intensity is used for relative peak intensity.
REQUIRED_FIELDS = [
    "accession",
    "name",
    "ms_type",
    "ms_ion_mode",
    "instrument",
    "instrument_type",
    "peaks",
    "base_peak_intensity",
]

OPTIONAL_FIELDS = [
    "smiles",
    "inchi",
    "inchikey",
    "copyright",
    "publication",
    "project",
    # Table 1 marks CH$COMPOUND_CLASS optional, unlike section 2.2.2.
    "compound_class",
    "ms_collision_energy",
    "precursor_type_adduct",
    "chromatography_column_name",
    "chromatography_retention_time",
    "flow_gradient",
    "flow_rate",
    "solvent_a",
    "solvent_b",
    "precursor_intensity",
    "precursor_mz",
    "peaks_mz",
    "authors",
    "license",
    "ms_ionization",
    "ms_fragmentation_mode",
]


def normalize_header(value: str) -> str:
    return value.strip().lower()


def precheck_csv(csv_path: str | Path) -> dict:
    csv_path = Path(csv_path)

    errors = []
    warnings = []

    with open(csv_path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            return {
                "valid": False,
                "errors": ["CSV file has no header row."],
                "warnings": [],
                "row_count": 0,
            }

        headers = [normalize_header(h) for h in reader.fieldnames]

        missing_fields = [
            field for field in REQUIRED_FIELDS
            if field not in headers
        ]

        unknown_fields = [
            field for field in headers
            if field not in REQUIRED_FIELDS and field not in OPTIONAL_FIELDS
        ]

        if missing_fields:
            errors.append(
                "Missing required columns: " + ", ".join(missing_fields)
            )

        if "smiles" not in headers and "inchi" not in headers:
            errors.append("Missing structure columns: provide 'smiles' or 'inchi'.")

        if unknown_fields:
            warnings.append(
                "Unknown columns found and will be ignored: " + ", ".join(unknown_fields)
            )

        row_count = 0

        for row_number, row in enumerate(reader, start=2):
            row_count += 1
            clean = {
                normalize_header(k): v.strip() if v is not None else ""
                for k, v in row.items()
                if k is not None
            }

            for field in REQUIRED_FIELDS:
                if field in headers and not clean.get(field):
                    errors.append(
                        f"Row {row_number}: missing value for required field '{field}'."
                    )

            try:
                complete_structure(clean)
            except ValueError as exc:
                errors.append(f"Row {row_number}: {exc}")

            if clean.get("peaks"):
                for peak in clean["peaks"].split(":"):
                    if ";" not in peak:
                        errors.append(
                            f"Row {row_number}: invalid peaks format. Expected mz;intensity separated by ':'"
                        )
                        break

        if row_count == 0:
            errors.append("CSV file contains no data rows.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "row_count": row_count,
        "missing_fields": missing_fields,
        "unknown_fields": unknown_fields,
    }
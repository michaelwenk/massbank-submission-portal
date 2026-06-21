import csv
from pathlib import Path


REQUIRED_FIELDS = [
    "accession",
    "name",
    "inchikey",
    "ms_type",
    "ms_ion_mode",
    "ms_collision_energy",
    "precursor_mz",
    "precursor_type_adduct",
    "peaks",
    "base_peak_intensity",
]

OPTIONAL_FIELDS = [
    "copyright",
    "publication",
    "project",
    "compound_class",
    "smiles",
    "inchi",
    "chromatography_column_name",
    "chromatography_retention_time",
    "precursor_intensity",
    "peaks_mz",
    "authors",
    "license",
    "instrument",
    "instrument_type",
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

        if unknown_fields:
            warnings.append(
                "Unknown columns found and will be ignored: " + ", ".join(unknown_fields)
            )

        row_count = 0

        for row_number, row in enumerate(reader, start=2):
            row_count += 1
            clean = {
                normalize_header(k): str(v).strip()
                for k, v in row.items()
                if k is not None
            }

            for field in REQUIRED_FIELDS:
                if field in headers and not clean.get(field):
                    errors.append(
                        f"Row {row_number}: missing value for required field '{field}'."
                    )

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
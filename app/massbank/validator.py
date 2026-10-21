from pathlib import Path
import os
import subprocess


PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Folder with MassBank-cli-tools/ and splash-helper/. In the Docker image the
# tools are baked in and TOOLS_DIR points there; locally it defaults to runtime/tools.
TOOLS_DIR = Path(os.getenv("TOOLS_DIR", PROJECT_ROOT / "runtime" / "tools"))
VALIDATOR_ROOT = TOOLS_DIR / "MassBank-cli-tools"


def find_validator_jar() -> Path:
    lib_dir = VALIDATOR_ROOT / "lib"
    jars = list(lib_dir.glob("*.jar"))

    if not jars:
        raise FileNotFoundError(f"No validator JAR found in: {lib_dir}")

    for jar in jars:
        if "validator" in jar.name.lower():
            return jar

    return jars[0]


def run_massbank_validation(record_path: Path) -> dict:
    
    record_path = Path(record_path).resolve()
    print("FILE EXISTS:", record_path.exists())
    print("IS FILE:", record_path.is_file())
    print("PATH:", record_path)

    if not record_path.exists():
        return {
            "success": False,
            "log": f"Record not found: {record_path}",
        }

    try:
        validator_jar = find_validator_jar()

        cmd = [
            "java",
            "-jar",
            str(validator_jar),
            str(record_path),
        ]

        print("RUNNING:", cmd)


        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
            cwd=str(VALIDATOR_ROOT),
        )

        return {
            "success": result.returncode == 0,
            "log": (result.stdout + "\n" + result.stderr).strip(),
        }

    except Exception as e:
        return {
            "success": False,
            "log": str(e),
        }
    
def parse_validation_summary(records: list) -> list:
    """
    Takes a list of GeneratedRecord objects and returns grouped errors.
    Each entry: { "error": str, "count": int, "example_accession": str }
    """
    from collections import defaultdict

    error_groups = defaultdict(lambda: {"count": 0, "example_accession": None})

    for record in records:
        if record.validation_status != "validation_failed":
            continue
        if not record.validation_log:
            continue

        seen_errors = set()
        for line in record.validation_log.splitlines():
            # Extract the message after " - "
            if " - " not in line:
                continue
            message = line.split(" - ", 1)[1].strip()

            # Skip noise lines
            if not message:
                continue
            if message == "^":
                continue
            if message.startswith("Error in file"):
                continue

            if message not in seen_errors:
                seen_errors.add(message)
                error_groups[message]["count"] += 1
                if error_groups[message]["example_accession"] is None:
                    error_groups[message]["example_accession"] = record.accession

    return [
        {
            "error": error,
            "count": data["count"],
            "example_accession": data["example_accession"],
        }
        for error, data in sorted(error_groups.items(), key=lambda x: -x[1]["count"])
    ]
from pathlib import Path
import subprocess
import tempfile
import os


PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Same TOOLS_DIR setting as validator.py (defaults to runtime/tools).
TOOLS_DIR = Path(os.getenv("TOOLS_DIR", PROJECT_ROOT / "runtime" / "tools"))

VALIDATOR_JAR = TOOLS_DIR / "MassBank-cli-tools" / "lib" / "Validator.jar"

SPLASH_HELPER_DIR = TOOLS_DIR / "splash-helper"


def generate_splash(peaks: list[dict]) -> str:
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".txt",
        delete=False,
        encoding="utf-8",
    ) as tmp:
        for peak in peaks:
            tmp.write(f"{peak['mz']} {peak['intensity']}\n")

        peak_file = Path(tmp.name)

    try:
        classpath = os.pathsep.join([str(VALIDATOR_JAR), str(SPLASH_HELPER_DIR)])

        result = subprocess.run(
            [
                "java",
                "-cp",
                classpath,
                "SplashGenerator",
                str(peak_file),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout)

        return result.stdout.strip()

    finally:
        peak_file.unlink(missing_ok=True)
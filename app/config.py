import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

RUNTIME_DIR = Path(os.getenv("RUNTIME_DIR", "runtime"))

UPLOADS_DIR = RUNTIME_DIR / "uploads"
REPOS_DIR = RUNTIME_DIR / "repos"
JOBS_DIR = RUNTIME_DIR / "jobs"
CACHE_DIR = RUNTIME_DIR / "cache"
LOGS_DIR = RUNTIME_DIR / "logs"


for directory in [
    UPLOADS_DIR,
    REPOS_DIR,
    JOBS_DIR,
    CACHE_DIR,
    LOGS_DIR,
]:
    directory.mkdir(parents=True, exist_ok=True)

PR_TARGET_OWNER       = os.getenv("PR_TARGET_OWNER", "MassBank")
PR_TARGET_REPO        = os.getenv("PR_TARGET_REPO", "MassBank-data")
PR_TARGET_BASE_BRANCH = os.getenv("PR_TARGET_BASE_BRANCH", "main")

# Aliases — kept so existing code that imports TEST_PR_* still works
TEST_PR_OWNER       = PR_TARGET_OWNER
TEST_PR_REPO        = PR_TARGET_REPO
TEST_PR_BASE_BRANCH = PR_TARGET_BASE_BRANCH
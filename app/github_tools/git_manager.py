from pathlib import Path
import os
import subprocess
import tempfile
import time
import requests

from app.config import REPOS_DIR
from app.config import REPOS_DIR, PR_TARGET_OWNER, PR_TARGET_REPO, PR_TARGET_BASE_BRANCH




UPSTREAM_OWNER = PR_TARGET_OWNER   # fork from the same repo PRs go to
UPSTREAM_REPO = PR_TARGET_REPO
GITHUB_API = "https://api.github.com"


def _headers(access_token: str) -> dict:
    return {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

def _run_git(args: list[str], cwd: Path | None = None, env: dict | None = None):
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Git command failed: git {' '.join(args)}\n"
            f"{result.stderr or result.stdout}"
        )

    return result

# Git asks this helper for credentials. The helper itself contains NO secret:
# it prints the token from the environment of the git process that called it.
# Each git command gets its own environment, so concurrent pushes by different
# users can never use each other's token, and no token is ever written to disk.
# It lives in a private folder (only this process can read it), created once.
_ASKPASS = Path(tempfile.mkdtemp(prefix="portal-askpass-")) / "askpass.sh"
_ASKPASS.write_text(
    '#!/bin/sh\n'
    'case "$1" in\n'
    '  Username*) echo "x-access-token" ;;\n'
    '  *) echo "$PORTAL_GIT_TOKEN" ;;\n'
    'esac\n',
    encoding="utf-8",
)
_ASKPASS.chmod(0o700)


def _git_env_with_token(access_token: str) -> dict:
    env = os.environ.copy()
    env["GIT_ASKPASS"] = str(_ASKPASS)
    env["PORTAL_GIT_TOKEN"] = access_token
    env["GIT_TERMINAL_PROMPT"] = "0"   # never hang waiting for a typed password
    return env


def ensure_user_fork(github_username: str, access_token: str) -> None:
    fork_url = f"{GITHUB_API}/repos/{github_username}/{UPSTREAM_REPO}"

    existing = requests.get(fork_url, headers=_headers(access_token), timeout=30)

    if existing.status_code == 200:
        return

    create_url = f"{GITHUB_API}/repos/{UPSTREAM_OWNER}/{UPSTREAM_REPO}/forks"

    created = requests.post(
        create_url,
        headers=_headers(access_token),
        json={"default_branch_only": False},
        timeout=30,
    )

    if created.status_code not in (202, 200):
        raise RuntimeError(
            f"Could not create fork: {created.status_code}\n{created.text}"
        )

    # GitHub creates forks asynchronously.
    for _ in range(30):
        check = requests.get(fork_url, headers=_headers(access_token), timeout=30)
        if check.status_code == 200:
            return
        time.sleep(2)

    raise RuntimeError("Fork was requested, but GitHub did not make it available yet.")


def ensure_local_clone(github_username: str, access_token: str, contributor: str) -> Path:
    repo_root = REPOS_DIR / github_username / UPSTREAM_REPO
    repo_root.parent.mkdir(parents=True, exist_ok=True)

    clone_url = f"https://github.com/{github_username}/{UPSTREAM_REPO}.git"

    git_env = _git_env_with_token(access_token)

    if (repo_root / ".git").exists():
        _run_git(["fetch", "origin"], cwd=repo_root, env=git_env)
        _run_git(["sparse-checkout", "init", "--cone"], cwd=repo_root)
        _run_git(["sparse-checkout", "set", contributor], cwd=repo_root)
        _run_git(["checkout", PR_TARGET_BASE_BRANCH], cwd=repo_root)
        return repo_root

    if repo_root.exists():
        raise RuntimeError(
            f"Folder exists but is not a Git repository:\n{repo_root}\n"
            "Delete this folder once, then try again."
        )

    _run_git([
        "clone",
        "--filter=blob:none",
        "--sparse",
        "--no-checkout",
        clone_url,
        str(repo_root),
    ], env=git_env)

    _run_git(["sparse-checkout", "init", "--cone"], cwd=repo_root)
    _run_git(["sparse-checkout", "set", contributor], cwd=repo_root)
    _run_git(["checkout", PR_TARGET_BASE_BRANCH], cwd=repo_root)

    return repo_root


def create_submission_branch(repo_root: Path, submission_id) -> str:
    branch_name = f"submission/{submission_id}"

    _run_git(["checkout", PR_TARGET_BASE_BRANCH], cwd=repo_root)
    _run_git(["pull", "origin", PR_TARGET_BASE_BRANCH], cwd=repo_root)
    _run_git(["checkout", "-B", branch_name], cwd=repo_root)

    return branch_name

def configure_sparse_checkout(repo_root: Path, contributor: str) -> None:
    _run_git(["sparse-checkout", "init", "--cone"], cwd=repo_root)
    _run_git(["sparse-checkout", "set", contributor], cwd=repo_root)

def prepare_submission_repo(
    github_username: str,
    access_token: str,
    submission_id,
    contributor: str,
) -> tuple[Path, str]:

    ensure_user_fork(github_username, access_token)

    repo_root = ensure_local_clone(
        github_username=github_username,
        access_token=access_token,
        contributor=contributor,
    )

    branch_name = create_submission_branch(
        repo_root,
        submission_id,
    )

    return repo_root, branch_name

def commit_and_push_submission(
    repo_root: Path,
    contributor: str,
    submission_id,
    branch_name: str,
    access_token: str,
) -> None:
    git_env = _git_env_with_token(access_token)
    _run_git(["add", contributor], cwd=repo_root)

    status = _run_git(["status", "--porcelain"], cwd=repo_root)

    if not status.stdout.strip():
        raise RuntimeError("No generated record changes found to commit.")

    # Servers have no git identity configured, so set it per commit:
    # author = the contributor (GitHub credits their noreply address),
    # committer = the portal.
    github_username = repo_root.parent.name   # REPOS_DIR/<username>/<repo>
    commit_env = os.environ.copy()
    commit_env.update({
        "GIT_AUTHOR_NAME": github_username,
        "GIT_AUTHOR_EMAIL": f"{github_username}@users.noreply.github.com",
        "GIT_COMMITTER_NAME": "MassBank Submission Portal",
        "GIT_COMMITTER_EMAIL": "noreply@massbank.eu",
    })
    _run_git(
        [
            "commit",
            "-m",
            f"Add MassBank records for submission {submission_id}",
        ],
        cwd=repo_root,
        env=commit_env,
    )

    _run_git(["push", "-u", "origin", branch_name, "--force-with-lease"], cwd=repo_root, env=git_env)

def contributor_exists(access_token: str, contributor: str) -> bool | None:
    """Does <contributor>/ already exist in the PR's target repository and branch?
    True / False, or None if GitHub couldn't tell us."""
    url = f"{GITHUB_API}/repos/{PR_TARGET_OWNER}/{PR_TARGET_REPO}/contents/{contributor}"
    try:
        response = requests.get(
            url,
            headers=_headers(access_token),
            params={"ref": PR_TARGET_BASE_BRANCH},
            timeout=15,
        )
    except requests.RequestException:
        return None
    if response.status_code == 200:
        return isinstance(response.json(), list)   # a folder lists its contents
    if response.status_code == 404:
        return False
    return None


def create_pull_request(
    github_username: str,
    access_token: str,
    submission_id,
    contributor: str,
    branch_name: str,
    submission_notes: str | None = None,
) -> dict:
    url = f"{GITHUB_API}/repos/{PR_TARGET_OWNER}/{PR_TARGET_REPO}/pulls"

    exists = contributor_exists(access_token, contributor)
    is_new = exists is False
    title = f"Add MassBank records for {contributor}"
    if is_new:
        title = f"[NEW CONTRIBUTOR] {title}"

    payload = {
        "title": title,
        "head": f"{github_username}:{branch_name}",
        "base": PR_TARGET_BASE_BRANCH,
        "body": (
            f"Automated test submission from MassBank Submission Portal.\n\n"
            f"Submission ID: {submission_id}\n"
            f"Contributor: {contributor}"
        ),
    }

    if submission_notes:
        payload["body"] += f"\n\n### Submission notes\n\n{submission_notes}"

    if is_new:
        payload["body"] += (
            "\n\n### New contributor\n\n"
            f"`{contributor}` is not yet a contributor in "
            f"{PR_TARGET_OWNER}/{PR_TARGET_REPO} ({PR_TARGET_BASE_BRANCH}). "
            "This pull request creates it.\n\n"
            "Please confirm before merging:\n"
            f"- the contributor name `{contributor}`\n"
            "- the accession prefix used in these records (see the file names)"
        )
    elif exists is None:
        payload["body"] += (
            "\n\nNote: the portal could not check whether this contributor already exists."
        )

    response = requests.post(
        url,
        headers=_headers(access_token),
        json=payload,
        timeout=30,
    )

    if response.status_code not in (200, 201):
        raise RuntimeError(
            f"Could not create pull request: {response.status_code}\n{response.text}"
        )

    pr = response.json()

    # Best effort: needs label rights on the target repository, which most
    # contributors don't have. Never blocks the pull request.
    if is_new:
        try:
            requests.post(
                f"{GITHUB_API}/repos/{PR_TARGET_OWNER}/{PR_TARGET_REPO}/issues/{pr['number']}/labels",
                headers=_headers(access_token),
                json={"labels": ["new contributor"]},
                timeout=15,
            )
        except requests.RequestException:
            pass

    return pr
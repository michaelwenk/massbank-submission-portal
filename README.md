# MassBank Submission Portal

A FastAPI web application that allows researchers to submit mass spectral data to the [MassBank-data](https://github.com/MassBank/MassBank-data) via GitHub pull requests.

## What it does

The submission portal authenticates users with GitHub, upload CSV or CSV+MSP files, validate the generated MassBank records using the official validator, and create a pull request to the upstream MassBank-data repository.

## Quick Start (Local Dev)

**Prerequisites:** Python 3.11+, PostgreSQL 15+, Java JDK 17+, Git

```bash
git clone <repo-url>
cd massbank-submission-portal

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # fill in your values

alembic upgrade head             # create database tables

uvicorn app.main:app --reload    # http://localhost:8000
```

See [docs/Dev_Guide.docx](docs/Dev_Guide.docx) for full setup including PostgreSQL, GitHub OAuth, and Java toolchain configuration.

## Environment Variables

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `RUNTIME_DIR` | Path for runtime state (default: `runtime`) |
| `GITHUB_CLIENT_ID` | GitHub OAuth App client ID |
| `GITHUB_CLIENT_SECRET` | GitHub OAuth App client secret |
| `SESSION_SECRET` | Long random string for session signing |

Copy `.env.example` and fill in real values. **Never commit `.env`.**

## Stack

- **FastAPI** + Uvicorn — web framework
- **PostgreSQL** + SQLAlchemy + Alembic — database & migrations
- **GitHub OAuth** — authentication
- **GitPython** + PyGithub — fork management & PR creation
- **MassBank Validator** (JAR) — record validation
- **SPLASH** (Java helper) — spectrum hash generation

## Project Structure

```
app/           Application source
alembic/       Database migrations
data/          Reference data
tests/         Test suite
deploy/        Dockerfile and Kubernetes manifests
docs/          Developer guide
.env.example   Required environment variables (template)
```

## Deployment

The application runs as a container on Kubernetes. See `deploy/Dockerfile` and `deploy/k8s/` for manifests.
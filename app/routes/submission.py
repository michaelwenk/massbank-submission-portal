import shutil
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
import io
import re
import subprocess
import zipfile
from sqlalchemy.orm import Session
from pathlib import Path
from app.config import PR_TARGET_REPO, REPOS_DIR, UPLOADS_DIR
from app.db.models import GeneratedRecord, Submission, SubmissionStatus, UploadedFile
from app.db.session import get_db
from app.github_tools.contributors import fetch_massbank_contributors
from app.massbank.csv_precheck import precheck_csv
from app.massbank.record_generator import generate_records_from_csv
from app.massbank.validator import run_massbank_validation, parse_validation_summary
from app.github_tools.git_manager import prepare_submission_repo,commit_and_push_submission, create_pull_request



router = APIRouter()
from app.web import templates, url
from app.auth_store import get_access_token


def _require_github_user(request: Request) -> dict:
    user = request.session.get("github_user")
    if not user:
        raise HTTPException(status_code=401, detail="Please login with GitHub before continuing.")
    return user

def _require_submission(db: Session, submission_id: UUID) -> Submission:
    submission = db.get(Submission, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found.")
    return submission

def _require_owner(submission: Submission, github_username: str) -> None:
    if submission.github_username != github_username:
        raise HTTPException(status_code=403, detail="You do not have permission to access this submission.")


def _require_owned_submission(request: Request, db: Session, submission_id: UUID) -> Submission:
    """Logged in, the submission exists, and it belongs to this user."""
    github_user = _require_github_user(request)
    submission = _require_submission(db, submission_id)
    _require_owner(submission, github_user["username"])
    return submission


# MassBank-data folder names: letters, digits, "_", "-", "."
_CONTRIBUTOR_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


def _safe_upload_path(upload_dir: Path, filename: str | None) -> Path:
    """Where to store an uploaded file: always directly inside upload_dir.
    The browser's file name is reduced to a plain base name, so names like
    "../../app/main.py" or "/etc/x" can't write anywhere else."""
    name = Path((filename or "").replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).lstrip(".")
    if not name:
        raise HTTPException(status_code=400, detail="Invalid file name.")
    path = (upload_dir / name).resolve()
    if path.parent != upload_dir.resolve():
        raise HTTPException(status_code=400, detail="Invalid file name.")
    return path


@router.get("/upload", response_class=HTMLResponse)
async def upload_page(request: Request, db: Session = Depends(get_db)):
    contributors = fetch_massbank_contributors(db=db)

    return templates.TemplateResponse(
        request=request,
        name="submission.html",
        context={
            "contributors": contributors,
            "github_user": request.session.get("github_user"),
        },
    )


@router.post("/upload/precheck", response_class=HTMLResponse)
async def precheck_upload(
    request: Request,
    contributor: str = Form(...),
    authors: str = Form(...),
    license: str = Form(...),
    contact_email: str | None = Form(None),
    copyright: str = Form(""),
    publication: str = Form(""),
    project: str = Form(""),
    submission_notes: str = Form(""),
    column_name: str = Form(""),
    flow_gradient: str = Form(""),
    flow_rate: str = Form(""),
    solvent_a: str = Form(""),
    solvent_b: str = Form(""),
    csv_file: UploadFile = File(...),
    msp_file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
     github_user = request.session.get("github_user")

     if not github_user:
            raise HTTPException(
                status_code=401,
                detail="Please login with GitHub before creating a submission.",
            )
     
     github_username = github_user["username"]

     if not _CONTRIBUTOR_RE.match(contributor) or ".." in contributor:
         raise HTTPException(status_code=400, detail="Invalid contributor name.")


     submission = Submission(
        github_username=github_username,
        contributor=contributor,
        authors=authors,
        license=license,
        copyright=copyright,
        publication=publication,
        project=project,
        submission_notes=submission_notes,
        contact_email=contact_email,
        column_name=column_name,
        flow_gradient=flow_gradient,
        flow_rate=flow_rate,
        solvent_a=solvent_a,
        solvent_b=solvent_b,
        status=SubmissionStatus.precheck_running.value,
        current_step="Running CSV precheck",
        progress_percent=10,
    )

     db.add(submission)
     db.commit()
     db.refresh(submission)

     upload_dir = UPLOADS_DIR / str(submission.id)
     upload_dir.mkdir(parents=True, exist_ok=True)

     csv_path = _safe_upload_path(upload_dir, csv_file.filename)

     with open(csv_path, "wb") as buffer:
        shutil.copyfileobj(csv_file.file, buffer)

     db.add(
        UploadedFile(
            submission_id=submission.id,
            original_filename=csv_file.filename,
            stored_path=str(csv_path),
            file_type="csv",
        )
    )

     if msp_file and msp_file.filename:
        msp_path = _safe_upload_path(upload_dir, msp_file.filename)

        with open(msp_path, "wb") as buffer:
            shutil.copyfileobj(msp_file.file, buffer)

        db.add(
            UploadedFile(
                submission_id=submission.id,
                original_filename=msp_file.filename,
                stored_path=str(msp_path),
                file_type="msp",
            )
        )

     result = precheck_csv(csv_path)

     submission.precheck_errors = {
        "errors": result.get("errors", []),
        "warnings": result.get("warnings", []),
        "row_count": result.get("row_count", 0),
     }

     if result["valid"]:
        submission.status = SubmissionStatus.precheck_passed.value
        submission.current_step = "CSV precheck passed"
     else:
        submission.status = SubmissionStatus.precheck_failed.value
        submission.current_step = "CSV precheck failed"

     submission.progress_percent = 25
     db.commit()

     return RedirectResponse(
        url=url(f"/submission/{submission.id}"),
        status_code=303,
    )


@router.get("/submission/{submission_id}", response_class=HTMLResponse)
async def submission_detail(
    request: Request,
    submission_id: UUID,
    db: Session = Depends(get_db),
):
    _require_owned_submission(request, db, submission_id)

    submission = db.get(Submission, submission_id)

    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    uploaded_files = (
        db.query(UploadedFile)
        .filter(UploadedFile.submission_id == submission.id)
        .all()
    )

    generated_records = (
        db.query(GeneratedRecord)
        .filter(GeneratedRecord.submission_id == submission.id)
        .all()
    )

    return templates.TemplateResponse(
        request=request,
        name="submission_detail.html",
        context={
            "submission": submission,
            "uploaded_files": uploaded_files,
            "generated_records": generated_records,
        },
    )


@router.get("/submission/{submission_id}/download-records")
async def download_records(
    request: Request,
    submission_id: UUID,
    db: Session = Depends(get_db),
):
    """The generated records as a ZIP, laid out like MassBank-data
    (<Contributor>/<ACCESSION>.txt), so they can be submitted by hand."""
    github_user = _require_github_user(request)
    submission = _require_submission(db, submission_id)
    _require_owner(submission, github_user["username"])

    records = (
        db.query(GeneratedRecord)
        .filter(GeneratedRecord.submission_id == submission.id)
        .order_by(GeneratedRecord.accession)
        .all()
    )
    if not records:
        raise HTTPException(status_code=404, detail="This submission has no generated records yet.")

    repos_root = REPOS_DIR.resolve()
    repo_root = (REPOS_DIR / submission.github_username / PR_TARGET_REPO).resolve()
    branch = f"submission/{submission.id}"

    def record_bytes(record: GeneratedRecord) -> bytes:
        path = Path(record.file_path).resolve()
        # only ever read from the portal's own repository folder
        if not path.is_relative_to(repos_root):
            raise HTTPException(status_code=500, detail="Record file is outside the portal's storage.")
        if path.is_file():
            return path.read_bytes()
        # A later submission switched the working copy to another branch;
        # the file is still in this submission's own branch.
        if path.is_relative_to(repo_root):
            rel = path.relative_to(repo_root).as_posix()
            shown = subprocess.run(
                ["git", "show", f"{branch}:{rel}"],
                cwd=repo_root, capture_output=True,
            )
            if shown.returncode == 0:
                return shown.stdout
        raise HTTPException(
            status_code=410,
            detail=f"Record {record.accession} is no longer available. Please create the records again.",
        )

    folder = submission.contributor
    lines = [
        "MassBank records generated by the MassBank Submission Portal",
        "",
        f"Submission ID: {submission.id}",
        f"Contributor:   {submission.contributor}",
        f"Records:       {len(records)}",
        "",
        "Validation status per record:",
    ]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for record in records:
            name = Path(record.file_path).name
            zf.writestr(f"{folder}/{name}", record_bytes(record))
            lines.append(f"  {record.accession}: {record.validation_status or 'not validated'}")
        if submission.submission_notes:
            lines.extend(["", "Submission notes:", submission.submission_notes])
        lines += [
            "",
            "To submit these records yourself:",
            "  1. Fork https://github.com/MassBank/MassBank-data on GitHub.",
            f"  2. Copy the folder '{folder}' from this ZIP into the root of your fork.",
            "  3. Commit, push, and open a pull request to MassBank/MassBank-data.",
            "  MassBank's automatic validation runs on every pull request.",
        ]
        zf.writestr("README.txt", "\n".join(lines) + "\n")

    filename = f"massbank-records-{folder}-{str(submission.id)[:8]}.zip"
    return Response(
        content=buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/submission/{submission_id}/replace-file", response_class=HTMLResponse)
async def replace_submission_file(
    request: Request,
    submission_id: UUID,
    csv_file: UploadFile = File(...),
    msp_file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    _require_owned_submission(request, db, submission_id)

    submission = db.get(Submission, submission_id)

    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    upload_dir = UPLOADS_DIR / str(submission.id)
    upload_dir.mkdir(parents=True, exist_ok=True)

    csv_path = _safe_upload_path(upload_dir, csv_file.filename)

    with open(csv_path, "wb") as buffer:
        shutil.copyfileobj(csv_file.file, buffer)

    uploaded_csv = (
        db.query(UploadedFile)
        .filter(UploadedFile.submission_id == submission.id)
        .filter(UploadedFile.file_type == "csv")
        .first()
    )

    if uploaded_csv:
        uploaded_csv.original_filename = csv_file.filename
        uploaded_csv.stored_path = str(csv_path)
    else:
        db.add(
            UploadedFile(
                submission_id=submission.id,
                original_filename=csv_file.filename,
                stored_path=str(csv_path),
                file_type="csv",
            )
        )

    if msp_file and msp_file.filename:
        msp_path = _safe_upload_path(upload_dir, msp_file.filename)

        with open(msp_path, "wb") as buffer:
            shutil.copyfileobj(msp_file.file, buffer)

        uploaded_msp = (
            db.query(UploadedFile)
            .filter(UploadedFile.submission_id == submission.id)
            .filter(UploadedFile.file_type == "msp")
            .first()
        )

        if uploaded_msp:
            uploaded_msp.original_filename = msp_file.filename
            uploaded_msp.stored_path = str(msp_path)
        else:
            db.add(
                UploadedFile(
                    submission_id=submission.id,
                    original_filename=msp_file.filename,
                    stored_path=str(msp_path),
                    file_type="msp",
                )
            )

    old_records = (
        db.query(GeneratedRecord)
        .filter(GeneratedRecord.submission_id == submission.id)
        .all()
    )

    for record in old_records:
        db.delete(record)

    submission.validation_log = None

    submission.status = SubmissionStatus.precheck_running.value
    submission.current_step = "Running CSV precheck"
    submission.progress_percent = 10
    db.commit()

    result = precheck_csv(csv_path)

    submission.precheck_errors = {
        "errors": result.get("errors", []),
        "warnings": result.get("warnings", []),
        "row_count": result.get("row_count", 0),
    }

    if result["valid"]:
        submission.status = SubmissionStatus.precheck_passed.value
        submission.current_step = "CSV precheck passed"
    else:
        submission.status = SubmissionStatus.precheck_failed.value
        submission.current_step = "CSV precheck failed"

    submission.progress_percent = 25
    db.commit()

    return RedirectResponse(
        url=url(f"/submission/{submission.id}"),
        status_code=303,
    )


@router.post("/submission/{submission_id}/create-records", response_class=HTMLResponse)
async def create_records(
    request: Request,
    submission_id: UUID,
    db: Session = Depends(get_db),
):
    _require_owned_submission(request, db, submission_id)

    submission = db.get(Submission, submission_id)

    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    
    github_user = request.session.get("github_user")

    if not github_user:
        raise HTTPException(
            status_code=401,
            detail="Please login with GitHub before creating records.",
        )

    access_token = get_access_token(db, request)

    if not access_token:
        raise HTTPException(
            status_code=401,
            detail="Your login has expired. Please login with GitHub again.",
        )

    uploaded_file = (
        db.query(UploadedFile)
        .filter(UploadedFile.submission_id == submission.id)
        .filter(UploadedFile.file_type == "csv")
        .first()
    )

    if not uploaded_file:
        raise HTTPException(status_code=404, detail="Uploaded CSV not found")

    if submission.status != SubmissionStatus.precheck_passed.value:
        raise HTTPException(
            status_code=400,
            detail="Records can only be created after CSV precheck passes.",
        )

    submission.status = SubmissionStatus.records_created_running.value
    submission.current_step = "Preparing GitHub fork and repository"
    submission.progress_percent = 40
    db.commit()
    
    repo_root, branch_name = prepare_submission_repo(
    github_username=submission.github_username,
    access_token=access_token,
    submission_id=submission.id,
    contributor=submission.contributor,
    )   

    submission.current_step = "Generating MassBank records"
    submission.progress_percent = 50
    db.commit()

    output_dir = repo_root / submission.contributor
    
    generated_files = generate_records_from_csv(
        csv_path=uploaded_file.stored_path,
        output_dir=output_dir,
        submission=submission,
        db=db,
    )

    existing_records = (
        db.query(GeneratedRecord)
        .filter(GeneratedRecord.submission_id == submission.id)
        .all()
    )

    for record in existing_records:
        db.delete(record)

    db.flush()

    for file_path in generated_files:
        db.add(
            GeneratedRecord(
                submission_id=submission.id,
                accession=file_path.stem,
                file_path=str(file_path),
                validation_status="not_validated",
            )
        )

    submission.status = SubmissionStatus.records_created_passed.value
    submission.current_step = "Records generated successfully"
    submission.progress_percent = 70
    db.commit()
    
    submission.status = SubmissionStatus.validation_running.value
    submission.current_step = "Running MassBank validation"
    submission.progress_percent = 75
    db.commit()

    generated_records = (
    db.query(GeneratedRecord)
    .filter(GeneratedRecord.submission_id == submission.id)
    .all()
    )

    all_passed = True
    combined_logs = []

    for record in generated_records:
        print("VALIDATING:", record.file_path)
        validation_result = run_massbank_validation(Path(record.file_path))

        record.validation_log = validation_result["log"]

        if validation_result["success"]:
            record.validation_status = "validation_passed"
        else:
            record.validation_status = "validation_failed"
            all_passed = False

        combined_logs.append(
            f"===== {record.accession} =====\n{validation_result['log']}"
        )

    submission.validation_log = "\n\n".join(combined_logs)
    submission.validation_summary = parse_validation_summary(generated_records)

    if all_passed:
        submission.status = SubmissionStatus.validation_passed.value
        submission.current_step = "All records passed MassBank validation"
        
    else:
        submission.status = SubmissionStatus.validation_failed.value
        submission.current_step = "One or more records failed MassBank validation"
        
    submission.progress_percent = 90
    db.commit()
   

    return RedirectResponse(
        url=url(f"/submission/{submission.id}"),
        status_code=303,
    )

@router.post("/submission/{submission_id}/create-pr", response_class=HTMLResponse)
async def create_pull_request_for_submission(
    request: Request,
    submission_id: UUID,
    db: Session = Depends(get_db),
):
    _require_owned_submission(request, db, submission_id)

    submission = db.get(Submission, submission_id)

    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    if submission.status != SubmissionStatus.validation_passed.value:
        raise HTTPException(
            status_code=400,
            detail="Pull request can only be created after validation passes.",
        )

    github_user = request.session.get("github_user")

    if not github_user:
        raise HTTPException(
            status_code=401,
            detail="Please login with GitHub before creating a pull request.",
        )

    access_token = get_access_token(db, request)

    if not access_token:
        raise HTTPException(
            status_code=401,
            detail="Your login has expired. Please login with GitHub again.",
        )

    repo_root, branch_name = prepare_submission_repo(
        github_username=submission.github_username,
        access_token=access_token,
        submission_id=submission.id,
        contributor=submission.contributor,
    )

    submission.status = SubmissionStatus.github_pending.value
    submission.current_step = "Creating GitHub pull request"
    submission.progress_percent = 95
    db.commit()

    commit_and_push_submission(
        repo_root=repo_root,
        contributor=submission.contributor,
        submission_id=submission.id,
        branch_name=branch_name,
        access_token=access_token,
    )

    pr = create_pull_request(
        github_username=submission.github_username,
        access_token=access_token,
        submission_id=submission.id,
        contributor=submission.contributor,
        branch_name=branch_name,
        submission_notes=submission.submission_notes,
    )

    submission.status = SubmissionStatus.github_passed.value
    submission.current_step = f"Pull request created: {pr['html_url']}"
    submission.progress_percent = 100
    db.commit()

    return RedirectResponse(
        url=url(f"/submission/{submission.id}"),
        status_code=303,
    )

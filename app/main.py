from starlette.middleware.sessions import SessionMiddleware
import os
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from fastapi import Depends
from dotenv import load_dotenv


from app.routes.auth import router as auth_router
from app.db.session import get_db
from app.db.models import Submission
from app.routes.submission import router as submission_router
from app.web import BASE, templates

load_dotenv()

app = FastAPI(title="MassBank-data Submission Portal")


session_secret = os.getenv("SESSION_SECRET")

if not session_secret:
    raise RuntimeError("SESSION_SECRET is not configured")

https_only = os.getenv("HTTPS_ONLY", "true").lower() != "false"

app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    same_site="lax",
    https_only=https_only,
    max_age=3600 * 8,
)

app.include_router(auth_router)

app.mount("/static", StaticFiles(directory="app/static"), name="static")



app.include_router(submission_router)
@app.get("/", response_class=HTMLResponse)
async def home_page(
    request: Request,
    db: Session = Depends(get_db)
):
    # only the logged-in user's own submissions; nothing for visitors
    github_user = request.session.get("github_user")
    latest_submissions = []
    if github_user:
        latest_submissions = (
            db.query(Submission)
            .filter(Submission.github_username == github_user["username"])
            .order_by(desc(Submission.updated_at))
            .limit(5)
            .all()
        )

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "latest_submissions": latest_submissions,
            "github_user": request.session.get("github_user"),
        }
    )


@app.get("/about", response_class=HTMLResponse)
async def about_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="about.html",
        context={}
    )

@app.get("/contact", response_class=HTMLResponse)
async def contact_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="contact.html",
        context={}
    )


# When ROOT_PATH is set (e.g. "/MassBank-submit"), serve the whole portal
# under that prefix so it can live on the same domain as MassBank.
# Run with:  uvicorn app.main:application
if BASE:
    application = FastAPI()
    application.mount(BASE, app)
else:
    application = app

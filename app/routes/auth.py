import os

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from dotenv import load_dotenv
load_dotenv()

from sqlalchemy.orm import Session

from app.auth_store import create_session, delete_session
from app.db.session import get_db
from app.web import POST_LOGIN_REDIRECT, url

router = APIRouter()

oauth = OAuth()

oauth.register(
    name="github",
    client_id=os.getenv("GITHUB_CLIENT_ID"),
    client_secret=os.getenv("GITHUB_CLIENT_SECRET"),
    access_token_url="https://github.com/login/oauth/access_token",
    authorize_url="https://github.com/login/oauth/authorize",
    api_base_url="https://api.github.com/",
    client_kwargs={
        "scope": "read:user public_repo"
    },
)

@router.get("/auth/github/login")
async def github_login(request: Request):
    app_base_url = os.getenv("APP_BASE_URL", "http://localhost:8000")

    redirect_uri = f"{app_base_url}/auth/github/callback"

    return await oauth.github.authorize_redirect(
        request,
        redirect_uri,
    )

@router.get("/auth/github/callback")
async def github_callback(request: Request, db: Session = Depends(get_db)):
    token = await oauth.github.authorize_access_token(request)

    response = await oauth.github.get(
        "user",
        token=token,
    )

    github_user = response.json()

    # The GitHub token stays on the server (encrypted). The cookie only gets a
    # random session ID plus what the pages display.
    session_id = create_session(db, github_user["login"], token["access_token"])
    request.session.clear()   # also drops tokens left in cookies from older versions
    request.session["sid"] = session_id
    request.session["github_user"] = {
        "username": github_user["login"],
        "avatar_url": github_user["avatar_url"],
    }

    return RedirectResponse(url=POST_LOGIN_REDIRECT)

@router.get("/auth/logout")
async def github_logout(request: Request, db: Session = Depends(get_db)):
    delete_session(db, request)   # token is deleted on the server, not just forgotten
    request.session.clear()
    return RedirectResponse(url=url("/upload"), status_code=303)
import os

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from dotenv import load_dotenv
load_dotenv()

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

    print("GITHUB_CLIENT_ID:", os.getenv("GITHUB_CLIENT_ID"))
    print("REDIRECT_URI:", redirect_uri)

    return await oauth.github.authorize_redirect(
        request,
        redirect_uri,
    )

@router.get("/auth/github/callback")
async def github_callback(request: Request):
    token = await oauth.github.authorize_access_token(request)

    response = await oauth.github.get(
        "user",
        token=token,
    )

    github_user = response.json()

    request.session["github_user"] = {
        "username": github_user["login"],
        "avatar_url": github_user["avatar_url"],
        "access_token": token["access_token"],
    }

    return RedirectResponse(url="/")

@router.get("/auth/logout")
async def github_logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/upload", status_code=303)
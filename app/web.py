import os

from fastapi.templating import Jinja2Templates

# URL prefix the portal is served under, e.g. "/MassBank-submit".
# Empty string = served at the domain root (old behaviour).
BASE = os.getenv("ROOT_PATH", "").rstrip("/")

# Where to send the user after GitHub login. When embedded in MassBank,
# point this at the MassBank "Submit" page, e.g. "/MassBank/submit".
POST_LOGIN_REDIRECT = os.getenv("POST_LOGIN_REDIRECT", "") or f"{BASE}/"

templates = Jinja2Templates(directory="app/templates")
templates.env.globals["base"] = BASE


def url(path: str) -> str:
    """Prefix an app-internal path ("/upload") with BASE."""
    return f"{BASE}{path}"

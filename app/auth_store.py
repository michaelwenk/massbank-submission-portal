"""Server-side login sessions with encrypted GitHub tokens."""
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.db.models import PortalSession

# Same lifetime as the session cookie (max_age in main.py)
SESSION_LIFETIME = timedelta(hours=8)


def _load_key() -> Fernet:
    key = os.getenv("TOKEN_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError(
            "TOKEN_ENCRYPTION_KEY is not set. Generate one with:\n"
            "  python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
    try:
        return Fernet(key.encode())
    except ValueError as exc:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not a valid Fernet key") from exc


# Checked at startup, so a missing or broken key stops the portal with a
# clear message instead of failing later at the first login.
_FERNET = _load_key()


def _hash(session_id: str) -> str:
    return hashlib.sha256(session_id.encode()).hexdigest()


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def create_session(db: Session, github_username: str, access_token: str) -> str:
    """Store the token encrypted; return the random session ID for the cookie."""
    now = datetime.now(timezone.utc)
    # housekeeping: drop expired sessions
    db.query(PortalSession).filter(PortalSession.expires_at < now).delete(synchronize_session=False)
    session_id = secrets.token_urlsafe(32)
    db.add(PortalSession(
        id_hash=_hash(session_id),
        github_username=github_username,
        encrypted_token=_FERNET.encrypt(access_token.encode()).decode(),
        created_at=now,
        expires_at=now + SESSION_LIFETIME,
    ))
    db.commit()
    return session_id


def get_access_token(db: Session, request) -> str | None:
    """The logged-in user's GitHub token, or None if not logged in / expired."""
    session_id = request.session.get("sid")
    if not session_id:
        return None
    row = db.get(PortalSession, _hash(session_id))
    if row is None or _utc(row.expires_at) <= datetime.now(timezone.utc):
        return None
    try:
        return _FERNET.decrypt(row.encrypted_token.encode()).decode()
    except InvalidToken:
        return None


def delete_session(db: Session, request) -> None:
    session_id = request.session.get("sid")
    if session_id:
        db.query(PortalSession).filter(PortalSession.id_hash == _hash(session_id)).delete(
            synchronize_session=False
        )
        db.commit()

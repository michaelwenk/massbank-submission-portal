"""Database address for the portal and for alembic.

Either DATABASE_URL (a complete address, as in .env), or separate parts as
Kubernetes provides them: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD.
Built from parts, the password is escaped safely, so any characters work.
"""
import os

from sqlalchemy.engine import URL


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    if os.getenv("DB_HOST"):
        return URL.create(
            "postgresql+psycopg",
            username=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME"),
        ).render_as_string(hide_password=False)
    raise RuntimeError("Set DATABASE_URL, or DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD")

"""Small environment helpers shared by the API and Alembic."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit


LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}
ROOT = Path(__file__).resolve().parents[2]
DOTENV = ROOT / ".env"
_DOTENV = {}


def _load_dotenv() -> dict[str, str]:
    if not DOTENV.exists():
        return {}

    values: dict[str, str] = {}
    for raw_line in DOTENV.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


_DOTENV = _load_dotenv()


def env_value(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name) or _DOTENV.get(name) or default


def configured_database_url() -> str | None:
    return env_value("DATABASE_URL") or None


def local_compose_database_url() -> str:
    user = quote(env_value("POSTGRES_USER", "freight") or "", safe="")
    password = quote(env_value("POSTGRES_PASSWORD", "change_me") or "", safe="")
    host = env_value("POSTGRES_HOST", "localhost")
    port = env_value("POSTGRES_PORT", "5432")
    database = quote(env_value("POSTGRES_DB", "freight") or "", safe="")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{database}"


def alembic_database_url() -> str:
    migration_url = env_value("ALEMBIC_DATABASE_URL")
    if migration_url:
        return migration_url

    raw_url = configured_database_url()
    if raw_url and urlsplit(raw_url).hostname == "db":
        return local_compose_database_url()
    if _has_local_postgres_config():
        return local_compose_database_url()
    if raw_url:
        return raw_url
    return local_compose_database_url()


def _has_local_postgres_config() -> bool:
    return any(env_value(name) for name in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"))


def sqlalchemy_database_url(url: str | None = None) -> str:
    return _with_sslmode(url or alembic_database_url(), scheme="postgresql+psycopg")


def psycopg_database_url(url: str | None = None) -> str | None:
    raw_url = url or configured_database_url()
    if not raw_url:
        return None
    return _with_sslmode(raw_url, scheme="postgresql")


def _with_sslmode(raw_url: str, scheme: str) -> str:
    parts = urlsplit(raw_url)
    target_scheme = scheme if parts.scheme in {"postgresql", "postgresql+psycopg"} else parts.scheme
    query = dict(parse_qsl(parts.query, keep_blank_values=True))

    sslmode = env_value("DATABASE_SSLMODE")
    if sslmode:
        query["sslmode"] = sslmode
    elif "sslmode" not in query and parts.hostname not in LOCAL_DB_HOSTS:
        query["sslmode"] = "require"

    return urlunsplit((target_scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))

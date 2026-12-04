"""Small environment helpers shared by the API and Alembic."""

from __future__ import annotations

import ipaddress
import math
import os
from collections.abc import Mapping
from dataclasses import dataclass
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


@dataclass(frozen=True)
class GeocodingSettings:
    """Server-only, opt-in settings; not wired into API readiness in W17 D1."""

    provider: str = "off"
    provider_url: str = "https://photon.komoot.io"
    timeout_seconds: float = 5.0
    cache_ttl_seconds: int = 300
    cache_max_entries: int = 256
    rate_limit_rps: float = 1.0
    user_agent: str = "FreightDisruptionRadar/0.0.0"

    def __post_init__(self) -> None:
        if self.provider not in {"off", "photon"}:
            raise ValueError("Invalid GEOCODING_PROVIDER")
        try:
            parts = urlsplit(self.provider_url)
            port = parts.port
            local = parts.hostname == "localhost"
            try:
                local = local or ipaddress.ip_address(parts.hostname or "").is_loopback
            except ValueError:
                pass
            valid = (
                parts.hostname and (parts.scheme == "https" or (parts.scheme == "http" and local))
                and not parts.username and not parts.password and not parts.query
                and not parts.fragment and parts.path in {"", "/"}
                and (port is None or 0 < port <= 65535)
                and not any(ord(c) <= 32 or ord(c) == 127 for c in self.provider_url)
            )
        except (ValueError, TypeError):
            valid = False
        if not valid:
            raise ValueError("Invalid GEOCODING_PROVIDER_URL (expected server origin)")
        for name, value, maximum in (
            ("timeout", self.timeout_seconds, 10),
            ("rate limit", self.rate_limit_rps, None),
        ):
            if (type(value) not in (int, float) or not math.isfinite(value) or value <= 0
                    or (maximum is not None and value > maximum)):
                raise ValueError(f"Invalid geocoding {name}")
        for name, value, maximum in (
            ("cache TTL", self.cache_ttl_seconds, 3600),
            ("cache capacity", self.cache_max_entries, 10000),
        ):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError(f"Invalid geocoding {name}")
        if (not isinstance(self.user_agent, str) or not self.user_agent.strip()
                or len(self.user_agent) > 200
                or any(ord(c) < 32 or ord(c) > 126 for c in self.user_agent)):
            raise ValueError("Invalid GEOCODING_USER_AGENT")


def geocoding_settings(values: Mapping[str, str] | None = None) -> GeocodingSettings:
    """Explicit mappings bypass dotenv entirely; otherwise use normal env precedence."""
    def read(name: str, default: str) -> str:
        return values.get(name, default) if values is not None else env_value(name, default)

    try:
        return GeocodingSettings(
            provider=read("GEOCODING_PROVIDER", "off"),
            provider_url=read("GEOCODING_PROVIDER_URL", "https://photon.komoot.io"),
            timeout_seconds=float(read("GEOCODING_TIMEOUT_SECONDS", "5")),
            cache_ttl_seconds=int(read("GEOCODING_CACHE_TTL_SECONDS", "300")),
            cache_max_entries=int(read("GEOCODING_CACHE_MAX_ENTRIES", "256")),
            rate_limit_rps=float(read("GEOCODING_RATE_LIMIT_RPS", "1")),
            user_agent=read("GEOCODING_USER_AGENT", "FreightDisruptionRadar/0.0.0"),
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid server geocoding configuration") from exc

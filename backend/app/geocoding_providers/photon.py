"""Bounded Photon /api transport and pure GeoJSON normalization."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import re
import time
from collections.abc import Callable
from datetime import timezone
from email.utils import parsedate_to_datetime

import httpx2

from backend.app.geocoding import (
    BBox, Candidate, CandidateSource, GeocodingBadResponse, GeocodingRateLimited,
    GeocodingTimeout, GeocodingUnavailable,
)
from backend.app.settings import GeocodingSettings

MAX_BODY_BYTES = 256 * 1024
MAX_FEATURES = 50
ATTRIBUTION = "© OpenStreetMap contributors"
ATTRIBUTION_URL = "https://www.openstreetmap.org/copyright"


def _text(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def normalize_photon(payload: object) -> tuple[Candidate, ...]:
    """Preserve provider order; reject broken roots and nonempty all-invalid results."""
    if (not isinstance(payload, dict) or payload.get("type") != "FeatureCollection"
            or not isinstance(payload.get("features"), list)
            or len(payload["features"]) > MAX_FEATURES):
        raise GeocodingBadResponse()
    result = []
    seen = set()
    for feature in payload["features"]:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            continue
        geometry, props = feature.get("geometry"), feature.get("properties")
        if not isinstance(geometry, dict) or not isinstance(props, dict):
            continue
        coords = geometry.get("coordinates")
        if (geometry.get("type") != "Point" or not isinstance(coords, list) or len(coords) != 2
                or any(type(v) not in (int, float) for v in coords)):
            continue
        lon, lat = coords
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            continue
        address = " ".join(filter(None, (_text(props.get("street")), _text(props.get("housenumber")))))
        if not (_text(props.get("name")) or address):
            continue
        pieces = []
        for part in (props.get("name"), address, props.get("city"), props.get("postcode"), props.get("country")):
            part = _text(part)
            if part and part.casefold() not in {p.casefold() for p in pieces}:
                pieces.append(part)
        label = ", ".join(pieces)
        if len(label) > 500 or any(ord(c) < 32 or ord(c) == 127 for c in label):
            continue
        osm_id, osm_type = props.get("osm_id"), props.get("osm_type")
        if osm_id is not None:
            if type(osm_id) is int:
                osm_id = str(osm_id)
            if (not isinstance(osm_id, str) or not re.fullmatch(r"0|[1-9]\d*|-[1-9]\d*", osm_id)
                    or len(osm_id) > 20 or not -(2**63) <= int(osm_id) < 2**63
                    or not isinstance(osm_type, str) or osm_type not in {"N", "W", "R"}):
                continue
            object_id = f"{osm_type}:{osm_id}"
        else:
            identity = json.dumps([float(lon), float(lat), label], ensure_ascii=False, separators=(",", ":"))
            object_id = "fingerprint:" + hashlib.sha256(identity.encode()).hexdigest()
        key = (object_id, lat, lon)
        if key in seen:
            continue
        seen.add(key)
        # An OSM object can yield distinct points. Candidate identity must include
        # the selected coordinates and stay independent of provider result order.
        point = json.dumps([float(lon), float(lat)], separators=(",", ":"))
        candidate_id = "photon:" + object_id + ":" + hashlib.sha256(point.encode()).hexdigest()
        result.append(Candidate(
            id=candidate_id, label=label, lat=lat, lon=lon,
            source=CandidateSource("photon", object_id, ATTRIBUTION, ATTRIBUTION_URL),
        ))
    if payload["features"] and not result:
        raise GeocodingBadResponse()
    return tuple(result)


def retry_after_seconds(value: str | None, now: float) -> int:
    """Both HTTP Retry-After forms, bounded cooldown, no retry loop."""
    try:
        if value is not None and value.strip().isdigit():
            # Bound parsing work even for a maliciously large header.
            seconds = float(value.strip()) if len(value.strip()) < 12 else 60.0
        else:
            parsed = parsedate_to_datetime(value or "")
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            seconds = parsed.timestamp() - now
        return max(1, min(60, math.ceil(seconds)))
    except (ValueError, TypeError, OverflowError):
        return 2


class _QueryPrivacyFilter(logging.Filter):
    """httpx2 INFO logs otherwise include addresses in request URLs."""
    def __init__(self, endpoint: str) -> None:
        super().__init__()
        self.endpoint = httpx2.URL(endpoint)

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and record.msg == 'HTTP Request: %s %s "%s %d %s"':
            record.args = tuple(v.copy_with(query=None)
                                if isinstance(v, httpx2.URL) and v.copy_with(query=None) == self.endpoint else v
                                for v in record.args)
        return True


class PhotonProvider:
    def __init__(
        self, settings: GeocodingSettings, *, transport: httpx2.AsyncBaseTransport | None = None,
        wall_clock: Callable[[], float] = time.time,
    ) -> None:
        self.settings = settings
        self.wall_clock = wall_clock
        self._closed = False
        logger = logging.getLogger("httpx2")
        endpoint = settings.provider_url.rstrip("/") + "/api"
        if not any(isinstance(f, _QueryPrivacyFilter) and f.endpoint == httpx2.URL(endpoint)
                   for f in logger.filters):
            logger.addFilter(_QueryPrivacyFilter(endpoint))
        self._client = httpx2.AsyncClient(
            transport=transport, trust_env=False, follow_redirects=False,
            timeout=httpx2.Timeout(settings.timeout_seconds, connect=min(1, settings.timeout_seconds)),
            headers={"User-Agent": settings.user_agent, "Accept": "application/json", "Accept-Encoding": "identity"},
        )

    async def search(self, query: str, language: str, limit: int, bbox: BBox) -> tuple[Candidate, ...]:
        if self._closed:
            raise GeocodingUnavailable()
        params = {"q": query, "lang": language, "limit": limit,
                  "bbox": ",".join(str(v) for v in bbox)}
        try:
            async with asyncio.timeout(self.settings.timeout_seconds):
                async with self._client.stream("GET", self.settings.provider_url.rstrip("/") + "/api", params=params) as response:
                    if response.status_code == 429:
                        raise GeocodingRateLimited(
                            retry_after_seconds(response.headers.get("Retry-After"), self.wall_clock()), "provider",
                        )
                    if response.status_code != 200:
                        raise GeocodingUnavailable()
                    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                        raise GeocodingBadResponse()
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=4096):
                        body.extend(chunk)
                        if len(body) > MAX_BODY_BYTES:
                            raise GeocodingBadResponse()
                    try:
                        payload = json.loads(body)
                    except (ValueError, UnicodeError, RecursionError):
                        raise GeocodingBadResponse() from None
                    return normalize_photon(payload)
        except (TimeoutError, httpx2.TimeoutException):
            raise GeocodingTimeout() from None
        except httpx2.HTTPError:
            raise GeocodingUnavailable() from None

    async def aclose(self) -> None:
        if not self._closed:
            self._closed = True
            await self._client.aclose()

"""Offline-testable W17 geocoding foundation. No API handlers or route calculation."""

from __future__ import annotations

import asyncio
import math
import time
import unicodedata
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Protocol

from backend.app.settings import GeocodingSettings

BBox = tuple[float, float, float, float]


class GeocodingError(Exception):
    code = "geocoder_unavailable"

    def __init__(self) -> None:
        super().__init__(self.code)


class GeocodingTimeout(GeocodingError):
    code = "geocoder_timeout"


class GeocodingUnavailable(GeocodingError):
    pass


class GeocodingBadResponse(GeocodingError):
    code = "geocoder_bad_response"


class GeocodingNotConfigured(GeocodingError):
    code = "geocoder_not_configured"


class GeocodingRateLimited(GeocodingError):
    def __init__(self, retry_after_seconds: float, source: str = "local") -> None:
        self.source = source
        self.retry_after_seconds = max(1, math.ceil(retry_after_seconds))
        self.code = "provider_rate_limited" if source == "provider" else "local_rate_limited"
        super().__init__()


@dataclass(frozen=True)
class CandidateSource:
    provider: str
    object_id: str
    attribution: str
    attribution_url: str | None


@dataclass(frozen=True)
class Candidate:
    id: str
    label: str
    lat: float
    lon: float
    source: CandidateSource
    coverage: str = "unknown"
    synthetic: bool = False


@dataclass(frozen=True)
class SearchResult:
    data_pack: str
    query: str
    provider: str
    candidates: tuple[Candidate, ...]


@dataclass(frozen=True)
class GeocodingContext:
    """Trusted registry/coverage input, never constructed from a client URL or bbox."""

    data_pack: str
    graph_version: str
    coverage_version: str
    bbox: BBox

    def __post_init__(self) -> None:
        if not all(
            isinstance(v, str) and v.strip()
            for v in (
                self.data_pack,
                self.graph_version,
                self.coverage_version,
            )
        ):
            raise ValueError("Missing geocoding context identity")
        if (
            not isinstance(self.bbox, tuple)
            or len(self.bbox) != 4
            or any(type(v) not in (float, int) for v in self.bbox)
        ):
            raise ValueError("Invalid coverage bbox")
        a, b, c, d = self.bbox
        if not (-180 <= a <= c <= 180 and -90 <= b <= d <= 90):
            raise ValueError("Invalid coverage bbox")


class GeocodingProvider(Protocol):
    async def search(
        self,
        query: str,
        language: str,
        limit: int,
        bbox: BBox,
    ) -> tuple[Candidate, ...]: ...

    async def aclose(self) -> None: ...


def normalize_query(query: str) -> str:
    if not isinstance(query, str) or any(unicodedata.category(c).startswith("C") for c in query):
        raise ValueError("Query must be plain text")
    query = " ".join(unicodedata.normalize("NFKC", query).split())
    if not 3 <= len(query) <= 200:
        raise ValueError("Query must contain 3 to 200 characters")
    return query


class DemoCatalogProvider:
    """Two explicitly synthetic places bound to existing dev-mini-v1 nodes."""

    _entries = (
        ("1", "Учебный терминал A", 29.75, -95.4, ("terminal a", "терминал а")),
        ("6", "Учебный терминал Б", 29.75, -95.34, ("terminal b", "терминал б")),
    )

    async def search(
        self, query: str, language: str, limit: int, bbox: BBox
    ) -> tuple[Candidate, ...]:
        matches = []
        for node_id, label, lat, lon, aliases in self._entries:
            if any(query.casefold() in text.casefold() for text in (label, *aliases)):
                matches.append(
                    Candidate(
                        id=f"demo:dev-mini:{node_id}",
                        label=label + " · синтетический объект",
                        lat=lat,
                        lon=lon,
                        synthetic=True,
                        source=CandidateSource(
                            "demo-catalog",
                            node_id,
                            "Freight Disruption Radar synthetic fixture",
                            None,
                        ),
                    )
                )
        return tuple(matches[:limit])

    async def aclose(self) -> None:
        pass


class GeocodingService:
    """Single-event-loop, single-worker cache/limiter; explicit lifecycle ownership."""

    def __init__(
        self,
        settings: GeocodingSettings,
        provider: GeocodingProvider | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.settings = settings
        self.provider = provider
        self.clock = clock
        self.demo = DemoCatalogProvider()
        self._cache: OrderedDict[tuple, tuple[float, tuple[Candidate, ...]]] = OrderedDict()
        self._inflight: dict[tuple, asyncio.Task] = {}
        self._next_attempt = 0.0
        self._closed = False
        self._observed_at: float | None = None
        self._provider_reason: str | None = None

    async def search(
        self,
        context: GeocodingContext,
        query: str,
        language: str = "en",
        limit: int = 5,
    ) -> SearchResult:
        if self._closed:
            raise GeocodingUnavailable()
        query = normalize_query(query)
        if language not in {"en", "ru", "de", "nl", "fr"}:
            raise ValueError("Unsupported search language")
        if type(limit) is not int or not 1 <= limit <= 5:
            raise ValueError("Search limit must be in 1..5")
        demo = context.data_pack == "dev-mini"
        if demo and context.graph_version != "dev-mini-v1":
            raise ValueError("Demo catalog graph mismatch")
        provider = self.demo if demo else self.provider
        if not demo and (self.settings.provider == "off" or provider is None):
            raise GeocodingNotConfigured()
        provider_name = "demo-catalog" if demo else "photon"
        # A service owns one immutable provider configuration. Context includes coverage identity.
        key = (provider_name, self.settings.provider_url, context, query, language, limit)
        cached = self._cache.get(key)
        if cached and cached[0] > self.clock():
            self._cache.move_to_end(key)
            candidates = cached[1]
        else:
            self._cache.pop(key, None)
            task = self._inflight.get(key)
            if task is None:
                if len(self._inflight) >= self.settings.cache_max_entries:
                    raise GeocodingRateLimited(1)
                if not demo:
                    now = self.clock()
                    if now < self._next_attempt:
                        raise GeocodingRateLimited(self._next_attempt - now)
                    self._next_attempt = now + 1 / self.settings.rate_limit_rps
                task = asyncio.create_task(
                    self._search(key, provider, context, query, language, limit)
                )
                self._inflight[key] = task
                # Consume abandoned waiter exceptions; cancellation of one caller must not
                # cancel a shared upstream request or leave an unobserved task exception.
                task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
            candidates = await asyncio.shield(task)
        return SearchResult(context.data_pack, query, provider_name, candidates)

    async def _search(
        self, key, provider, context, query, language, limit
    ) -> tuple[Candidate, ...]:
        try:
            try:
                async with asyncio.timeout(self.settings.timeout_seconds):
                    candidates = await provider.search(query, language, limit, context.bbox)
            except TimeoutError:
                raise GeocodingTimeout() from None
            if provider is not self.demo:
                self._observed_at, self._provider_reason = self.clock(), None
            a, b, c, d = context.bbox
            candidates = tuple(
                replace(v, coverage="inside")
                for v in candidates
                if a <= v.lon <= c and b <= v.lat <= d
            )[:limit]
            ttl = (
                self.settings.cache_ttl_seconds
                if candidates
                else min(30, self.settings.cache_ttl_seconds)
            )
            self._cache[key] = (self.clock() + ttl, candidates)
            self._cache.move_to_end(key)
            while len(self._cache) > self.settings.cache_max_entries:
                self._cache.popitem(last=False)
            return candidates
        except GeocodingError as exc:
            if provider is not self.demo:
                self._observed_at, self._provider_reason = self.clock(), exc.code
            if isinstance(exc, GeocodingRateLimited):
                self._next_attempt = max(
                    self._next_attempt, self.clock() + min(60, exc.retry_after_seconds)
                )
            raise
        finally:
            self._inflight.pop(key, None)

    def observation(self) -> tuple[str, str | None]:
        """No network probe. Cached answers do not renew live-provider evidence."""
        if self._closed:
            return "unavailable", "geocoder_unavailable"
        if self.settings.provider == "off" or self.provider is None:
            return "unavailable", "geocoder_not_configured"
        if self._observed_at is None or self.clock() - self._observed_at >= 60:
            return "unknown", "provider_not_probed"
        if self._provider_reason == "provider_rate_limited" and self.clock() >= self._next_attempt:
            return "unknown", "provider_not_probed"
        return ("unavailable", self._provider_reason) if self._provider_reason else ("ready", None)

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        tasks = list(self._inflight.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._cache.clear()
        if self.provider is not None:
            await self.provider.aclose()

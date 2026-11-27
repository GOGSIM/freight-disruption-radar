"""Bounded, app-local encoded road snapshots; no browser or PostGIS data cache."""

from __future__ import annotations

import gzip
import re
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

from fastapi import Response

from backend.app.routing import _uses_postgis, road_feature_collection


def accepts_gzip(value: str) -> bool:
    """Respect explicit exclusions and an explicit preference for identity.

    Absent/empty Accept-Encoding keeps the existing uncompressed response.
    A wildcard never overrides an explicit gzip;q=0.
    """
    weights = {}
    for item in value.lower().split(","):
        coding, *parameters = (p.strip() for p in item.split(";"))
        quality = "1"
        if parameters:
            quality = parameters[0][2:].strip() if parameters[0].startswith("q=") else "invalid"
        weight = (
            float(quality) if re.fullmatch(r"(?:0(?:\.\d{0,3})?|1(?:\.0{0,3})?)", quality) else 0
        )
        weights[coding] = min(weights.get(coding, 1), weight)
    weight = weights.get("gzip", weights.get("*", 0))
    return weight > 0 and weight >= weights.get("identity", 0)


@dataclass(frozen=True)
class EncodedRoads:
    snapshot: object
    identity: bytes
    compressed: bytes | None

    @property
    def size(self):
        return len(self.identity) + len(self.compressed or b"")


class RoadResponses:
    """File snapshots are immutable for the lifetime of their registry entry.

    New snapshot objects, even with the same version text, invalidate the entry.
    Dynamic PostGIS geometry is read and validated for every request so a cached
    success cannot conceal a DB outage, missing rows or a source-mode change.
    """

    def __init__(self, registry=None, *, max_bytes=64 * 1024 * 1024, max_entries=3):
        self.registry = registry
        self.max_bytes, self.max_entries = max_bytes, max_entries
        self._entries = OrderedDict()
        self._bytes = 0
        self._lock = Lock()

    def _encode(self, pack, snapshot, registry):
        model = road_feature_collection(pack, registry=registry)
        raw = model.model_dump_json().encode("utf-8")
        compressed = gzip.compress(raw, compresslevel=1, mtime=0) if len(raw) >= 1024 else None
        if compressed is not None and len(compressed) >= len(raw):
            compressed = None
        return EncodedRoads(snapshot, raw, compressed)

    def response(self, pack, accept_encoding="", *, registry=None):
        registry = self.registry if registry is None else registry
        snapshot = registry.entry_for(pack).snapshot
        if _uses_postgis(snapshot):
            encoded = self._encode(pack, snapshot, registry)
        else:
            # Single construction per snapshot under concurrent first loads. The
            # sync route runs in a worker thread, not the ASGI event loop.
            with self._lock:
                cached = self._entries.pop(pack, None)
                if cached is not None:
                    self._bytes -= cached.size
                encoded = (
                    cached
                    if cached is not None and cached.snapshot is snapshot
                    else self._encode(pack, snapshot, registry)
                )
                if encoded.size <= self.max_bytes and self.max_entries > 0:
                    while self._entries and (
                        len(self._entries) >= self.max_entries
                        or self._bytes + encoded.size > self.max_bytes
                    ):
                        _, removed = self._entries.popitem(last=False)
                        self._bytes -= removed.size
                    self._entries[pack] = encoded
                    self._bytes += encoded.size
        use_gzip = encoded.compressed is not None and accepts_gzip(accept_encoding)
        # Never reuse Response objects: correlation and CORS headers belong to
        # this request, not to the cached geometry bytes.
        return Response(
            content=encoded.compressed if use_gzip else encoded.identity,
            media_type="application/json",
            headers={
                "Vary": "Accept-Encoding",
                "Cache-Control": "no-store",
                **({"Content-Encoding": "gzip"} if use_gzip else {}),
            },
        )

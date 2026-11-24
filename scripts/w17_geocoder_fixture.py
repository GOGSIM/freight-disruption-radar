"""Real FastAPI/geocoder with deterministic transport, only for the wire project."""

import asyncio
import os

import httpx2

from backend.app.geocoding import GeocodingService
from backend.app.geocoding_providers.photon import PhotonProvider
from backend.app.main import create_app
from backend.app.settings import GeocodingSettings


def factory(options):
    async def respond(request):
        if "timeout" in request.url.params["q"]:
            await asyncio.sleep(6)
        return httpx2.Response(429, headers={"Retry-After": "3"})

    return GeocodingService(
        options, PhotonProvider(options, transport=httpx2.MockTransport(respond))
    )


if os.getenv("W17_WIRE_FIXTURE") != "1":
    raise RuntimeError("Explicit wire fixture opt-in is required")

app = create_app(
    geocoding_options=GeocodingSettings(provider="photon", timeout_seconds=5),
    geocoding_service_factory=factory,
)

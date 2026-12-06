# Geocoding contract fixtures

The active endpoint definitions are in [OpenAPI](../openapi-v1.json) and the
[geocoding guide](../../docs/api/geocoding.md).

This directory retains [JSON fixtures](examples/) used by
[backend contract tests](../../backend/tests/test_w17_draft_contracts.py) and the
frontend analytics-shell checks. The directory and fixture names are stable
consumer paths; the earlier design proposals have been removed.

Fixtures cover capabilities, search, coordinate resolution, identity conflicts,
invalid requests, and unavailable services. Provider examples explicitly marked
synthetic are test payloads, not observed live addresses. Error status codes
appear in the relevant filenames.

Test thresholds are not production defaults. Enabling Photon or endpoint
policies requires explicit server configuration as described in the guide.

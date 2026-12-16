---
id: 20261215-in-repo-api-client
status: accepted
---

# Keep the ATOLL StreamSDK API client inside the repository

## Context

ATOLL Signature streamers (SDA200, ST200, ST300, SDA300, MS120) expose an undocumented local HTTP API (StreamUnlimited
StreamSDK). A small async Python client (`aioatoll`, ~650 lines, depending only on `aiohttp`, which Home Assistant
already ships) was written by the maintainer, but it is not published on PyPI. Home Assistant custom integrations
installed via HACS can only declare `requirements` that pip can resolve from PyPI or a pinned package URL.

## Considered options

- **Publish `aioatoll` to PyPI and depend on it in `manifest.json`**: follows the upstream Home Assistant Core
  convention and allows external reuse, at the cost of maintaining a second repository, release pipeline and version
  pinning cycle for a niche single-maintainer client.
- **Integrate the client in `custom_components/atoll_streamer/api/`**: keeps the client and integration in lockstep,
  requires zero external runtime dependencies beyond Core's `aiohttp`, and still maintains a clean package boundary
  with no Home Assistant imports inside `api/`.

## Decision

Copy the `aioatoll` modules (`client.py`, `models.py`, `exceptions.py`) directly into
`custom_components/atoll_streamer/api/` instead of publishing a separate PyPI package.

## Consequences

- `manifest.json` keeps `"requirements": []`; no PyPI release is needed to ship API fixes alongside integration changes.
- `api/` must remain free of `homeassistant` imports so it stays independently testable and can still be extracted to
  PyPI later if upstreaming to Home Assistant Core is ever pursued.

"""OpenAPI surface snapshot test.

Catches accidental API contract changes. The intent is *not* to lock
the schema forever — when you change an endpoint on purpose, you
regenerate the snapshot:

    UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest \\
        apps/api/tests/test_openapi_snapshot.py

…and commit the diff. That makes "did this PR change the public
contract?" reviewable in code review instead of by reading every
route file.

We snapshot a *digest* of the surface (method + path + parameter
names + status codes) rather than the full openapi.json, because
the full doc churns on every Python type-hint tweak. The digest is
stable, human-readable, and fits in a code review.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

SNAPSHOT_PATH = Path(__file__).parent / "snapshots" / "openapi_surface.json"


def _surface_digest(spec: dict) -> dict:
    """Reduce the full openapi.json to a comparable surface map.

    Each entry shape:
      {
        "<path>": {
          "<method>": {
            "operation_id": str | None,
            "parameters": sorted list of param names,
            "request_body": list of mime types,
            "responses": sorted list of status codes
          }
        }
      }
    """
    out: dict = {}
    for path, methods in sorted(spec.get("paths", {}).items()):
        out[path] = {}
        for method, op in sorted(methods.items()):
            params = sorted(
                f'{p.get("in", "?")}:{p.get("name", "?")}'
                for p in op.get("parameters", [])
            )
            request_body = sorted(
                (op.get("requestBody") or {}).get("content", {}).keys()
            )
            responses = sorted((op.get("responses") or {}).keys())
            out[path][method] = {
                "operation_id": op.get("operationId"),
                "parameters": params,
                "request_body": request_body,
                "responses": responses,
            }
    return out


def test_openapi_surface_matches_snapshot(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    current = _surface_digest(response.json())

    if os.environ.get("UPDATE_OPENAPI_SNAPSHOT") == "1":
        SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_PATH.write_text(json.dumps(current, indent=2) + "\n")
        return

    assert SNAPSHOT_PATH.exists(), (
        f"OpenAPI snapshot not found at {SNAPSHOT_PATH}. "
        "Generate one with UPDATE_OPENAPI_SNAPSHOT=1 pytest …"
    )

    expected = json.loads(SNAPSHOT_PATH.read_text())

    if current == expected:
        return

    # Build a diff-friendly error message: which paths added/removed
    # and which existing ones changed shape.
    cur_paths = set(current)
    exp_paths = set(expected)
    added = cur_paths - exp_paths
    removed = exp_paths - cur_paths
    changed = sorted(
        p for p in cur_paths & exp_paths if current[p] != expected[p]
    )

    lines = ["OpenAPI surface drifted from snapshot."]
    if added:
        lines.append(f"  + new paths: {sorted(added)}")
    if removed:
        lines.append(f"  - removed paths: {sorted(removed)}")
    if changed:
        lines.append(f"  ~ shape changed for: {changed}")
    lines.append(
        "  Regenerate with: UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest "
        "apps/api/tests/test_openapi_snapshot.py"
    )
    raise AssertionError("\n".join(lines))

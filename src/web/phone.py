"""What a phone needs to install the app: its manifest and its service worker."""

import hashlib
from pathlib import Path

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from web.rendering import render

STATIC = Path(__file__).parent / "static"

MANIFEST = {
    "id": "/",
    "name": "ExCal",
    "description": "Track expenses against your salary and goals",
    "start_url": "/",
    "scope": "/",
    "display": "standalone",
    "theme_color": "#176b4d",
    "background_color": "#f5f7f5",
    "icons": [
        {"src": f"/static/{name}", "sizes": sizes, "type": "image/png", "purpose": purpose}
        for name, sizes, purpose in [
            ("icon-192.png", "192x192", "any"),
            ("icon-512.png", "512x512", "any"),
            ("icon-maskable-512.png", "512x512", "maskable"),
        ]
    ],
}

router = APIRouter()


@router.get("/manifest.webmanifest")
def show_manifest() -> Response:
    return JSONResponse(MANIFEST, media_type="application/manifest+json")


# At the top of the site, because a service worker only covers the folder it is served from
@router.get("/service-worker.js")
def show_service_worker(request: Request) -> Response:
    files, version = _static_files()
    return render(
        request, "service-worker.js", media_type="text/javascript", files=files, version=version
    )


def _static_files() -> tuple[list[str], str]:
    """The address of every static file, and a version that changes when any of them does."""
    files = []
    digest = hashlib.sha256()
    for path in sorted(path for path in STATIC.rglob("*") if path.is_file()):
        address = f"/static/{path.relative_to(STATIC).as_posix()}"
        files.append(address)
        digest.update(address.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return files, digest.hexdigest()[:16]

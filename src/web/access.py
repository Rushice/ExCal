"""The rules that apply to every request, whatever page it is for."""

import re

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from web.rendering import render_error

# This computer, or a name that Tailscale gives it
ALLOWED_HOST = re.compile(r"(localhost|127\.0\.0\.1|([a-z0-9-]+\.)+ts\.net)(:[0-9]+)?", re.IGNORECASE)

HEADERS = {
    # Load and send nothing elsewhere, and don't let other sites show the app in a frame
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    # Not no-referrer, which makes browsers send "Origin: null" with the app's own forms
    "Referrer-Policy": "same-origin",
    # Lets app.js tell the app's replies from those of a proxy that couldn't reach it
    "X-ExCal": "1",
}

# Every other method may change something
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class AccessRules:
    """
    Refuse requests for other hosts and changes sent by other sites, and add the security
    headers to every response, even if something goes wrong while making it.

    Without the host check, another site could point its own name at this computer and
    read the pages as if they were its own. Without the origin check, it could send changes.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        is_static = scope["path"].startswith("/static/")
        has_started = False

        async def send_with_headers(message: Message) -> None:
            nonlocal has_started
            if message["type"] == "http.response.start":
                has_started = True
                headers = MutableHeaders(scope=message)
                headers.update(HEADERS)
                # Static files can be kept, but browsers must check that they are up to date
                headers["Cache-Control"] = "no-cache" if is_static else "no-store"
            await send(message)

        if not _has_allowed_host(request):
            app = _refuse_host(request)
        elif request.method not in SAFE_METHODS and not _is_from_own_page(request):
            app = _refuse_origin(request)
        else:
            app = self.app
        try:
            await app(scope, receive, send_with_headers)
        except Exception:
            # Handled here, as the framework's own error page wouldn't get the headers
            if not has_started:
                await _report_unexpected_error(request)(scope, receive, send_with_headers)
            raise  # The server logs it, with its traceback


def _has_allowed_host(request: Request) -> bool:
    hosts = request.headers.getlist("host")
    return len(hosts) == 1 and ALLOWED_HOST.fullmatch(hosts[0]) is not None


def _is_from_own_page(request: Request) -> bool:
    """
    Whether the request comes from the host and port that it was sent to.

    Schemes aren't compared, because HTTPS ends at Tailscale and the rest of the way is HTTP.
    """
    origins = request.headers.getlist("origin")
    if len(origins) != 1:
        return False
    scheme, _, address = origins[0].partition("://")
    return scheme in ("http", "https") and address.lower() == request.headers["host"].lower()


def _refuse_host(request: Request) -> ASGIApp:
    message = "ExCal can't be opened from this address. Use localhost or its Tailscale name"
    # Another site may be the one reading this, so it says nothing about the owner's backups
    return render_error(request, 400, [message], find_backup_warning=lambda: None)


def _refuse_origin(request: Request) -> ASGIApp:
    message = "ExCal only accepts changes from its own pages. Reload the page and try again"
    return render_error(request, 403, [message])


def _report_unexpected_error(request: Request) -> ASGIApp:
    message = "ExCal ran into an unexpected problem. Its log has the details"
    # Looking for the warning may be what went wrong
    return render_error(request, 500, [message], find_backup_warning=lambda: None)

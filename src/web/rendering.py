"""Turning templates into responses. Every page, and every error, goes through render."""

from datetime import datetime
from pathlib import Path
from typing import Iterable

from fastapi import Request, Response
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from amount import format_money
from backups import fetch_warning
from config import Config
from errors import ConfigError, DatabaseBusyError, DatabaseError, ExCalError, NotFoundError

# The status for each kind of ExCalError. The closest class in this list is used
ERROR_STATUSES = {
    ExCalError: 400,
    NotFoundError: 404,
    ConfigError: 500,
    DatabaseError: 500,
    DatabaseBusyError: 503,
}
REFUSED_CHANGE = 422  # Used instead of 400 when something was to be changed


def render(
    request: Request,
    template: str,
    status: int = 200,
    media_type: str = "text/html",
    **context: object,
) -> Response:
    return _templates.TemplateResponse(
        request, template, context, status_code=status, media_type=media_type
    )


def _backup_warning() -> str | None:
    try:
        folder = Config().backups
    except ConfigError:
        return None  # Pages that use the config show this error themselves
    return fetch_warning(folder) if folder else None


def render_error(
    request: Request,
    status: int,
    messages: Iterable[str],
    warnings: Iterable[str] = (),
    **context: object,
) -> Response:
    """Show errors on a page of their own or, if a form was sent, beside it."""
    context |= {"messages": messages, "warnings": warnings}
    if "HX-Request" not in request.headers:
        return render(request, "error.html", status, **context)
    response = render(request, "_errors.html", status, **context)
    # The rest of the form is left alone, with what was typed
    response.headers["HX-Retarget"] = "find .messages"
    response.headers["HX-Reswap"] = "innerHTML"
    return response


def error_status(request: Request, error: ExCalError) -> int:
    status = next(ERROR_STATUSES[kind] for kind in type(error).__mro__ if kind in ERROR_STATUSES)
    return REFUSED_CHANGE if status == 400 and request.method != "GET" else status


def _month_name(month: str) -> str:
    """Show 2026-03 as March 2026."""
    return datetime.strptime(month, "%Y-%m").strftime("%B %Y")


def _short_date(date: str) -> str:
    """Show 2026-03-05 as 5 Mar, for places that already show the year."""
    day = datetime.strptime(date, "%Y-%m-%d")
    return f"{day.day} {day:%b}"


def _full_date(date: str) -> str:
    """Show 2026-03-05 as 5 Mar 2026."""
    return f"{_short_date(date)} {date[:4]}"


_templates = Jinja2Templates(
    env=Environment(
        loader=FileSystemLoader(Path(__file__).parent / "templates"),
        autoescape=True,  # Text typed by the user is never treated as HTML
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
)
# Called by base.html, so that only full pages look for it
_templates.env.globals["find_backup_warning"] = _backup_warning
_templates.env.filters.update(
    money=format_money, month_name=_month_name, short_date=_short_date, full_date=_full_date
)

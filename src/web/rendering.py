"""Turning templates into responses. Every page, and every error, goes through render."""

from datetime import datetime
from pathlib import Path

from fastapi import Request, Response
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from amount import format_money


def render(request: Request, template: str, status: int = 200, **context: object) -> Response:
    return _templates.TemplateResponse(request, template, context, status_code=status)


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
_templates.env.filters.update(
    money=format_money, month_name=_month_name, short_date=_short_date, full_date=_full_date
)

from datetime import datetime

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from periods import month_key, parse_month_key, parse_year_key, shift_month
from web.pages.salary import salary_form
from web.rendering import render
from web.tracker import request_tracker

router = APIRouter()


@router.get("/summary/{period}")
def show_summary(request: Request, period: str) -> Response:
    """Summarise a month given as YYYY-MM, or a year given as YYYY."""
    if "-" in period:
        return _show_month(request, parse_month_key(period))
    return _show_year(request, parse_year_key(period))


@router.get("/summary")
def jump_to_summary(period: str | None = None) -> Response:
    """Where the form for choosing a period goes. Without one, it is the current month."""
    if period is None:
        period = month_key(parse_month_key(None))
    return RedirectResponse(f"/summary/{_checked(period)}", status_code=303)


def _checked(period: str) -> str:
    """The period, if it is one, so that nothing else can end up in a redirect."""
    if "-" in period:
        return month_key(parse_month_key(period))
    return str(parse_year_key(period))


def _show_month(request: Request, month: datetime) -> Response:
    with request_tracker() as tracker:
        summary = tracker.view_summary(str(month.year), str(month.month))
    previous, following = shift_month(month, -1), shift_month(month, 1)
    return render(
        request,
        "summary_month.html",
        salary_form=salary_form,
        summary=summary,
        month=month_key(month),
        year=month.year,
        previous=previous and month_key(previous),
        next=following and month_key(following),
    )


def _show_year(request: Request, year: int) -> Response:
    with request_tracker() as tracker:
        summary = tracker.view_summary(str(year))
    start = datetime(year, 1, 1)
    previous, following = shift_month(start, -12), shift_month(start, 12)
    return render(
        request,
        "summary_year.html",
        summary=summary,
        year=year,
        months=[f"{year}-{number:02d}" for number in range(1, 13)],
        previous=previous and previous.year,
        next=following and following.year,
    )

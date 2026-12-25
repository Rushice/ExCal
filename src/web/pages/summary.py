from typing import Optional

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from periods import parse_period_key
from web.pages.salary import salary_form
from web.rendering import render
from web.tracker import request_tracker

router = APIRouter()


@router.get("/summary/{period}")
def show_summary(request: Request, period: str) -> Response:
    """Summarise a month given as YYYY-MM, or a year given as YYYY."""
    with request_tracker() as tracker:
        view = tracker.view_period_summary(period)
    template = "summary_year.html" if view.period.month is None else "summary_month.html"
    return render(request, template, view=view, salary_form=salary_form)


@router.get("/summary")
def jump_to_summary(period: Optional[str] = None) -> Response:
    """Where the form for choosing a period goes. Without one, it is the current month."""
    return RedirectResponse(f"/summary/{parse_period_key(period).key}", status_code=303)

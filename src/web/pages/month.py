from typing import Annotated, Optional

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from periods import month_key, parse_month_key
from web.pages.salary import salary_form
from web.pages.expenses import NewExpense
from web.rendering import render
from web.shown_month import ListOptions, month_context
from web.tracker import request_tracker

router = APIRouter()

Options = Annotated[ListOptions, Query()]


@router.get("/")
def show_current_month(request: Request, options: Options) -> Response:
    return _show_month(request, None, options)


@router.get("/month/{month}")
def show_month(request: Request, month: str, options: Options) -> Response:
    return _show_month(request, month, options)


@router.get("/month")
def jump_to_month(month: str = "") -> Response:
    """Where the form for choosing a month goes, since a form can't fill in part of a path."""
    return RedirectResponse(f"/month/{month_key(parse_month_key(month))}", status_code=303)


def _show_month(request: Request, month: Optional[str], options: ListOptions) -> Response:
    with request_tracker() as tracker:
        context = month_context(tracker, month, options)
    return render(
        request,
        "month.html",
        form=NewExpense(),
        is_new_form=True,
        salary_form=salary_form,
        **context,
    )

from typing import Annotated, List, Optional

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from expense_tracker import SORT_KEYS
from periods import month_key, parse_month_key
from web.rendering import render
from web.tracker import request_tracker

router = APIRouter()

Categories = Annotated[List[str], Query(alias="category")]


@router.get("/")
def show_current_month(
    request: Request, categories: Categories = [], sort: str = "", reverse: bool = False
) -> Response:
    return _show_month(request, None, categories, sort, reverse)


@router.get("/month/{month}")
def show_month(
    request: Request, month: str, categories: Categories = [], sort: str = "", reverse: bool = False
) -> Response:
    return _show_month(request, month, categories, sort, reverse)


@router.get("/month")
def jump_to_month(month: str = "") -> Response:
    """Where the form for choosing a month goes, since a form can't fill in part of a path."""
    return RedirectResponse(f"/month/{month_key(parse_month_key(month))}", status_code=303)


def _show_month(
    request: Request, month: Optional[str], categories: List[str], sort: str, reverse: bool
) -> Response:
    with request_tracker() as tracker:
        view = tracker.view_month(month, categories, sort or None, reverse)
    return render(
        request, "month.html", view=view, sort=sort, reverse=reverse, sort_choices=list(SORT_KEYS)
    )

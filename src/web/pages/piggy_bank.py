from fastapi import APIRouter, Request, Response

from web.rendering import render
from web.tracker import request_tracker

router = APIRouter()


@router.get("/piggybank")
def show_piggy_bank(request: Request) -> Response:
    with request_tracker() as tracker:
        view = tracker.view_piggy_bank()
    return render(request, "piggy_bank.html", view=view)

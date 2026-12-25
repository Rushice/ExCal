from fastapi import APIRouter, Request, Response

from web.rendering import render
from web.tracker import request_tracker

router = APIRouter()


@router.get("/subscriptions")
def show_subscriptions(request: Request) -> Response:
    with request_tracker() as tracker:
        subscriptions = tracker.subscriptions_manager.subscriptions
    return render(request, "subscriptions.html", subscriptions=subscriptions)

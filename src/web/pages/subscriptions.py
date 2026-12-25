"""The subscriptions page, and changes to them."""

from typing import Annotated, Any, Dict

from fastapi import APIRouter, Form, Request, Response
from pydantic import BaseModel, Field

from amount import parse_amount
from config import Config
from errors import AlreadySavedError, ExCalError
from expense import Expense
from expense_tracker import ExpenseTracker
from printing import subscription_change_message
from web.forms import FormToken, category_names, new_form_token
from web.rendering import error_status, render
from web.tracker import request_tracker

router = APIRouter()


class SubscriptionDetails(BaseModel):
    """What was typed, so that it can be shown again if it is refused."""

    amount: str = ""
    category: str = ""
    description: str = ""
    date: str = ""


class NewSubscription(SubscriptionDetails):
    token: FormToken = Field(default_factory=new_form_token)


class SentSubscription(NewSubscription):
    token: FormToken  # Never made up for a form that was sent without one


@router.get("/subscriptions")
def show_subscriptions(request: Request) -> Response:
    with request_tracker() as tracker:
        context = _list_context(tracker)
    return render(request, "subscriptions.html", form=NewSubscription(), **context)


@router.post("/subscriptions")
def add_subscription(request: Request, form: Annotated[SentSubscription, Form()]) -> Response:
    try:
        with request_tracker() as tracker:
            try:
                # Before looking at what was typed, which may have changed since it was saved
                tracker.store.check_form_token(form.token)
                added = tracker.subscriptions_manager.add_subscription(
                    parse_amount(form.amount),
                    form.category,
                    form.description,
                    form.date,
                    form_token=form.token,
                )
                confirmation = subscription_change_message("Added", added)
            except AlreadySavedError as e:
                confirmation = str(e)
            context = _list_context(tracker)
    except ExCalError as e:
        return _show_refused(request, "add_subscription.html", form, e)
    return render(
        request,
        "subscription_added.html",
        form=NewSubscription(),
        confirmation=confirmation,
        **context,
    )


@router.put("/subscriptions/{subscription_id}")
def update_subscription(
    request: Request, subscription_id: int, form: Annotated[SubscriptionDetails, Form()]
) -> Response:
    try:
        with request_tracker() as tracker:
            updated = tracker.subscriptions_manager.update_subscription(
                subscription_id,
                parse_amount(form.amount),
                form.category,
                form.description,
                form.date,
            )
            context = _list_context(tracker)
    except ExCalError as e:
        response = _show_refused(
            request, "edit_subscription.html", form, e, subscription_id=subscription_id
        )
        # Replace the form, not the list as when it is saved
        response.headers["HX-Retarget"] = "this"
        response.headers["HX-Reswap"] = "outerHTML"
        return response
    return _show_changed_list(request, subscription_change_message("Updated", updated), context)


@router.delete("/subscriptions/{subscription_id}")
def delete_subscription(request: Request, subscription_id: int) -> Response:
    with request_tracker() as tracker:
        deleted = tracker.subscriptions_manager.delete_subscription(subscription_id)
        context = _list_context(tracker)
    return _show_changed_list(request, subscription_change_message("Deleted", deleted), context)


def _list_context(tracker: ExpenseTracker) -> Dict[str, Any]:
    """What subscription_list.html shows: each subscription, and the form that edits it."""
    return {
        "subscriptions": [
            (subscription, _edit_form(subscription))
            for subscription in tracker.subscriptions_manager.subscriptions
        ],
        "categories": category_names(tracker.category_manager.categories),
    }


def _edit_form(subscription: Expense) -> SubscriptionDetails:
    return SubscriptionDetails(
        amount=f"{subscription.amount:.2f}",
        category=subscription.category,
        description=subscription.description,
        date=subscription.date,
    )


def _show_changed_list(request: Request, change: str, context: Dict[str, Any]) -> Response:
    return render(request, "subscription_list.html", change=change, **context)


def _show_refused(
    request: Request, template: str, form: SubscriptionDetails, error: ExCalError, **context: object
) -> Response:
    """Show a form again with what was typed, without the database, which may be what went wrong."""
    return render(
        request,
        template,
        error_status(request, error),
        form=form,
        categories=category_names(Config().categories),
        messages=[str(error)],
        **context,
    )

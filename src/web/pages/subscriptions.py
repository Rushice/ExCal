"""The subscriptions page, and changes to them."""

from typing import Annotated, Any, Dict

from fastapi import APIRouter, Form, Request, Response
from pydantic import Field

from amount import parse_amount
from config import Config
from errors import ExCalError
from expense import Expense
from expense_tracker import ExpenseTracker
from printing import subscription_change_message
from web.forms import FormToken, TypedDetails, category_names, new_form_token, save_once
from web.rendering import error_status, render
from web.tracker import request_tracker

router = APIRouter()


class NewSubscription(TypedDetails):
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
            _, confirmation = save_once(
                tracker,
                form.token,
                lambda: tracker.subscriptions_manager.add_subscription(
                    parse_amount(form.amount),
                    form.chosen_category,
                    form.description,
                    form.date,
                    form_token=form.token,
                ),
                lambda added: subscription_change_message("Added", added),
            )
            context = _list_context(tracker)
    except ExCalError as e:
        return _show_refused(request, "add_subscription.html", form, e)
    return render(
        request,
        "saved.html",
        reply="add_subscription.html",
        figures="subscription_list.html",
        form=NewSubscription(),
        confirmation=confirmation,
        **context,
    )


@router.put("/subscriptions/{subscription_id}")
def update_subscription(
    request: Request, subscription_id: int, form: Annotated[TypedDetails, Form()]
) -> Response:
    try:
        with request_tracker() as tracker:
            updated = tracker.subscriptions_manager.update_subscription(
                subscription_id,
                parse_amount(form.amount),
                form.chosen_category,
                form.description,
                form.date,
            )
            context = _list_context(tracker)
    except ExCalError as e:
        response = _show_refused(
            request, "edit_subscription.html", form, e, subscription_id=subscription_id
        )
        # Replace the form, not the page's message as when it is saved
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


def _edit_form(subscription: Expense) -> TypedDetails:
    return TypedDetails(
        amount=f"{subscription.amount:.2f}",
        category=subscription.category,
        description=subscription.description,
        date=subscription.date,
    )


def _show_changed_list(request: Request, confirmation: str, context: Dict[str, Any]) -> Response:
    return render(
        request,
        "saved.html",
        reply="_confirmation.html",
        figures="subscription_list.html",
        confirmation=confirmation,
        **context,
    )


def _show_refused(
    request: Request, template: str, form: TypedDetails, error: ExCalError, **context: object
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

"""Changes to expenses, sent from the month page."""

from typing import Annotated, Any, Dict, List

from fastapi import APIRouter, Form, Query, Request, Response
from pydantic import BaseModel, Field

from amount import parse_amount
from category import Category
from config import Config
from errors import AlreadySavedError, ExCalError
from printing import added_expense_message, deleted_expense_message, edited_expense_message
from web.forms import FormToken, new_form_token
from web.rendering import error_status, render
from web.shown_month import ShownMonth, changed_month_context, names_by_bracket
from web.tracker import request_tracker

router = APIRouter()


class NewExpense(BaseModel):
    """The form as typed, so that it can be shown again if it is refused."""

    token: FormToken = Field(default_factory=new_form_token)
    amount: str = ""
    category: str = ""
    description: str = ""
    date: str = ""
    from_piggy_bank: bool = False


class SentExpense(NewExpense):
    token: FormToken  # Never made up for a form that was sent without one


class EditedExpense(BaseModel):
    """
    All of an expense's details as typed, whether or not they were changed.

    A field that was left blank arrives as if it wasn't sent, so it can't mean "unchanged".
    """

    amount: str = ""
    category: str = ""
    description: str = ""
    date: str = ""


def add_form_context(
    categories: List[Category], form: NewExpense | None = None
) -> Dict[str, Any]:
    """What add_expense.html shows, besides the month. It is a new form unless one is given."""
    return {
        "form": form or NewExpense(),
        "is_new_form": form is None,
        "categories": names_by_bracket(categories),
    }


@router.post("/expenses")
def add_expense(
    request: Request,
    shown: Annotated[ShownMonth, Query()],
    form: Annotated[SentExpense, Form()],
) -> Response:
    added = None
    try:
        with request_tracker() as tracker:
            try:
                # Before looking at what was typed, which may have changed since it was saved
                tracker.store.check_form_token(form.token)
                added = tracker.add_expense(
                    parse_amount(form.amount),
                    form.category,
                    form.description,
                    form.date,
                    form.from_piggy_bank,
                    form_token=form.token,
                )
                confirmation = added_expense_message(added)
            except AlreadySavedError as e:
                confirmation = str(e)
            context = changed_month_context(tracker, shown)
            context |= add_form_context(tracker.category_manager.categories)
    except ExCalError as e:
        # This can't use the database, which may be what went wrong
        context = add_form_context(Config().categories, form)
        status = error_status(request, e)
        return render(request, "add_expense.html", status, shown=shown, messages=[str(e)], **context)
    return render(
        request,
        "expense_added.html",
        confirmation=confirmation,
        saved_month=added and added.date[:7],
        **context,
    )


# A refused edit or delete isn't handled here: its message is shown beside the form, which
# stays on the page as it is


@router.patch("/expenses/{expense_id}")
def edit_expense(
    request: Request,
    expense_id: int,
    shown: Annotated[ShownMonth, Query()],
    form: Annotated[EditedExpense, Form()],
) -> Response:
    with request_tracker() as tracker:
        edited = tracker.edit_expense(
            expense_id, parse_amount(form.amount), form.category, form.description, form.date
        )
        context = changed_month_context(tracker, shown)
    return render(
        request,
        "expense_changed.html",
        confirmation=edited_expense_message(),
        saved_month=edited.date[:7],
        **context,
    )


@router.delete("/expenses/{expense_id}")
def delete_expense(
    request: Request, expense_id: int, shown: Annotated[ShownMonth, Query()]
) -> Response:
    with request_tracker() as tracker:
        tracker.delete_expense(expense_id)
        context = changed_month_context(tracker, shown)
    return render(
        request,
        "expense_changed.html",
        confirmation=deleted_expense_message(),
        saved_month=None,
        **context,
    )

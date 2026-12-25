"""Changes to expenses, sent from the month page."""

from typing import Annotated, Any, Dict

from fastapi import APIRouter, Form, Query, Request, Response
from pydantic import Field

from amount import parse_amount
from config import Config
from errors import ExCalError
from printing import added_expense_message, deleted_expense_message, edited_expense_message
from web.forms import FormToken, TypedDetails, category_names, new_form_token, save_once
from web.rendering import error_status, render
from web.shown_month import ShownMonth, changed_month_context
from web.tracker import request_tracker

router = APIRouter()


class NewExpense(TypedDetails):
    token: FormToken = Field(default_factory=new_form_token)
    from_piggy_bank: bool = False


class SentExpense(NewExpense):
    token: FormToken  # Never made up for a form that was sent without one


class EditedExpense(TypedDetails):
    """The details as typed, and as they were when the page was made."""

    old_amount: str = ""
    old_category: str = ""
    old_description: str = ""
    old_date: str = ""

    @property
    def changes(self) -> Dict[str, Any]:
        """
        Only the details that were changed in the form, for the edit command.

        The page may be out of date, so sending the others would undo newer changes to them.
        """
        changes: Dict[str, Any] = {}
        if self.amount != self.old_amount:
            changes["amount"] = parse_amount(self.amount)
        if self.category != self.old_category:
            changes["category"] = self.chosen_category
        if self.description != self.old_description:
            changes["description"] = self.description
        if self.date != self.old_date:
            changes["date"] = self.date
        return changes


@router.post("/expenses")
def add_expense(
    request: Request,
    shown: Annotated[ShownMonth, Query()],
    form: Annotated[SentExpense, Form()],
) -> Response:
    try:
        with request_tracker() as tracker:
            added, confirmation = save_once(
                tracker,
                form.token,
                lambda: tracker.add_expense(
                    parse_amount(form.amount),
                    form.chosen_category,
                    form.description,
                    form.date,
                    form.from_piggy_bank,
                    form_token=form.token,
                ),
                added_expense_message,
            )
            context = changed_month_context(tracker, shown)
    except ExCalError as e:
        return render(
            request,
            "add_expense.html",
            error_status(request, e),
            shown=shown,
            form=form,
            is_new_form=False,
            # Not from the database, which may be what went wrong
            categories=category_names(Config().categories),
            messages=[str(e)],
        )
    return render(
        request,
        "saved.html",
        reply="add_expense.html",
        form=NewExpense(),
        is_new_form=True,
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
        edited = tracker.edit_expense(expense_id, **form.changes)
        context = changed_month_context(tracker, shown)
    return render(
        request,
        "saved.html",
        reply="_confirmation.html",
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
        "saved.html",
        reply="_confirmation.html",
        confirmation=deleted_expense_message(),
        **context,
    )

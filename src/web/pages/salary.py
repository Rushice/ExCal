"""Setting a month's salary, from the month page and from the month's summary."""

from typing import Annotated, Any, Dict, Literal, Tuple

from fastapi import APIRouter, Form, Query, Request, Response

from expense_tracker import ExpenseTracker
from periods import parse_month_key
from printing import salary_change_message
from web.amount_form import AmountForm, save_amount
from web.shown_month import ListOptions, ShownMonth, changed_month_context

router = APIRouter()


class SalaryPage(ListOptions):
    """The page that the form is on, and how its list is shown if it is the month page."""

    page: Literal["month", "summary"] = "month"


def salary_form(month: str, query: str, amount: str = "") -> AmountForm:
    """The query is a SalaryPage, so that the reply matches the page that the form is on."""
    return AmountForm(
        "set-salary", f"/months/{month}/salary?{query}", "New salary", "Set salary", amount
    )


@router.put("/months/{month}/salary")
def set_salary(
    request: Request,
    month: str,
    shown_on: Annotated[SalaryPage, Query()],
    amount: Annotated[str, Form()] = "",
) -> Response:
    target = parse_month_key(month)
    year, number = str(target.year), str(target.month)

    def save(tracker: ExpenseTracker, amount: float) -> Tuple[str, Dict[str, Any]]:
        confirmation = salary_change_message(tracker.set_salary(amount, year, number))
        if shown_on.page == "summary":
            summary = tracker.view_summary(year, number)
            return confirmation, {
                "figures": "summary_month_figures.html",
                "summary": summary,
                "month": month,
                "replaces_figures": True,
            }
        shown = ShownMonth(month=month, **shown_on.model_dump(exclude={"page"}))
        context = changed_month_context(tracker, shown)
        return confirmation, {"figures": "month_expenses.html"} | context

    return save_amount(request, salary_form(month, request.url.query, amount), save)

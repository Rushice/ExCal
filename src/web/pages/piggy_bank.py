from typing import Annotated, Any, Dict, Tuple

from fastapi import APIRouter, Form, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from amount import parse_amount
from errors import AlreadySavedError, ExCalError
from expense_tracker import ExpenseTracker
from periods import month_key, parse_month_key
from printing import balance_change_message, deposit_message, deposits_change_message
from web.amount_form import AmountForm, save_amount
from web.forms import FormToken, new_form_token
from web.rendering import error_status, render
from web.tracker import request_tracker

router = APIRouter()


class NewDeposit(BaseModel):
    """The form as typed, so that it can be shown again if it is refused."""

    token: FormToken = Field(default_factory=new_form_token)
    amount: str = ""
    take_out: bool = False


class SentDeposit(NewDeposit):
    token: FormToken  # Never made up for a form that was sent without one

    @property
    def signed_amount(self) -> float:
        """The amount, negative to take it out, for keypads without a minus key."""
        amount = parse_amount(self.amount)
        return -abs(amount) if self.take_out else amount


# ── the page ──────────────────────────────────────────────────────────────────


@router.get("/piggybank")
def show_piggy_bank(request: Request, month: str | None = None) -> Response:
    """Show the current month's deposits. The form for choosing another month goes here too."""
    if month is None:
        return _show_month(request, None)
    return RedirectResponse(f"/piggybank/{month_key(parse_month_key(month))}", status_code=303)


@router.get("/piggybank/{month}")
def show_piggy_bank_month(request: Request, month: str) -> Response:
    return _show_month(request, month)


def _show_month(request: Request, month: str | None) -> Response:
    with request_tracker() as tracker:
        view = tracker.view_piggy_bank(month)
    return render(
        request,
        "piggy_bank.html",
        view=view,
        deposit_form=NewDeposit(),
        deposits_form=_deposits_form(view.month),
        balance_form=_balance_form(view.month),
    )


def _deposits_form(month: str, amount: str = "") -> AmountForm:
    address = f"/months/{month}/deposits"
    return AmountForm("set-deposits", address, "The month's deposits", "Set deposits", amount)


def _balance_form(month: str, amount: str = "") -> AmountForm:
    """The month is the one whose deposits the page shows."""
    address = f"/piggybank/balance?month={month}"
    return AmountForm("set-balance", address, "New balance", "Set balance", amount)


# ── changes ───────────────────────────────────────────────────────────────────


@router.post("/months/{month}/deposits")
def add_deposit(request: Request, month: str, form: Annotated[SentDeposit, Form()]) -> Response:
    target = parse_month_key(month)
    try:
        with request_tracker() as tracker:
            try:
                # Before looking at what was typed, which may have changed since it was saved
                tracker.store.check_form_token(form.token)
                deposit = tracker.deposit(
                    form.signed_amount, str(target.year), str(target.month), form_token=form.token
                )
                confirmation = deposit_message(deposit)
            except AlreadySavedError as e:
                confirmation = str(e)
            figures = _changed_figures(tracker, month)
    except ExCalError as e:
        status = error_status(request, e)
        return render(
            request, "add_deposit.html", status, form=form, month=month, messages=[str(e)]
        )
    return render(
        request,
        "form_saved.html",
        form_template="add_deposit.html",
        form=NewDeposit(),
        month=month,
        confirmation=confirmation,
        **figures,
    )


@router.put("/months/{month}/deposits")
def set_deposits(request: Request, month: str, amount: Annotated[str, Form()] = "") -> Response:
    target = parse_month_key(month)

    def save(tracker: ExpenseTracker, amount: float) -> Tuple[str, Dict[str, Any]]:
        change = tracker.set_deposits(amount, str(target.year), str(target.month))
        return deposits_change_message(change), _changed_figures(tracker, month)

    return save_amount(request, _deposits_form(month, amount), save)


@router.put("/piggybank/balance")
def set_balance(request: Request, month: str, amount: Annotated[str, Form()] = "") -> Response:
    parse_month_key(month)

    def save(tracker: ExpenseTracker, amount: float) -> Tuple[str, Dict[str, Any]]:
        change = tracker.piggy_bank.set_balance(amount)
        return balance_change_message(change), _changed_figures(tracker, month)

    return save_amount(request, _balance_form(month, amount), save)


def _changed_figures(tracker: ExpenseTracker, month: str) -> Dict[str, Any]:
    """What form_saved.html needs to replace the figures on the page."""
    return {
        "figures": "piggy_bank_figures.html",
        "view": tracker.view_piggy_bank(month),
        "replaces_figures": True,
    }

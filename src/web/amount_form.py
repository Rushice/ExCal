"""The forms that overwrite one amount. Sending one again is safe, so they need no token."""

from dataclasses import dataclass, replace
from typing import Any, Callable, Dict, Tuple

from fastapi import Request, Response

from amount import parse_amount
from errors import ExCalError
from expense_tracker import ExpenseTracker
from web.rendering import error_status, render
from web.tracker import request_tracker


@dataclass
class AmountForm:
    """What amount_form.html shows."""

    id: str
    address: str
    label: str
    button: str
    amount: str = ""  # As typed, so that it can be shown again if it is refused


def save_amount(
    request: Request,
    form: AmountForm,
    save: Callable[[ExpenseTracker, float], Tuple[str, Dict[str, Any]]],
) -> Response:
    """
    Save the amount in the form, and reply with an empty form and the page's new figures.

    The save function returns its confirmation, and what form_saved.html needs for the figures.
    """
    try:
        with request_tracker() as tracker:
            confirmation, figures = save(tracker, parse_amount(form.amount))
    except ExCalError as e:
        status = error_status(request, e)
        return render(request, "amount_form.html", status, form=form, messages=[str(e)])
    return render(
        request,
        "form_saved.html",
        form_template="amount_form.html",
        form=replace(form, amount=""),
        confirmation=confirmation,
        **figures,
    )

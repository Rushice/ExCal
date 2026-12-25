"""What the forms have in common, such as the tokens that save each new thing only once."""

import secrets
from typing import Annotated, Callable, Dict, Iterable, List, Tuple

from pydantic import BaseModel, StringConstraints

from category import CONFIGURABLE_BRACKETS, Category
from errors import AlreadySavedError, ExCalError
from expense_tracker import ExpenseTracker

# In a form's model, this refuses a form that was sent without its token
FormToken = Annotated[str, StringConstraints(min_length=20, max_length=100)]


def new_form_token() -> str:
    """
    A one-time token for a new form.

    Give it to the command that saves the form, which records it. A form that wasn't saved
    keeps its token, so that sending it again is safe.
    """
    return secrets.token_urlsafe(16)


def save_once[T](
    tracker: ExpenseTracker, token: str, save: Callable[[], T], describe: Callable[[T], str]
) -> Tuple[T | None, str]:
    """
    Save a new thing, and return it with its confirmation.

    If the form was already saved, nothing is, and the message says so.
    """
    try:
        # Before looking at what was typed, which may have changed since it was saved
        tracker.store.check_form_token(token)
        saved = save()
    except AlreadySavedError as e:
        return None, str(e)
    return saved, describe(saved)


class TypedDetails(BaseModel):
    """The details of an expense or subscription as typed, so that a refused form can show them."""

    amount: str = ""
    category: str = ""
    description: str = ""
    date: str = ""

    @property
    def chosen_category(self) -> str:
        """The category, for the commands. Their own message for a blank one is about the CLI."""
        if not self.category.strip():
            raise ExCalError("Choose a category")
        return self.category


def category_names(categories: Iterable[Category]) -> Dict[str, List[str]]:
    """The names by budget bracket, for a form to group its choices."""
    names: Dict[str, List[str]] = {bracket: [] for bracket in CONFIGURABLE_BRACKETS}
    for category in categories:
        names[category.budget_bracket].append(category.name)
    return names

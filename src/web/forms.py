"""What the forms have in common, such as the tokens that save each new thing only once."""

import secrets
from typing import Annotated, Dict, Iterable, List

from pydantic import StringConstraints

from category import CONFIGURABLE_BRACKETS, Category

# In a form's model, this refuses a form that was sent without its token
FormToken = Annotated[str, StringConstraints(min_length=20, max_length=100)]


def new_form_token() -> str:
    """
    A one-time token for a new form.

    Give it to the command that saves the form, which records it. A form that wasn't saved
    keeps its token, so that sending it again is safe.
    """
    return secrets.token_urlsafe(16)


def category_names(categories: Iterable[Category]) -> Dict[str, List[str]]:
    """The names by budget bracket, which _category_choices.html shows as buttons."""
    names: Dict[str, List[str]] = {bracket: [] for bracket in CONFIGURABLE_BRACKETS}
    for category in categories:
        names[category.budget_bracket].append(category.name)
    return names

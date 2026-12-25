"""What the forms that add something have in common, so that each is only saved once."""

import secrets
from typing import Annotated

from pydantic import StringConstraints

# In a form's model, this refuses a form that was sent without its token
FormToken = Annotated[str, StringConstraints(min_length=20, max_length=100)]


def new_form_token() -> str:
    """
    A one-time token for a new form.

    Give it to the command that saves the form, which records it. A form that wasn't saved
    keeps its token, so that sending it again is safe.
    """
    return secrets.token_urlsafe(16)

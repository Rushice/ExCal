from contextlib import contextmanager
from typing import Iterator, List


class ExCalError(ValueError):
    """
    An expected error whose message can be shown directly to the user.

    Its warnings are those the command had found before it failed, to be shown too.
    """

    def __init__(self, message: str):
        super().__init__(message)
        self.warnings: List[str] = []


class NotFoundError(ExCalError):
    """There is nothing with the given ID, perhaps because it was deleted elsewhere."""


class AlreadySavedError(ExCalError):
    """The form was sent before and saved then, so nothing was changed this time."""


class ConfigError(ExCalError):
    """The config can't be used."""


class DatabaseError(ExCalError):
    """The database can't be used."""


class DatabaseBusyError(DatabaseError):
    """Another program is using the database, so trying again may work."""


@contextmanager
def warnings_kept(warnings: List[str]) -> Iterator[None]:
    """Attach the warnings found so far to an ExCalError raised in the block."""
    try:
        yield
    except ExCalError as e:
        e.warnings = warnings
        raise

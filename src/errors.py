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


@contextmanager
def warnings_kept(warnings: List[str]) -> Iterator[None]:
    """Attach the warnings found so far to an ExCalError raised in the block."""
    try:
        yield
    except ExCalError as e:
        e.warnings = warnings
        raise

import logging
from contextlib import contextmanager
from typing import Iterator

import expense_tracker
from config import Config
from expense_tracker import ExpenseTracker
from printing import created_database_message, upgraded_database_message

logger = logging.getLogger("excal")


@contextmanager
def request_tracker() -> Iterator[ExpenseTracker]:
    """
    Load the config and open the database for one request, and close it afterwards.

    Nothing is kept between requests, so each shows what is saved now. Use it in a with
    statement inside a route that is a plain def, not async def or a FastAPI dependency:
    the database can only be used in the thread that opened it.
    """
    with expense_tracker.open_tracker(Config()) as tracker:
        if tracker.store.created:
            logger.info(created_database_message(tracker.store.path))
        if tracker.store.backup is not None:
            logger.info(upgraded_database_message(tracker.store.path, tracker.store.backup))
        yield tracker

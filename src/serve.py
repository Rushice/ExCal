"""Starts the web app. It needs the web extra, so nothing in the CLI may import this."""

import logging
import sys

import uvicorn

from config import Config
from errors import ExCalError
from web.app import create_app
from web.tracker import request_tracker

# Never configurable: there is no login, so other devices must come through Tailscale
HOST = "127.0.0.1"


def main() -> None:
    port = Config().port
    with request_tracker():
        pass  # Report a database that can't be used now, not at the first request
    uvicorn.run(create_app(), host=HOST, port=port)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")
    try:
        main()
    except ExCalError as e:
        sys.exit(f"Error: {e}")

import argparse
import shlex
import sys
from typing import Callable

from errors import ExCalError

try:
    import readline  # noqa: F401 - gives input() line editing and history
except ImportError:
    pass  # Not available on Windows, where the terminal provides its own

PROMPT = "excal> "


def interactive_mode(
    parser: argparse.ArgumentParser, run_command: Callable[[argparse.Namespace], None]
) -> None:
    """Read commands until the user exits, running each as the command line would."""
    print("ExCal interactive mode. Type 'help' for commands or 'exit' to leave.")

    while True:
        try:
            line = input(PROMPT)
        except EOFError:  # Ctrl+D
            print()
            return
        except KeyboardInterrupt:  # Ctrl+C discards the current line
            print()
            continue

        try:
            words = shlex.split(line)
        except ValueError:
            print_error("Unmatched quote. Put text containing an apostrophe in double quotes")
            continue

        if not words:
            continue
        if words in (["exit"], ["quit"]):
            return
        if words[0] == "help":
            words = [*words[1:], "-h"]

        try:
            run_command(parser.parse_args(words))
        except ExCalError as e:
            print_error(str(e))
        except SystemExit:
            pass  # argparse has already printed the help or the error
        except KeyboardInterrupt:
            print("\nCancelled")


def print_error(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)

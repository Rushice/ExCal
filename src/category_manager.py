from difflib import get_close_matches
from typing import Iterable, Optional

from category import PIGGY_BANK, Category
from config import Config
from errors import ExCalError

# How alike a name must be to be suggested. Lower values suggest unrelated
# categories, such as Transport for "Sports".
SUGGESTION_CUTOFF = 0.75


def match_name(text: str, names: Iterable[str]) -> str:
    """
    Return the name meant by the text, ignoring case.

    The start of a name is enough if only one name starts that way. Anything less
    certain raises an ExCalError with suggestions instead of guessing, so that
    expenses are never filed under the wrong category.
    """
    names = list(names)
    if text in names:
        return text

    typed = text.strip().casefold()
    by_key = {name.casefold(): name for name in names}
    if typed in by_key:
        return by_key[typed]

    starts = [name for key, name in by_key.items() if typed and key.startswith(typed)]
    if len(starts) == 1:
        return starts[0]
    if starts:
        raise ExCalError(f"Category {text} could be {_join_or(starts)}")

    close = get_close_matches(typed, by_key, cutoff=SUGGESTION_CUTOFF)
    if close:
        suggestions = _join_or([by_key[key] for key in close])
        raise ExCalError(f"Category {text} does not exist. Did you mean {suggestions}?")
    raise ExCalError(f"Category {text} does not exist. Use 'categories' to list them")


def _join_or(names: list[str]) -> str:
    return " or ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


class CategoryManager:
    def __init__(self, config: Config):
        # The configured categories, then the built-in Piggy bank
        self.categories = [*config.categories, PIGGY_BANK]

    def print_categories(self):
        print("Categories:")
        for category in self.categories:
            print(f"- {category.name} ({category.budget_bracket})")

    def get_category(self, category_name: str) -> Optional[Category]:
        """Look up a saved category by its exact name."""
        for category in self.categories:
            if category.name == category_name:
                return category
        return None

    def match_category_name(self, text: str) -> str:
        """Return the category name meant by what the user typed."""
        return match_name(text, [category.name for category in self.categories])

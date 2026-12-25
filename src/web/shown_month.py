"""Which month is on the page and how its list is shown, kept through every change made there."""

from typing import Annotated, Any, Dict, List
from urllib.parse import urlencode

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from category import CONFIGURABLE_BRACKETS, Category
from errors import DatabaseError, ExCalError
from expense_tracker import SORT_KEYS, ExpenseTracker
from periods import month_key, parse_month_key


class ListOptions(BaseModel):
    """How the list is filtered and sorted, as given in an address."""

    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    categories: List[str] = Field(default=[], alias="category")
    sort: str = ""
    reverse: bool = False


class ShownMonth(ListOptions):
    """The month too, for the addresses that changes are sent to."""

    month: Annotated[str, AfterValidator(lambda month: month_key(parse_month_key(month)))]

    @property
    def query(self) -> str:
        """Add this to the address of a change, which reads it back with Query()."""
        options = {"month": self.month, "category": self.categories}
        if self.sort:
            options["sort"] = self.sort
        if self.reverse:
            options["reverse"] = "true"
        return urlencode(options, doseq=True)


def names_by_bracket(categories: List[Category]) -> Dict[str, List[str]]:
    """The categories that an expense can be given, grouped for a form."""
    return {
        bracket: [category.name for category in categories if category.budget_bracket == bracket]
        for bracket in CONFIGURABLE_BRACKETS
    }


def month_context(
    tracker: ExpenseTracker, month: str | None, options: ListOptions
) -> Dict[str, Any]:
    """What month_expenses.html shows. No month means the current one."""
    view = tracker.view_month(month, options.categories, options.sort or None, options.reverse)
    shown = ShownMonth(
        month=view.month,
        categories=view.chosen_categories,
        sort=options.sort,
        reverse=options.reverse,
    )
    return {
        "view": view,
        "shown": shown,
        "sort_choices": list(SORT_KEYS),
        "categories": names_by_bracket(tracker.category_manager.categories),
    }


def changed_month_context(tracker: ExpenseTracker, shown: ShownMonth) -> Dict[str, Any]:
    """The same for the reply to a change, which replaces the list on the page."""
    try:
        context = month_context(tracker, shown.month, shown)
    except DatabaseError:
        raise
    except ExCalError:
        # The filter can stop working, such as when the only expense in a category that has
        # left the config is deleted. The change was saved, so don't show that as an error
        context = month_context(tracker, shown.month, ListOptions())
    return context | {"replaces_list": True}

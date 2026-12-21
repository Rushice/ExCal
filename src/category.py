from dataclasses import dataclass
from enum import StrEnum


class BudgetBracket(StrEnum):
    NEEDS = "needs"
    WANTS = "wants"
    SAVINGS = "savings"
    PIGGY_BANK = "piggy bank"  # Built in, with no goal and no configured categories


# The brackets config.toml can list categories under
CONFIGURABLE_BRACKETS = (BudgetBracket.NEEDS, BudgetBracket.WANTS, BudgetBracket.SAVINGS)


@dataclass
class Category:
    name: str
    budget_bracket: BudgetBracket

    def __str__(self) -> str:
        return f"{self.name} ({self.budget_bracket})"

    def has_name(self, name: str) -> bool:
        """Whether the name is this category's, ignoring case as category matching does."""
        return name.casefold() == self.name.casefold()


# The built-in category that deposits are added in
PIGGY_BANK = Category("Piggy bank", BudgetBracket.PIGGY_BANK)

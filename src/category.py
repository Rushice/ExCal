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


# The built-in category that deposits are added in
PIGGY_BANK_CATEGORY = "Piggy bank"
PIGGY_BANK = Category(PIGGY_BANK_CATEGORY, BudgetBracket.PIGGY_BANK)

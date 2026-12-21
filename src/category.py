from dataclasses import dataclass
from enum import StrEnum


class BudgetBracket(StrEnum):
    NEEDS = "needs"
    WANTS = "wants"
    SAVINGS = "savings"


# The brackets config.toml can list categories under
CONFIGURABLE_BRACKETS = (BudgetBracket.NEEDS, BudgetBracket.WANTS, BudgetBracket.SAVINGS)


@dataclass
class Category:
    name: str
    budget_bracket: BudgetBracket

    def __str__(self) -> str:
        return f"{self.name} ({self.budget_bracket})"


from dataclasses import dataclass
from enum import StrEnum

class BudgetBracket(StrEnum):
    NEEDS = "needs"
    WANTS = "wants"
    SAVINGS = "savings"

@dataclass
class Category:
    name: str
    budget_bracket: BudgetBracket
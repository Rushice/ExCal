from __future__ import annotations
from dataclasses import dataclass, asdict
import json
from typing import Optional


def check_number(name: str, value: object) -> None:
    """Raise TypeError if a saved value is not a number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number, not {value!r}")


@dataclass
class Expense:
    amount: float
    category: str
    description: str
    date: str

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, data: dict) -> Expense:
        """Build an expense from saved data, raising TypeError if it is malformed."""
        expense = cls(**data)
        check_number("amount", expense.amount)
        for name in ("category", "description", "date"):
            value = getattr(expense, name)
            if not isinstance(value, str):
                raise TypeError(f"{name} must be text, not {value!r}")
        return expense

    def print_expense_line(self, index: int):
        print(f"{index:<5} {self.date:<12} {self.category:<20} ${self.amount:<10,.2f} {self.description}")
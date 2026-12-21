from __future__ import annotations

from dataclasses import asdict, dataclass

from category import PIGGY_BANK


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
    # Paid from the piggy bank rather than the month's budget. Older files leave it out.
    from_piggy_bank: bool = False

    @property
    def is_deposit(self) -> bool:
        """Whether this puts money into the piggy bank. Hand-edited files may differ in case."""
        return PIGGY_BANK.has_name(self.category)

    @property
    def is_budgeted(self) -> bool:
        """Whether this counts against the month's budget: deposits and purchases don't."""
        return not self.is_deposit and not self.from_piggy_bank

    def to_dict(self) -> dict:
        data = asdict(self)
        if not self.from_piggy_bank:
            # Keep ordinary expenses saved as they were before piggy bank purchases
            del data["from_piggy_bank"]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Expense:
        """Build an expense from saved data, raising TypeError if it is malformed."""
        expense = cls(**data)
        check_number("amount", expense.amount)
        for name in ("category", "description", "date"):
            value = getattr(expense, name)
            if not isinstance(value, str):
                raise TypeError(f"{name} must be text, not {value!r}")
        if not isinstance(expense.from_piggy_bank, bool):
            raise TypeError(f"from_piggy_bank must be true or false, not {expense.from_piggy_bank!r}")
        return expense

    def print_expense_line(self, index: int) -> None:
        marker = " (paid from piggy bank)" if self.from_piggy_bank else ""
        print(f"{index:<5} {self.date:<12} {self.category:<20} ${self.amount:<10,.2f} {self.description}{marker}")

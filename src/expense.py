from dataclasses import dataclass


@dataclass
class Expense:
    amount: float
    category: str
    description: str
    date: str
    # Paid from the piggy bank rather than the month's budget
    from_piggy_bank: bool = False

    @property
    def is_budgeted(self) -> bool:
        """Whether this counts against the month's budget: piggy bank purchases don't."""
        return not self.from_piggy_bank

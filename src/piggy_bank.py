from pathlib import Path
from typing import Optional

from amount import format_money, validate_amount
from config import Config
from errors import ExCalError
from expense import Expense, check_number
from results import AmountChange
from storage import corrupt_file_error, read_json, write_json


class PiggyBank:
    """
    The piggy bank's balance, stored on its own rather than worked out from the entries.

    It isn't tied to any month, and money set aside before using ExCal has no entries
    to add up. The balance is read when first needed, so a corrupt file only stops the
    commands that use it.
    """

    def __init__(self, config: Config):
        self.path = Path(config.data_folder) / "piggybank.json"
        self._balance: Optional[float] = None

    @property
    def balance(self) -> float:
        if self._balance is None:
            self._balance = self._load()
        return self._balance

    def _load(self) -> float:
        if not self.path.exists():
            return 0
        data = read_json(self.path)
        try:
            balance = data["balance"]
            check_number("balance", balance)
        except (KeyError, TypeError) as e:
            raise corrupt_file_error(self.path, e) from e
        return balance

    def _save(self, balance: float) -> None:
        """Save the balance, keeping the current one if saving fails."""
        balance = round(balance, 2)
        write_json(self.path, {"balance": balance})
        self._balance = balance

    def adjust(self, amount: float) -> None:
        """Add the amount to the balance, or take it away if it is negative. It may go below 0."""
        self._save(self.balance + amount)

    def record(self, expense: Expense) -> None:
        """Apply a newly added expense: a purchase takes its amount from the balance."""
        if expense.from_piggy_bank:
            self.adjust(-expense.amount)

    def unrecord(self, expense: Expense) -> None:
        """Undo a deleted expense: a purchase puts its amount back."""
        if expense.from_piggy_bank:
            self.adjust(expense.amount)

    def check_purchase(self, expense: Expense) -> None:
        """Refuse a purchase that is more than the piggy bank holds."""
        if expense.amount > self.balance:
            raise ExCalError(
                f"Can't pay {format_money(expense.amount)} from the piggy bank: "
                f"there is only {format_money(self.balance)} in the piggy bank"
            )

    # ── commands ──────────────────────────────────────────────────────────────

    def set_balance(self, amount: float) -> AmountChange:
        amount = validate_amount(amount, allow_zero=True)
        old_balance = self.balance
        self._save(amount)
        return AmountChange(old_balance, amount)

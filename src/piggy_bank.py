from amount import format_money, validate_amount
from errors import ExCalError
from expense import Expense
from results import AmountChange
from store import Store


class PiggyBank:
    """
    The piggy bank's balance, stored on its own rather than worked out from the entries.

    It isn't tied to any month, and money set aside before using ExCal has no entries
    to add up.
    """

    def __init__(self, store: Store):
        self.store = store

    @property
    def balance(self) -> float:
        return self.store.get_balance()

    # These are part of a larger change, so call them in its transaction

    def adjust(self, amount: float) -> None:
        """Add the amount to the balance, or take it away if it is negative. It may go below 0."""
        self.store.set_balance(self.balance + amount)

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
        balance = self.balance
        if expense.amount > balance:
            raise ExCalError(
                f"Can't pay {format_money(expense.amount)} from the piggy bank: "
                f"there is only {format_money(balance)} in the piggy bank"
            )

    def change_purchase(self, old: Expense, new: Expense) -> None:
        """
        Apply an edited expense: a purchase moves the balance by the change in its amount.

        An increase that is more than the piggy bank holds is refused.
        """
        increase = round(new.amount - old.amount, 2)
        if not old.from_piggy_bank or not increase:
            return
        balance = self.balance
        if increase > 0 and increase > balance:
            raise ExCalError(
                f"Can't pay {format_money(increase)} more from the piggy bank: "
                f"there is only {format_money(balance)} in the piggy bank"
            )
        self.adjust(-increase)

    # ── commands ──────────────────────────────────────────────────────────────

    def set_balance(self, amount: float) -> AmountChange:
        amount = validate_amount(amount, allow_zero=True)
        with self.store.write_transaction():
            old_balance = self.balance
            self.store.set_balance(amount)
        return AmountChange(old_balance, amount)

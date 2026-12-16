from calendar import monthrange
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import List

from amount import validate_amount
from category_manager import CategoryManager
from config import Config
from datetime_parser import parse_datetime
from errors import ExCalError
from expense import Expense
from reports import format_money
from storage import corrupt_file_error, read_json, write_json


class SubscriptionsManager:
    def __init__(self, config: Config, category_manager: CategoryManager):
        self.category_manager = category_manager
        self.path = Path(config.data_folder) / "subscriptions.json"
        self.subscriptions = self._load()

    def _load(self) -> List[Expense]:
        if not self.path.exists():
            return []
        data = read_json(self.path)
        try:
            return [Expense.from_dict(sub) for sub in data]
        except TypeError as e:
            raise corrupt_file_error(self.path, e) from e

    def _save(self, subscriptions: List[Expense]) -> None:
        """Save the given subscriptions, keeping the current ones if saving fails."""
        write_json(self.path, [sub.to_dict() for sub in subscriptions])
        self.subscriptions = subscriptions

    def get_subscriptions_for_month(self, year: int, month: int) -> List[Expense]:
        """
        Return the charges for subscriptions that started in or before the month.

        Each charge is a new Expense dated on the subscription's billing day, or
        on the last day of the month if the month is too short.
        """
        charges = []
        for i, sub in enumerate(self.subscriptions):
            try:
                start = datetime.strptime(sub.date, "%Y-%m-%d")
            except (TypeError, ValueError) as e:
                raise ExCalError(
                    f"Subscription {i} ({sub.description}) has an invalid start date "
                    f"'{sub.date}'. Set one with 'subscriptions update'."
                ) from e

            if (start.year, start.month) <= (year, month):
                day = min(start.day, monthrange(year, month)[1])
                charges.append(replace(sub, date=f"{year:04d}-{month:02d}-{day:02d}"))
        return charges

    def add_subscription(self, amount: float, category: str, description: str, date: str) -> None:
        subscription = self._build(amount, category, description, date)
        self._save([*self.subscriptions, subscription])
        print(f"✓ Added subscription {self._describe(subscription)}")

    def list_subscriptions(self) -> None:
        if not self.subscriptions:
            print("No subscriptions yet.")
            return
        print("Subscriptions:")
        for i, subscription in enumerate(self.subscriptions):
            subscription.print_expense_line(i)

    def update_subscription(
        self, index: int, amount: float, category: str, description: str, date: str
    ) -> None:
        self._check_index(index)
        subscription = self._build(amount, category, description, date)
        subscriptions = self.subscriptions.copy()
        subscriptions[index] = subscription
        self._save(subscriptions)
        print(f"✓ Updated subscription {self._describe(subscription)}")

    def delete_subscription(self, index: int) -> None:
        self._check_index(index)
        subscriptions = self.subscriptions.copy()
        subscription = subscriptions.pop(index)
        self._save(subscriptions)
        print(f"✓ Deleted subscription {self._describe(subscription)}")

    @staticmethod
    def _describe(subscription: Expense) -> str:
        return (
            f"{subscription.description}: {format_money(subscription.amount)} "
            f"in {subscription.category}, starting {subscription.date}"
        )

    def _build(self, amount: float, category: str, description: str, date: str) -> Expense:
        """Check what the user typed and build a subscription, dated on its start date."""
        return Expense(
            amount=validate_amount(amount),
            category=self.category_manager.match_category_name(category),
            description=description,
            date=parse_datetime(date).strftime("%Y-%m-%d"),
        )

    def _check_index(self, index: int) -> None:
        if not 0 <= index < len(self.subscriptions):
            raise ExCalError(f"Subscription with index {index} does not exist.")

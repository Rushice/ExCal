from calendar import monthrange
from dataclasses import replace
from datetime import datetime
from typing import List, Optional

from amount import validate_amount
from category_manager import CategoryManager
from datetime_parser import parse_datetime
from errors import NotFoundError
from expense import Expense
from store import Store


class SubscriptionsManager:
    def __init__(self, store: Store, category_manager: CategoryManager):
        self.store = store
        self.category_manager = category_manager

    @property
    def subscriptions(self) -> List[Expense]:
        return self.store.get_subscriptions()

    def get_subscriptions_for_month(self, year: int, month: int) -> List[Expense]:
        """
        Return the charges for subscriptions that started in or before the month.

        Each charge is a new Expense dated on the subscription's billing day, or
        on the last day of the month if the month is too short.
        """
        charges = []
        for sub in self.subscriptions:
            start = datetime.strptime(sub.date, "%Y-%m-%d")
            if (start.year, start.month) <= (year, month):
                day = min(start.day, monthrange(year, month)[1])
                date = f"{year:04d}-{month:02d}-{day:02d}"
                charges.append(replace(sub, id=None, date=date))
        return charges

    def add_subscription(
        self,
        amount: float,
        category: str,
        description: str,
        date: str,
        form_token: Optional[str] = None,
    ) -> Expense:
        subscription = self._build(amount, category, description, date)
        with self.store.write_transaction(form_token):
            self.store.add_subscription(subscription)
        return subscription

    def update_subscription(
        self, subscription_id: int, amount: float, category: str, description: str, date: str
    ) -> Expense:
        with self.store.write_transaction():
            self._find(subscription_id)
            subscription = self._build(amount, category, description, date)
            self.store.update_subscription(subscription_id, subscription)
        return subscription

    def delete_subscription(self, subscription_id: int) -> Expense:
        with self.store.write_transaction():
            subscription = self._find(subscription_id)
            self.store.delete_subscription(subscription_id)
        return subscription

    def _build(self, amount: float, category: str, description: str, date: str) -> Expense:
        """Check what the user typed and build a subscription, dated on its start date."""
        return Expense(
            amount=validate_amount(amount),
            category=self.category_manager.match_category_name(category),
            description=description,
            date=parse_datetime(date).strftime("%Y-%m-%d"),
        )

    def _find(self, subscription_id: int) -> Expense:
        subscription = self.store.find_subscription(subscription_id)
        if subscription is None:
            raise NotFoundError(f"Subscription with ID {subscription_id} does not exist.")
        return subscription

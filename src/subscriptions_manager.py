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
from storage import corrupt_file_error, read_json, write_json


class SubscriptionsManager:
    def __init__(self, config: Config, categoryManager: CategoryManager):
        self.data_folder = Path(config.data_folder)
        self.categoryManager = categoryManager
        # Subscriptions map is a Dict mapping the Subscription to the list of subscriptions
        self.subscriptions_list: List[Expense] = []
        self.get_subscriptions()  # Load subscriptions on initialization

    def save_subscriptions(self, subscriptions: List[Expense]):
        """Save the given subscriptions, keeping the current ones if saving fails."""
        write_json(
            self.data_folder / "subscriptions.json",
            [sub.to_dict() for sub in subscriptions],
        )
        self.subscriptions_list = subscriptions

    def load_subscriptions(self):
        subscriptions_path = self.data_folder / "subscriptions.json"
        if not subscriptions_path.exists():
            print(f"No subscriptions file found at {subscriptions_path}. Starting with an empty list.")
            self.subscriptions_list = []
            return
        subscriptions_data = read_json(subscriptions_path)
        try:
            self.subscriptions_list = [Expense.from_dict(sub) for sub in subscriptions_data]
        except TypeError as e:
            raise corrupt_file_error(subscriptions_path, e) from e

    def get_subscriptions(self) -> List[Expense]:
        if not self.subscriptions_list:
            self.load_subscriptions()
        return self.subscriptions_list

    def get_subscriptions_for_month(self, year: int, month: int) -> List[Expense]:
        """
        Return the charges for subscriptions that started in or before the month.

        Each charge is a new Expense dated on the subscription's billing day, or
        on the last day of the month if the month is too short.
        """
        charges = []
        for i, sub in enumerate(self.get_subscriptions()):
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

    @staticmethod
    def _parse_start_date(date: str) -> str:
        try:
            return parse_datetime(date).strftime("%Y-%m-%d")
        except ValueError as e:
            raise ExCalError(str(e)) from e

    def add_subscription(self, amount: float, category: str, description: str, date: str):
        amount = validate_amount(amount)
        categoryObj = self.categoryManager.get_category(category)
        if categoryObj is None:
            raise ExCalError(f"Category '{category}' is not defined in the configuration.")
        
        subscription = Expense(
            amount=amount,
            category=categoryObj.name,
            description=description,
            date=self._parse_start_date(date)
        )
        self.save_subscriptions([*self.subscriptions_list, subscription])
        print(f"Added subscription: {subscription}")

    def list_subscriptions(self):
        print("Subscriptions:")
        for i, subscription in enumerate(self.subscriptions_list):
            subscription.print_expense_line(i)

    def update_subscription(self, index: int, amount: float, category: str, description: str, date: str):
        if index < 0 or index >= len(self.subscriptions_list):
            raise ExCalError(f"Subscription with index {index} does not exist.")

        amount = validate_amount(amount)
        categoryObj = self.categoryManager.get_category(category)
        if categoryObj is None:
            raise ExCalError(f"Category '{category}' is not defined in the configuration.")

        subscription = Expense(
            amount=amount,
            category=categoryObj.name,
            description=description,
            date=self._parse_start_date(date)
        )
        subscriptions = self.subscriptions_list.copy()
        subscriptions[index] = subscription
        self.save_subscriptions(subscriptions)
        print(f"Updated subscription: {subscription}")

    def delete_subscription(self, index: int):
        if index < 0 or index >= len(self.subscriptions_list):
            raise ExCalError(f"Subscription with index {index} does not exist.")
        subscriptions = self.subscriptions_list.copy()
        subscription = subscriptions.pop(index)
        self.save_subscriptions(subscriptions)
        print(f"Deleted subscription: {subscription}")

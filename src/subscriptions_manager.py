
import json
import os
from pathlib import Path
from typing import List

from category_manager import CategoryManager
from config import Config
from expense import Expense


class SubscriptionsManager:
    def __init__(self, config: Config, categoryManager: CategoryManager):
        self.data_folder = Path(config.data_folder)
        self.categoryManager = categoryManager
        # Subscriptions map is a Dict mapping the Subscription to the list of subscriptions
        self.subscriptions_list: List[Expense] = []
        self.get_subscriptions()  # Load subscriptions on initialization

    def save_subscriptions(self):
        subscriptions_path = self.data_folder / "subscriptions.json"
        os.makedirs(self.data_folder, exist_ok=True)
        with open(subscriptions_path, "w") as f:
            json.dump([sub.to_dict() for sub in self.subscriptions_list], f, indent=4)

    def load_subscriptions(self):
        subscriptions_path = self.data_folder / "subscriptions.json"
        if not subscriptions_path.exists():
            print(f"No subscriptions file found at {subscriptions_path}. Starting with an empty list.")
            self.subscriptions_list = []
            return
        try:
            with open(subscriptions_path, "r") as f:
                subscriptions_data = json.load(f)
                self.subscriptions_list = [Expense.from_dict(sub) for sub in subscriptions_data]
        except json.JSONDecodeError:
            print(f"Error decoding JSON from {subscriptions_path}. Starting with an empty list.")
            self.subscriptions_list = []

    def get_subscriptions(self) -> List[Expense]:
        if not self.subscriptions_list:
            self.load_subscriptions()
        return self.subscriptions_list

    def add_subscription(self, amount: float, category: str, description: str):
        categoryObj = self.categoryManager.get_category(category)
        if categoryObj is None:
            raise ValueError(f"Category '{category}' is not defined in the configuration.")
        
        subscription = Expense(
            amount=amount,
            category=categoryObj.name,
            description=description,
            date="-"  # Subscriptions do not have a specific date
        )
        self.subscriptions_list.append(subscription)
        self.save_subscriptions()
        print(f"Added subscription: {subscription}")

    def list_subscriptions(self):
        print("Subscriptions:")
        for i, subscription in enumerate(self.subscriptions_list):
            subscription.print_expense_line(i)

    def update_subscription(self, index: int, amount: float, category: str, description: str):
        subscription = self.get_subscriptions()[index]
        if index < 0 or index >= len(self.subscriptions_list):
            raise ValueError(f"Subscription with index {index} does not exist.")
        
        categoryObj = self.categoryManager.get_category(category)
        if categoryObj is None:
            raise ValueError(f"Category '{category}' is not defined in the configuration.")

        subscription.amount = amount
        subscription.category = categoryObj.name
        subscription.description = description
        subscription.date = "-"  # Subscriptions do not have a specific date
        self.save_subscriptions()
        print(f"Updated subscription: {subscription}")

    def delete_subscription(self, index: int):
        if index < 0 or index >= len(self.subscriptions_list):
            raise ValueError(f"Subscription with index {index} does not exist.")
        subscription = self.subscriptions_list.pop(index)
        self.save_subscriptions()
        print(f"Deleted subscription: {subscription}")

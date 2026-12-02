
import json
import os
from pathlib import Path
from typing import List

from config import Config
from expense import Expense


class SubscriptionsTracker:
    def __init__(self, config: Config):
        self.data_folder = Path(config.data_folder)
        self.categories = config.categories
        # Subscriptions map is a Dict mapping the Subscription to the list of subscriptions
        self.subscriptions_list: List[Expense] = []

    def save_subscriptions(self):
        """Save the subscriptions to a JSON file."""
        subscriptions_path = self.data_folder / "subscriptions.json"
        os.makedirs(self.data_folder, exist_ok=True)
        with open(subscriptions_path, "w") as f:
            json.dump([sub.to_dict() for sub in self.subscriptions_list], f, indent=4)

    def load_subscriptions(self):
        """Load the subscriptions from a JSON file."""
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

    def get_categories(self) -> List[str]:
        """Return the list of categories."""
        return [category.name for category in self.categories]

    def print_categories(self):
        """Print the list of categories."""
        print("Available Categories:")
        for category in self.categories:
            print(f"- {category.name} (Budget Bracket: {category.budget_bracket})")

    def get_subscriptions(self) -> List[Expense]:
        """Return the list of subscriptions."""
        if not self.subscriptions_list:
            self.load_subscriptions()
        return self.subscriptions_list

    def add_subscription(self, amount: float, category: str, description: str):
        # Validate category exists
        categoryObj = None
        for c in self.categories:
            if c.name == category:
                categoryObj = c
                break

        if categoryObj is None:
            raise ValueError(f"Category '{category}' is not defined in the configuration.")
        
        subscription = Expense(
            amount=amount,
            category=categoryObj.name,
            description=description,
            date=None  # Subscriptions do not have a specific date
        )
        self.subscriptions_list.append(subscription)
        self.save_subscriptions()
        print(f"Added subscription: {subscription}")

    def list_subscriptions(self):
        if not self.get_subscriptions():
            print("No subscriptions found.")
            return
        
        print("Subscriptions:")
        for subscription in self.subscriptions_list:
            print(subscription)

    def update_subscription(self, index: int, amount: float, category: str, description: str):
        if index < 1 or index > len(self.subscriptions_list):
            raise ValueError(f"Subscription with index {index} does not exist.")
        if category not in self.categories:
            raise ValueError(f"Category '{category}' is not defined in the configuration.")
        subscription = self.subscriptions_list[index - 1]
        subscription.amount = amount
        subscription.category = category
        subscription.description = description
        print(f"Updated subscription: {subscription}")

    def delete_subscription(self, index: int):
        if index < 1 or index > len(self.subscriptions_list):
            raise ValueError(f"Subscription with index {index} does not exist.")
        subscription = self.subscriptions_list.pop(index - 1)
        print(f"Deleted subscription: {subscription}")

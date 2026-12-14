

from config import Config


class CategoryManager:
    def __init__(self, config: Config):
        self.categories = config.categories

    def print_categories(self):
        print("Categories:")
        for category in self.categories:
            print(f"- {category.name} ({category.budget_bracket})")

    def get_category(self, category_name: str):
        for category in self.categories:
            if category.name == category_name:
                return category
        return None
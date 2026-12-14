from __future__ import annotations
from dataclasses import dataclass, asdict
import json
from typing import Optional


@dataclass
class Expense:
    amount: float
    category: str
    description: str
    date: str

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, data: dict) -> Expense:
        return cls(**data)

    def print_expense_line(self, index: int):
        print(f"{index:<5} {self.date:<12} {self.category:<20} ${self.amount:<10,.2f} {self.description}")
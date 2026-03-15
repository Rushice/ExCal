from __future__ import annotations
from dataclasses import dataclass, asdict
import json


@dataclass
class Expense:
    index: int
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

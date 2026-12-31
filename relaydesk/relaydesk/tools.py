"""Read-only tools owned by the orchestrator, not by the language model."""
from __future__ import annotations

import json
from pathlib import Path
from .domain import Order, Policy

DATA_DIR = Path(__file__).resolve().parent / "data"


class ClientTools:
    def __init__(self, data_dir: Path = DATA_DIR):
        orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
        policies = json.loads((data_dir / "playbook.json").read_text(encoding="utf-8"))
        self.orders = {row["reference"]: Order.model_validate(row) for row in orders}
        self.policies = {row["id"]: Policy.model_validate(row) for row in policies}

    def lookup_order(self, reference: str) -> Order | None:
        return self.orders.get(reference)

    def retrieve_playbook(self, ids: list[str]) -> list[Policy]:
        return [self.policies[i] for i in dict.fromkeys(ids)]

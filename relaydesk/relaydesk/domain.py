from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FieldName = Literal["reference", "symptom", "site", "window", "intent", "context"]
Route = Literal["review", "clarify", "escalate"]


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: FieldName
    value: str = Field(min_length=1, max_length=120)
    quote: str = Field(min_length=1, max_length=240)


class Evidence(Candidate):
    start: int
    end: int
    origin: Literal["rules", "model"]


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidates: list[Candidate] = Field(max_length=25)


class Check(BaseModel):
    code: str
    level: Literal["pass", "warn", "fail"]
    message: str


class Order(BaseModel):
    reference: str
    customer: str
    site: str
    asset: str
    status: str
    coverage: str


class Policy(BaseModel):
    id: str
    title: str
    route: str
    rule: str


class Handoff(BaseModel):
    fields: dict[str, str]
    evidence: list[Evidence]
    checks: list[Check]
    route: Route
    order: Order | None
    policies: list[Policy]
    draft: str
    trace: list[str]
    extractor: str
    rejected_candidates: int = 0

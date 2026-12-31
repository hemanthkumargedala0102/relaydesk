from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .agent import Agent
from .store import Store, MissingCase, Conflict
from .tools import DATA_DIR

STATIC = Path(__file__).resolve().parent / "static"


class CreateCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    channel: Literal["Chat", "Email", "Voice transcript"] = "Chat"
    message: str = Field(min_length=3, max_length=6000)

    @field_validator("message")
    @classmethod
    def nonblank(cls, value):
        if len(value.strip()) < 3:
            raise ValueError("Message must contain at least 3 non-whitespace characters")
        return value


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    action: Literal["save", "approve", "reject"]
    draft: str = Field(min_length=1, max_length=5000)
    note: str = Field(default="", max_length=1000)
    acknowledged: bool = False


def create_app(db_path=None, agent=None, seed=True):
    store = Store(db_path or os.getenv("RELAYDESK_DB", ".local/relaydesk.sqlite3"))
    agent = agent or Agent()
    if seed and not store.list():
        # Seeds are strictly offline so starting the local app makes no external calls.
        offline = Agent()
        offline.model.enabled = False
        for item in reversed(json.loads((DATA_DIR / "demo_messages.json").read_text())):
            store.create(item["channel"], item["message"], offline.run(item["message"]))

    app = FastAPI(title="RelayDesk API", version="0.1.0",
                  description="Local demonstration. No outbound send endpoint.")
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "model_enabled": agent.model.enabled, "outbound_enabled": False}

    @app.get("/api/cases")
    def list_cases():
        return store.list()

    @app.post("/api/cases", status_code=201)
    def create_case(body: CreateCase):
        return store.create(body.channel, body.message, agent.run(body.message))

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: str):
        try:
            return store.get(case_id)
        except MissingCase:
            raise HTTPException(404, "Case not found")

    @app.post("/api/cases/{case_id}/decision")
    def decide(case_id: str, body: Decision):
        if not body.draft.strip():
            raise HTTPException(422, "Draft cannot be blank")
        if body.action == "approve" and not body.acknowledged:
            raise HTTPException(422, "Review acknowledgement required")
        if body.action == "reject" and not body.note.strip():
            raise HTTPException(422, "Rejection reason required")
        try:
            return store.decide(case_id, body.version, body.action, body.draft.strip(), body.note.strip())
        except MissingCase:
            raise HTTPException(404, "Case not found")
        except Conflict:
            raise HTTPException(409, "Case changed or is already closed. Refresh before continuing.")

    @app.get("/api/evaluation")
    def evaluation():
        from .evaluation import evaluate
        return evaluate()

    return app


app = create_app()

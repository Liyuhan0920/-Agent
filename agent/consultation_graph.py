"""Offline synthetic-only LangGraph experiment, not a medical service.

This module has no HTTP endpoint, database access, real provider or tools.
The existing Next.js authorization and safety gates remain authoritative.
"""
from __future__ import annotations

import os
import re
from collections.abc import Callable
from datetime import date
from typing import Literal, TypedDict


def _tracing_disabled() -> bool:
    return all(os.environ.get(key, "").strip().lower() in {"", "false", "0", "no"} for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2"))


if not _tracing_disabled():
    raise RuntimeError("Synthetic graph refuses enabled tracing")

from langgraph.graph import END, START, StateGraph  # noqa: E402


class SyntheticRecord(TypedDict):
    item: str
    value: str
    observedOn: str | None


def valid_records(records: object, confirmed: object) -> bool:
    if not isinstance(records, list) or len(records)>3 or not isinstance(confirmed, bool) or (records and not confirmed):
        return False
    for record in records:
        if not isinstance(record, dict) or set(record)!={"item", "value", "observedOn"} or not isinstance(record["item"], str) or not record["item"].strip() or len(record["item"])>60 or not isinstance(record["value"], str) or not record["value"].strip() or len(record["value"])>500:
            return False
        observed=record["observedOn"]
        if observed is not None:
            try:
                if not isinstance(observed, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", observed):
                    return False
                date.fromisoformat(observed)
            except ValueError:
                return False
    return True


class State(TypedDict, total=False):
    text: str
    synthetic_confirmed: bool
    records: list[SyntheticRecord]
    records_confirmed: bool
    record_count: int
    status: str
    candidate: str


def create_synthetic_graph(provider: Callable[[str, list[SyntheticRecord]], str]):
    """Build an in-memory experiment; never release provider content here."""
    if not callable(provider):
        raise TypeError("A synthetic test provider is required")

    def admission(state: State) -> dict:
        text = state.get("text")
        records=state.get("records", [])
        if state.get("synthetic_confirmed") is not True or not isinstance(text, str) or not text.strip() or len(text) > 1000 or not valid_records(records,state.get("records_confirmed")):
            return {"status": "REJECTED"}
        return {"status": "ACCEPTED", "record_count": len(records)}

    def route(state: State) -> Literal["generate", "end"]:
        return "generate" if state.get("status") == "ACCEPTED" else "end"

    def generate(state: State) -> dict:
        try:
            candidate = provider(state["text"], state.get("records", []))
            if not isinstance(candidate, str) or not candidate.strip() or len(candidate) > 8000:
                return {"status": "PROVIDER_UNAVAILABLE", "candidate": ""}
            return {"status": "GENERATED", "candidate": candidate}
        except Exception:
            return {"status": "PROVIDER_UNAVAILABLE", "candidate": ""}

    def review(state: State) -> dict:
        return {"status": "REVIEW_REQUIRED" if state.get("status") == "GENERATED" else "PROVIDER_UNAVAILABLE", "candidate": ""}

    builder = StateGraph(State)
    builder.add_node("admission", admission)
    builder.add_node("generate", generate)
    builder.add_node("review", review)
    builder.add_edge(START, "admission")
    builder.add_conditional_edges("admission", route, {"generate": "generate", "end": END})
    builder.add_edge("generate", "review")
    builder.add_edge("review", END)
    return builder.compile()


def evaluate_synthetic(text: str, synthetic_confirmed: bool, provider: Callable[[str, list[SyntheticRecord]], str], records: list[SyntheticRecord] | None = None, records_confirmed: bool = False) -> dict:
    if not _tracing_disabled():
        raise RuntimeError("Synthetic graph refuses enabled tracing")
    result = create_synthetic_graph(provider).invoke({"text": text, "synthetic_confirmed": synthetic_confirmed, "records": records if records is not None else [], "records_confirmed": records_confirmed})
    # Neither input nor candidate is returned to the caller.
    return {"status": result["status"], "record_count": result.get("record_count", 0)}

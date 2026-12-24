"""Stateful invoice review. Extraction is injected so local/Gemini use the same graph."""
from typing import Awaitable, Callable, Literal, TypedDict

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph

from .review import review

Fields = dict[str, str | None]
Extractor = Callable[[str], Awaitable[Fields]]
MAX_ATTEMPTS = 2


class InvoiceState(TypedDict, total=False):
    text: str
    fields: Fields
    attempts: int
    error_status: int | None
    error_detail: str
    result: dict
    trace: list[str]
    manual: bool
    disposition: Literal["checks_passed", "manual_review_required"]


def build_graph(extractor: Extractor):
    async def extract(state: InvoiceState) -> dict:
        attempts = state.get("attempts", 0) + 1
        trace = [*state.get("trace", []), f"extract_attempt_{attempts}"]
        try:
            fields = await extractor(state["text"])
        except HTTPException as exc:
            # Retry only transient provider errors. Rate limits and client errors
            # are returned immediately; never substitute guessed invoice facts.
            if exc.status_code not in (502, 504) or attempts >= MAX_ATTEMPTS:
                raise
            return {"attempts": attempts, "error_status": exc.status_code,
                    "error_detail": str(exc.detail), "trace": trace}
        return {"fields": fields, "attempts": attempts, "error_status": None,
                "trace": trace}

    def after_extract(state: InvoiceState) -> Literal["extract", "validate"]:
        return "extract" if state.get("error_status") else "validate"

    def entry(state: InvoiceState) -> Literal["extract", "validate"]:
        return "validate" if state.get("manual") else "extract"

    def validate(state: InvoiceState) -> dict:
        return {"result": review(state["fields"]),
                "trace": [*state.get("trace", []), "validate"]}

    def route(state: InvoiceState) -> Literal["manual_review", "checks_passed"]:
        return "manual_review" if state["result"]["issues"] else "checks_passed"

    def manual_review(state: InvoiceState) -> dict:
        return {"disposition": "manual_review_required",
                "trace": [*state["trace"], "manual_review"]}

    def checks_passed(state: InvoiceState) -> dict:
        return {"disposition": "checks_passed",
                "trace": [*state["trace"], "checks_passed"]}

    workflow = StateGraph(InvoiceState)
    workflow.add_node("extract", extract)
    workflow.add_node("validate", validate)
    workflow.add_node("manual_review", manual_review)
    workflow.add_node("checks_passed", checks_passed)
    workflow.add_conditional_edges(START, entry)
    workflow.add_conditional_edges("extract", after_extract)
    workflow.add_conditional_edges("validate", route)
    workflow.add_edge("manual_review", END)
    workflow.add_edge("checks_passed", END)
    return workflow.compile()


def response_payload(state: InvoiceState, mode: str) -> dict:
    return {**state["result"], "mode": mode, "workflow": {
        "trace": state["trace"],
        "extraction_attempts": state.get("attempts", 0),
        "disposition": state["disposition"],
    }}

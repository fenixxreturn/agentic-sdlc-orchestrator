"""Graph nodes: plan -> patch -> review, each a thin wrapper around one LLM call."""

from __future__ import annotations

from typing import TypedDict

from .llm import LLMClient

MAX_ITERS = 3

PLAN_SYSTEM = (
    "You are a senior engineer planning a code change. Given a task and the "
    "current file content, emit a short ordered list of concrete edit steps. "
    "Steps only, no code."
)

PATCH_SYSTEM = (
    "You are a senior engineer implementing a planned code change. Given the "
    "plan and the current file content, output the FULL edited file content "
    "and nothing else (no fences, no commentary). If reviewer notes are "
    "present, they describe what your previous attempt got wrong — fix that."
)

REVIEW_SYSTEM = (
    "You are a strict code reviewer. Compare the patched file against the plan "
    "and task. Reply with a first line of exactly PASS or FAIL, then notes "
    "explaining any failures."
)


class SDLCState(TypedDict, total=False):
    task: str
    target_path: str
    file_content: str
    plan: str
    patch: str
    review_verdict: str  # "PASS" | "FAIL"
    review_notes: str
    iterations: int
    transcript: list[dict]


def _record(state: SDLCState, stage: str, output: str) -> list[dict]:
    return state.get("transcript", []) + [{"stage": stage, "output": output}]


def make_nodes(client: LLMClient):
    """Build the three node functions closed over an injected LLM client."""

    def plan(state: SDLCState) -> dict:
        out = client.complete(
            PLAN_SYSTEM,
            f"Task: {state['task']}\n\nFile ({state['target_path']}):\n{state['file_content']}",
        )
        return {"plan": out, "transcript": _record(state, "plan", out)}

    def patch(state: SDLCState) -> dict:
        notes = state.get("review_notes", "")
        user = (
            f"Task: {state['task']}\n\nPlan:\n{state['plan']}\n\n"
            f"Current file ({state['target_path']}):\n{state['file_content']}"
        )
        if notes:
            user += f"\n\nReviewer notes on your previous attempt:\n{notes}"
        out = client.complete(PATCH_SYSTEM, user)
        return {
            "patch": out,
            "iterations": state.get("iterations", 0) + 1,
            "transcript": _record(state, "patch", out),
        }

    def review(state: SDLCState) -> dict:
        out = client.complete(
            REVIEW_SYSTEM,
            f"Task: {state['task']}\n\nPlan:\n{state['plan']}\n\nPatched file:\n{state['patch']}",
        )
        first, _, rest = out.partition("\n")
        verdict = "PASS" if first.strip().upper().startswith("PASS") else "FAIL"
        return {
            "review_verdict": verdict,
            "review_notes": rest.strip(),
            "transcript": _record(state, "review", out),
        }

    return plan, patch, review


def after_review(state: SDLCState) -> str:
    """Conditional edge: FAIL loops back to patch until MAX_ITERS."""
    if state["review_verdict"] == "PASS" or state.get("iterations", 0) >= MAX_ITERS:
        return "end"
    return "patch"

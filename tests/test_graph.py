from agentic_sdlc.graph import build_graph
from agentic_sdlc.llm import ScriptedClient
from agentic_sdlc.nodes import MAX_ITERS

INITIAL = {
    "task": "Fix the bug in add()",
    "target_path": "add.py",
    "file_content": "def add(a, b):\n    return a - b\n",
}

PLAN = "1. Change a - b to a + b."
GOOD_PATCH = "def add(a, b):\n    return a + b\n"


def run(responses):
    client = ScriptedClient(responses)
    result = build_graph(client).invoke(INITIAL)
    return result, client


def test_happy_path():
    result, _ = run([PLAN, GOOD_PATCH, "PASS\nLooks correct."])
    assert result["review_verdict"] == "PASS"
    assert result["iterations"] == 1
    assert [r["stage"] for r in result["transcript"]] == ["plan", "patch", "review"]


def test_retry_path_carries_review_notes():
    result, client = run([
        PLAN,
        "def add(a, b):\n    return a - b\n",  # bad first patch
        "FAIL\nStill subtracts; use a + b.",
        GOOD_PATCH,
        "PASS\nFixed.",
    ])
    assert result["review_verdict"] == "PASS"
    assert result["iterations"] == 2
    assert [r["stage"] for r in result["transcript"]] == [
        "plan", "patch", "review", "patch", "review",
    ]
    # reviewer notes must reach the second patch call
    second_patch_user = client.calls[3][1]
    assert "Still subtracts; use a + b." in second_patch_user


def test_cap_path_no_infinite_loop():
    responses = [PLAN] + ["def add(a, b):\n    return a - b\n", "FAIL\nStill wrong."] * MAX_ITERS
    result, client = run(responses)
    assert result["review_verdict"] == "FAIL"
    assert result["iterations"] == MAX_ITERS
    assert len(client.calls) == 1 + 2 * MAX_ITERS  # plan + (patch+review) * MAX_ITERS

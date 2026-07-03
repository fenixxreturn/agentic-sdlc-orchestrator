"""CLI: real run (needs ANTHROPIC_API_KEY) or fully offline --demo."""

from __future__ import annotations

import argparse
import pathlib
import sys

from .graph import build_graph
from .llm import AnthropicClient, ScriptedClient

DEMO_FILE = '''def add(a, b):
    return a - b  # bug
'''

# Scripted scenario: plan -> patch (misses the docstring) -> review FAIL ->
# patch again (carrying reviewer notes) -> review PASS. Shows the loop.
DEMO_RESPONSES = [
    # plan
    "1. Fix the subtraction bug in add(): return a + b.\n"
    "2. Add a one-line docstring to add().",
    # patch attempt 1 (forgets the docstring)
    "def add(a, b):\n    return a + b\n",
    # review 1
    "FAIL\nStep 1 done (a + b), but step 2 not done: add() has no docstring.",
    # patch attempt 2
    'def add(a, b):\n    """Return the sum of a and b."""\n    return a + b\n',
    # review 2
    "PASS\nBoth plan steps implemented.",
]


def print_transcript(result: dict) -> None:
    for i, rec in enumerate(result["transcript"], 1):
        print(f"--- step {i}: {rec['stage'].upper()} ---")
        print(rec["output"])
    print("--- END ---")
    print(f"verdict={result['review_verdict']} iterations={result['iterations']}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agentic_sdlc")
    p.add_argument("command", nargs="?", default="run", choices=["run"])
    p.add_argument("--task", help="what to change")
    p.add_argument("--file", help="target file path")
    p.add_argument("--demo", action="store_true", help="offline scripted end-to-end run, no API key")
    args = p.parse_args(argv)

    if args.demo:
        client = ScriptedClient(DEMO_RESPONSES)
        task = "Fix the bug in add() and add a docstring"
        path, content = "demo/add.py", DEMO_FILE
    else:
        if not (args.task and args.file):
            p.error("--task and --file are required for a real run (or use --demo)")
        client = AnthropicClient()
        task = args.task
        path = args.file
        content = pathlib.Path(path).read_text()

    graph = build_graph(client)
    result = graph.invoke({"task": task, "target_path": path, "file_content": content})
    print_transcript(result)
    return 0 if result["review_verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

# agentic-sdlc-orchestrator

A **proof-of-concept** multi-agent SDLC automation tool built on **LangGraph**,
orchestrating Claude-based agents in a closed review→patch feedback loop.
It is a POC, not a product: one graph, three agents, a hard iteration cap, and
a test suite that runs fully offline. No claims beyond what the pasted output
below shows.

Author: Fenix Return — [github.com/Fexixreturn](https://github.com/Fexixreturn)

## Architecture

A LangGraph `StateGraph` with three Claude-backed nodes and one conditional edge:

```
            ┌────────┐      ┌─────────┐      ┌──────────┐
  task ───► │  plan  │ ───► │  patch  │ ───► │  review  │
            └────────┘      └─────────┘      └────┬─────┘
                                 ▲                │
                                 │  FAIL          │ PASS, or
                                 │  (notes carried│ MAX_ITERS (3)
                                 │   into retry)  │ reached
                                 └────────────────┤
                                                  ▼
                                                 END
```

- `plan` — reads the task + target file, emits an ordered step plan.
- `patch` — emits the edited file; on a retry it also receives the reviewer's
  notes from the failed attempt.
- `review` — verdict `PASS`/`FAIL` + notes. `FAIL` loops back to `patch`,
  capped at `MAX_ITERS = 3` so the graph always terminates.

State is a `TypedDict` (`task`, `file_content`, `plan`, `patch`,
`review_verdict`, `review_notes`, `iterations`, `transcript`).

## LLM abstraction

Nodes take an `LLMClient` by injection (`build_graph(client)`), with two
implementations in `src/agentic_sdlc/llm.py`:

- `AnthropicClient` — real, via the `anthropic` SDK. Model from
  `ANTHROPIC_MODEL` (default `claude-opus-4-8`), key from
  `ANTHROPIC_API_KEY`, optional `ANTHROPIC_BASE_URL` for
  OpenAI-compatible gateways.
- `ScriptedClient` — deterministic queue of canned responses, so the
  orchestration logic (looping, note-carrying, termination) is tested with
  zero network and zero tokens.

## Run the tests (offline, no key needed)

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m pytest -q
```

Actual output on this machine (Python 3.12.3):

```
...                                                                      [100%]
3 passed in 0.28s
```

The three tests: happy path (plan→patch→review PASS), retry path (one FAIL,
reviewer notes verified to reach the second patch call, `iterations == 2`),
and the cap path (perma-FAIL stops at `MAX_ITERS`, no infinite loop).

## Run the offline demo (no key needed)

```bash
.venv/bin/python -m agentic_sdlc run --demo
```

Runs the full graph against a scripted scenario — first patch misses a plan
step, review FAILs, second patch fixes it. Actual output:

```
--- step 1: PLAN ---
1. Fix the subtraction bug in add(): return a + b.
2. Add a one-line docstring to add().
--- step 2: PATCH ---
def add(a, b):
    return a + b

--- step 3: REVIEW ---
FAIL
Step 1 done (a + b), but step 2 not done: add() has no docstring.
--- step 4: PATCH ---
def add(a, b):
    """Return the sum of a and b."""
    return a + b

--- step 5: REVIEW ---
PASS
Both plan steps implemented.
--- END ---
verdict=PASS iterations=2
```

## Run for real (needs a key)

```bash
export ANTHROPIC_API_KEY=sk-ant-...
.venv/bin/python -m agentic_sdlc run --task "Add input validation to parse()" --file path/to/module.py
```

Exit code 0 on a PASS verdict, 1 otherwise — usable as a CI gate.

## Why this shape

This mirrors a production Claude-Code-based multi-agent setup I run daily:
multi-model routing (expensive model for judgment, cheap models for grunt
read/edit/review sub-agents), a review→patch loop with carried notes, and
reusable Skills for recurring actions. This repo is the same orchestration
pattern reduced to its testable core.

## Honest limitations (it's a POC)

- The patch node rewrites the whole file rather than emitting diffs.
- Review is a single LLM verdict — no sandboxed test execution of the patch.
- No persistence/checkpointing, no concurrency, single target file.
- Real-run quality depends entirely on the underlying model; only the
  orchestration logic is covered by tests.

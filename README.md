# LLM Evaluation Framework

Part 01/10 — Designing the Core Evaluation Engine

An offline-first Python evaluation harness with a provider protocol, validated JSON datasets, normalized exact-match scoring, per-attempt timings, structured reports and a CLI regression gate. The replay provider is a fixture, not an LLM.

![Architecture](assets/architecture.svg)

## Quick start
Requires Python 3.10+; no runtime dependencies. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m unittest discover -s tests -v
python -m llm_eval --dataset datasets/cases.json --responses datasets/replay.json --output reports/demo.json --min-accuracy 0.8
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` instead. Alternatively, without installing anything, use `PYTHONPATH=src` before commands on Linux/macOS, or `$env:PYTHONPATH = 'src'` on PowerShell.

Expected: `4/5 passed; 0 errors; accuracy=80.0%`. Exit codes: 0 meets threshold, 1 below threshold, 2 invalid CLI/input/output. The default threshold is zero; specify a meaningful gate for CI.

## Design
- `core.py`: case validation, SHA-256 dataset identity, provider protocol, scoring, evaluation and reporting.
- `__main__.py`: CLI and threshold handling.
- `datasets/`: five synthetic tasks and deterministic responses keyed by prompt.
- `tests/`: unit and CLI integration tests.
- `assets/`: article cover and architecture diagram.

Each dataset row has a unique nonempty `id`, `prompt` and `expected`. The replay file maps prompts to strings. Missing responses become errors, not incorrect answers. Accuracy = passes / all attempts; completed accuracy excludes provider errors (null when no completed attempts). Timings measure provider calls and output validation only, including failed attempts. Scoring ignores case and collapses whitespace; it is unsuitable for case-sensitive code or free-form semantic tasks. Scorer exceptions abort the run.

Reports include expected and actual text; use synthetic or approved data and do not publish confidential reports. Dataset hashes identify exact file bytes, not semantic equivalence. There are no live providers, retries, timeouts, concurrency, code execution or semantic judges yet. Do not treat replay latency as real LLM performance.

## Verification
Locally verified on Python 3.13.5 with 10 passing tests. CI configuration targets Python 3.10 and 3.13; hosted CI has not yet been run. See `verification/` for the actual local output. Part 02 will introduce real provider adapters.

## License
MIT (see LICENSE).

# LLM Evaluation Framework

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/badge/release-v0.2.0-blue)](#release-history)
[![Local tests](https://img.shields.io/badge/local%20tests-23%20passed-brightgreen)](#verification)
[![Runtime dependencies](https://img.shields.io/badge/runtime%20dependencies-0-brightgreen)](#installation)
[![CI](https://img.shields.io/badge/hosted%20CI-unverified-lightgrey)](.github/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Series](https://img.shields.io/badge/series-2%20of%2010-0891b2)](#series-roadmap)

**A modular, offline-first Python framework for measurable LLM evaluation, provider reliability, and reproducible regression testing.**

Applied AI Engineering Series · Current release: **Part 02 / 10 — v0.2.0**

![Applied AI Engineering Series — Part 02](assets/cover-part-02.png)

## Overview

Evaluating an LLM requires more than checking whether its final answer is correct. Provider failures, malformed responses, retries, and latency can all affect the reliability of an AI application. Treating every unsuccessful request as a model-quality failure obscures the underlying cause.

This project explores how to build an evaluation framework from first principles, with explicit provider contracts, reproducible datasets, interchangeable scoring, and structured operational telemetry. It separates answer correctness from execution reliability while retaining an end-to-end success metric.

The repository accompanies a ten-part technical article series. Each release builds on the previous implementation, with source code, tests, diagrams, and documented trade-offs. The current implementation is a foundation for further development, not a production-ready evaluation platform.

## Contents

- [LLM Evaluation Framework](#llm-evaluation-framework)
  - [Overview](#overview)
  - [Contents](#contents)
  - [Features](#features)
  - [Architecture](#architecture)
    - [Part 02 — Provider-agnostic architecture](#part-02--provider-agnostic-architecture)
    - [Part 01 — Core evaluation engine](#part-01--core-evaluation-engine)
  - [Installation](#installation)
    - [Linux / macOS](#linux--macos)
    - [Windows PowerShell](#windows-powershell)
    - [Run without installing (optional)](#run-without-installing-optional)
  - [Quick start](#quick-start)
    - [1. Run the deterministic evaluation](#1-run-the-deterministic-evaluation)
    - [2. Run the retry demonstration](#2-run-the-retry-demonstration)
    - [3. Run automated tests](#3-run-automated-tests)
    - [CLI reference](#cli-reference)
  - [Provider configuration](#provider-configuration)
  - [Dataset format and scoring](#dataset-format-and-scoring)
    - [Scoring strategy](#scoring-strategy)
  - [Retry policy](#retry-policy)
  - [Evaluation metrics](#evaluation-metrics)
  - [Offline evaluation results](#offline-evaluation-results)
  - [Project structure](#project-structure)
  - [Verification](#verification)
    - [Archived test logs](#archived-test-logs)
  - [Release history](#release-history)
  - [Series roadmap](#series-roadmap)
  - [Limitations](#limitations)
  - [Security and data handling](#security-and-data-handling)
  - [Contributing](#contributing)
  - [License](#license)

## Features

| Capability | Introduced |
| --- | --- |
| Validated JSON evaluation datasets and SHA-256 dataset identity | Part 01 |
| Provider protocol and deterministic replay adapter | Part 01 |
| Replaceable normalized exact-match scoring | Part 01 |
| Separate pass, fail, and execution-error outcomes | Part 01 |
| Structured JSON reports and CLI accuracy regression gate | Part 01 |
| Automated unit tests and CLI integration tests | Part 01 |
| OpenAI, Anthropic, and Gemini text-generation adapters | Part 02 |
| Standard-library HTTP/JSON transport with injectable test fixtures | Part 02 |
| Bounded retries with exponential backoff and full jitter | Part 02 |
| Transient and permanent error classification | Part 02 |
| Per-attempt latency, scheduled backoff, and retry telemetry | Part 02 |
| Case and attempt p50/p95 latency, completion and recovery metrics | Part 02 |
| Report schema v2 with original replay CLI compatibility | Part 02 |

## Architecture

The evaluation core depends on a small provider contract rather than vendor-specific HTTP interfaces. Scoring and reporting remain independent of provider selection.

### Part 02 — Provider-agnostic architecture

![Provider adapters, retry handling, scoring and telemetry](assets/architecture-part-02.png)

[View SVG diagram](assets/architecture-part-02.svg) · [Graphviz source](assets/architecture-part-02.dot)

The CLI loads a validated dataset, selects a provider, wraps it with a retry policy, and evaluates each case sequentially. Successful text responses are scored; terminal provider errors are recorded separately. Attempt records are aggregated into a structured report.

The original interface is retained:

```python
from typing import Protocol

class Provider(Protocol):
    name: str

    def generate(self, prompt: str) -> str: ...
```

A provider can be substituted without changing the evaluation loop. The retry wrapper itself implements the same interface and exposes attempt records for telemetry.

### Part 01 — Core evaluation engine

<details>
<summary>View the original architecture</summary>

![Original core evaluation engine](assets/architecture.svg)

The first release establishes dataset validation, a replay provider, scoring, case-level timing, and reporting. It remains available as a historical snapshot under the `part-01` tag, once that tag has been published.

</details>

## Installation

**Requirements:** Python 3.10 or later. No third-party runtime dependencies. Installing the package uses the setuptools build backend (setuptools 68 or newer); build tooling may need to be downloaded.

Open a terminal in the repository root.

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
```

### Run without installing (optional)

Set `PYTHONPATH` to `src` from the repository root before running the examples or tests:

```bash
# Linux / macOS
export PYTHONPATH=src
```

```powershell
# Windows PowerShell
$env:PYTHONPATH = 'src'
```

## Quick start

### 1. Run the deterministic evaluation

```bash
python -m llm_eval --dataset datasets/cases.json --responses datasets/replay.json --output reports/demo.json --min-accuracy 0.8
```

Expected output:

```text
4/5 passed; 0 errors; accuracy=80.0%
```

The report is written to `reports/demo.json`. The fixture intentionally contains one incorrect answer to demonstrate failure detection. No API credentials or network requests are required for replay evaluation.

### 2. Run the retry demonstration

```bash
python examples/retry_demo.py
```

This scripted experiment exercises a recoverable rate limit, a valid but incorrect answer, and a permanent authentication failure. It does not contact a live provider.

### 3. Run automated tests

```bash
python -m unittest discover -s tests -v
```

### CLI reference

| Option | Default | Description |
| --- | --- | --- |
| `--dataset` | Required | Path to the evaluation dataset JSON |
| `--output` | Required | Path for the JSON report |
| `--provider` | `replay` | `replay`, `openai`, `anthropic`, or `gemini` |
| `--responses` | None | Required for replay; JSON mapping prompts to responses |
| `--model` | None | Required for live providers |
| `--min-accuracy` | `0.0` | Minimum end-to-end success ratio, between 0 and 1 |
| `--max-attempts` | `3` | Maximum attempts per case, including the first; 1–10 |
| `--timeout` | `30` | Positive, finite socket timeout in seconds for live requests |
| `--max-tokens` | `256` | Positive provider-specific output token limit |

Run `python -m llm_eval --help` for the CLI's built-in help.

| Exit code | Meaning |
| --- | --- |
| `0` | End-to-end accuracy meets the requested threshold |
| `1` | Accuracy is below the requested threshold |
| `2` | CLI argument, input, configuration, or handled output error |

Unexpected programming errors, including scorer defects, can abort execution. The default threshold of zero does **not** reject runs containing provider errors; configure a meaningful threshold for CI.

## Provider configuration

Live provider execution is optional and may incur API charges. The adapters are implemented and covered by mocked tests; live API compatibility has not been verified in the supplied test logs.

| Provider | API interface | Environment variable |
| --- | --- | --- |
| Replay | Local deterministic responses | None |
| OpenAI | Chat Completions | `OPENAI_API_KEY` |
| Anthropic | Messages | `ANTHROPIC_API_KEY` |
| Google Gemini | GenerateContent | `GEMINI_API_KEY` |

Set the appropriate API key in your current shell. For example:

```bash
# Bash — input is hidden
read -rs OPENAI_API_KEY
export OPENAI_API_KEY
```

```powershell
# PowerShell 7.2+
$env:OPENAI_API_KEY = Read-Host 'API key' -MaskInput
```

For other providers, substitute the corresponding environment variable. `.env.example` documents the variables; the CLI does not load `.env` files automatically.

Replace `YOUR_MODEL_ID` with a model available to your API account that supports the relevant endpoint.

```bash
# OpenAI
python -m llm_eval --provider openai --model YOUR_MODEL_ID --dataset datasets/cases.json --output reports/openai.json --max-attempts 3 --timeout 30 --max-tokens 256

# Anthropic
python -m llm_eval --provider anthropic --model YOUR_MODEL_ID --dataset datasets/cases.json --output reports/anthropic.json

# Gemini
python -m llm_eval --provider gemini --model YOUR_MODEL_ID --dataset datasets/cases.json --output reports/gemini.json
```

Model-specific parameters, output limits, and endpoint availability can vary. The adapters support text responses only. Incomplete or unusable live responses are treated as execution errors, not automatically scored as incorrect answers.

## Dataset format and scoring

A dataset must be a nonempty JSON array. Every row must contain exactly three nonempty string fields: `id`, `prompt`, and `expected`. IDs must be unique.

```json
[
  {
    "id": "math-example",
    "prompt": "What is 2 + 2? Return only the number.",
    "expected": "4"
  }
]
```

A matching replay file is a JSON object mapping prompt strings to response strings:

```json
{
  "What is 2 + 2? Return only the number.": "4"
}
```

These are illustrative examples. The repository includes its own five-case dataset and replay fixture. Missing replay responses are execution errors. The SHA-256 fingerprint identifies the exact dataset file bytes, not semantic equivalence or the replay configuration.

### Scoring strategy

The default scorer uses Unicode case folding and whitespace normalization before performing exact equality. A response containing the expected text as a substring is not sufficient. A custom Boolean scoring function can be supplied to `evaluate()`.

```python
from pathlib import Path
from llm_eval.core import load_dataset, ReplayProvider, evaluate, report
import json

cases, digest = load_dataset(Path("datasets/cases.json"))
responses = json.loads(Path("datasets/replay.json").read_text(encoding="utf-8"))
provider = ReplayProvider(responses)
results = evaluate(cases, provider)
summary = report(results, provider.name, digest)
print(summary["accuracy"])
```

This direct replay example does not use a retry wrapper, so attempt telemetry is absent. The CLI wraps all providers automatically.

| Outcome | Meaning |
| --- | --- |
| `pass` | Provider returns a valid string and the scorer accepts it |
| `fail` | Provider returns a valid string but the scorer rejects it |
| `error` | Provider execution or output validation fails |

Scorer exceptions propagate instead of being silently reclassified as model failures. Normalized exact match is unsuitable for case-sensitive code, open-ended reasoning, or semantic equivalence judgments.

## Retry policy

Part 02 introduces `RetryingProvider`, a reusable wrapper with an injectable clock, sleep function, and jitter function.

- Default maximum: **3 attempts**, including the initial request.
- Base backoff: **0.5 seconds**; delay cap: **8 seconds**.
- Full jitter: sample uniformly from zero to the capped exponential delay.
- Set `--max-attempts 1` to disable retries.

| Failure | Retried? |
| --- | --- |
| HTTP 408, 429, 500, 502, 503, 504, 529 | Yes, within attempt budget |
| Network or timeout errors classified as transient | Yes |
| HTTP 401 / 403, certificate verification failures | No |
| Other HTTP statuses not listed above | No |
| Invalid or incomplete provider responses | No |
| Incorrect model answer | No; it is a scoring outcome |

A recovered request still needs to pass scoring. Retrying is not equivalent to improving model accuracy. The implementation uses one retry wrapper per sequential evaluation and is not thread-safe.

## Evaluation metrics

Report schema v2 retains the original fields and adds operational metrics. Let `N` be all evaluated cases, `P` passes, `F` failures, and `E` execution errors; `N = P + F + E`.

| Report field | Definition |
| --- | --- |
| `accuracy` | `P / N` — end-to-end success, including errors in denominator |
| `completed_accuracy` | `P / (P + F)` — correctness among completed cases; null if none complete |
| `completion_rate` | `(P + F) / N` |
| `mean_case_latency_ms` | Mean provider-call duration per case, including retries and backoff, excluding scoring |
| `case_latency_p50_ms`, `case_latency_p95_ms` | Nearest-rank case latency percentiles |
| `attempt_latency_p50_ms`, `attempt_latency_p95_ms` | Nearest-rank recorded attempt latency percentiles, excluding backoff |
| `recorded_attempts` | Number of recorded provider attempts |
| `retry_count` | Additional recorded attempts after the first per case |
| `retry_success_rate` | Completed retried cases / retried cases; null when no retries occur |
| `attempt_error_categories` | Counts of categorized errors across recorded attempts, including recovered errors |
| `dataset_sha256` | SHA-256 of exact dataset bytes |

The legacy `mean_attempt_latency_ms` field retains its case-level meaning for compatibility; prefer `mean_case_latency_ms`. Attempt percentiles are null if no attempt records are available. An empty evaluation cannot be summarized.

Each case record includes its identifier, status, expected and actual output, latency, error type, and available attempt records. Each recorded attempt includes its number, duration, error category, HTTP status, and scheduled backoff. The CLI also includes configuration values in the report.

## Offline evaluation results

These results are taken from the archived local JSON reports, not from a live-model benchmark.

| Metric | Five-case replay | Three-case retry demo |
| --- | ---: | ---: |
| Cases | 5 | 3 |
| Pass | 4 | 1 |
| Fail | 1 | 1 |
| Execution error | 0 | 1 |
| End-to-end accuracy | 80% | 33.3% |
| Completed accuracy | 80% | 50% |
| Completion rate | 100% | 66.7% |
| Recorded attempts | 5 | 4 |
| Retries | 0 | 1 |
| Retry recovery rate | N/A | 100% (1 of 1) |

The retry experiment records one rate-limit error and one authentication error across four attempts. The rate-limited case recovers and passes; the incorrect answer fails without retrying; the authentication failure terminates its case without retrying.

Source reports: [Part 01 replay](verification/part-01/demo.json) · [Part 02 replay](verification/replay-part-02.json) · [Part 02 retry experiment](verification/retry-part-02.json).

Replay and scripted timings reflect local execution, not real provider network latency. A one-case recovery rate is illustrative, not statistically meaningful.

## Project structure

```text
llm-evaluation-framework/
├── src/llm_eval/
│   ├── __init__.py
│   ├── __main__.py            # CLI and regression gate
│   ├── core.py                # Dataset, provider protocol, scoring, reports
│   └── providers.py           # HTTP adapters, retries and attempt records
├── datasets/
│   ├── cases.json
│   └── replay.json
├── examples/
│   └── retry_demo.py
├── tests/
│   ├── test_core.py
│   ├── test_cli.py
│   └── test_providers.py
├── assets/                    # Covers and architecture diagrams
├── verification/              # Archived logs and evaluation reports
│   └── part-01/               # Original verification records
├── .github/workflows/ci.yml
├── .env.example
├── .gitignore
├── pyproject.toml
├── LICENSE
└── README.md
```

## Verification

The following historical results are supported by the included local verification logs and release documentation. They are not a live CI status.

| Verification | Part 01 / v0.1.0 | Part 02 / v0.2.0 |
| --- | --- | --- |
| Locally tested Python version | 3.13.5 | 3.13.5 |
| Automated tests passed | 10/10 | 23/23 |
| Installed-package tests | 10/10 | 23/23 |
| Live provider requests | Not applicable | Not performed |
| Hosted GitHub Actions run | Unconfirmed | Unconfirmed |

Part 02 retains the ten original tests and adds thirteen provider and retry tests: seven adapter tests and six retry tests. Coverage includes response parsing, malformed payloads, incomplete outputs, missing credentials, status mapping, timeouts, retry exhaustion, policy validation, recovery, timing, and reporting. These counts describe tests, not measured code coverage.

### Archived test logs

- Part 01: [source tests](verification/part-01/test-results.txt) · [installed tests](verification/part-01/installed-tests.txt)
- Part 02: [source tests](verification/tests-part-02.txt) · [installed tests](verification/installed-tests-part-02.txt) · [installation log](verification/install-part-02.txt)

The [GitHub Actions workflow](.github/workflows/ci.yml) is configured to run on pushes and pull requests using Python 3.10 and 3.13 on Ubuntu. It installs the package, executes tests, runs the replay accuracy gate, and executes the retry demo. Configured Python versions are not evidence of successful hosted runs.

## Release history

| Version | Git tag convention | Scope | Historical tests |
| --- | --- | --- | ---: |
| v0.1.0 | `part-01` | Core evaluation engine | 10 passed |
| v0.2.0 | `part-02` | Provider adapters, retries and observability | 23 passed |

## Series roadmap

**Building an AI Model Evaluation Framework from Scratch**

| Part | Technical article | Status |
| --- | --- | --- |
| 01 | Designing the Core Evaluation Engine | Implemented |
| 02 | Designing a Provider-Agnostic LLM Architecture | Implemented |
| 03 | Measuring LLM Accuracy and Reliability | Planned |
| 04 | Building an Automated Code Evaluation Pipeline | Planned |
| 05 | Evaluating LLM Reasoning and Consistency | Planned |
| 06 | Measuring Latency, Token Usage and Cost | Planned |
| 07 | Scaling AI Evaluations with Async Python | Planned |
| 08 | Detecting AI Model Regressions with CI/CD | Planned |
| 09 | Building an AI Evaluation Dashboard | Planned |
| 10 | Deploying a Production-Ready Evaluation Platform | Planned |

Future parts are proposed scope, not implemented capabilities or guaranteed release dates. The existing CI accuracy gate and latency instrumentation provide foundations for the later, more comprehensive regression and performance work.

## Limitations

- Evaluation is sequential; no concurrency, streaming, tool calls, or automatic provider fallback.
- The timeout is socket-level rather than a global request or run deadline.
- Retry-After handling, coordinated rate limiting, circuit breaking, and token/cost accounting are not implemented.
- Retries may duplicate billable requests. Permanent authentication failures are not retried, but the run continues with later cases.
- Live integrations are text-only and have been tested with mocked responses, not live API calls.
- Exact-match scoring does not measure partial correctness, semantic similarity, reasoning, or code execution.
- The small synthetic fixtures are useful regression examples, not representative datasets for general LLM quality.
- The current CLI gates on end-to-end accuracy only; it does not enforce independent latency or completion thresholds.

## Security and data handling

Live providers transmit prompts to external services. Use synthetic or explicitly approved data, review provider retention policies, and account for request and retry charges. Never commit API keys, confidential datasets, or sensitive reports. Reports contain expected and actual response text; review them before sharing. The included `.gitignore` excludes common local artifacts, but it does not replace a review of staged files.

## Contributing

Issues and improvements are welcome, especially reproducible failure cases, scoring strategies, and provider contract tests. Keep offline tests independent of paid credentials, preserve the provider interface where practical, and include tests for behavioral changes. Run the automated suite and both offline demonstrations before submitting a change. Document any live verification separately from mocked or replay testing.

## License

Released under the [MIT License](LICENSE).

"""Dataset validation, provider contract, scoring and orchestration."""
from dataclasses import dataclass, asdict, field
from math import ceil
from collections import Counter
from pathlib import Path
from time import perf_counter
from typing import Protocol, Callable
import hashlib
import json

@dataclass(frozen=True)
class Case:
    id: str
    prompt: str
    expected: str

class Provider(Protocol):
    name: str
    def generate(self, prompt: str) -> str: ...

class ReplayProvider:
    """Offline fixture adapter, not an actual language model."""
    name = "replay-v1"
    def __init__(self, responses: dict[str, str]):
        self.responses = responses.copy()
    def generate(self, prompt: str) -> str:
        return self.responses[prompt]

@dataclass(frozen=True)
class Result:
    id: str
    status: str
    actual: str | None
    expected: str
    latency_ms: float
    error_type: str | None = None
    attempts: list[dict] = field(default_factory=list)

def load_dataset(path: Path) -> tuple[list[Case], str]:
    raw = path.read_bytes()
    rows = json.loads(raw)
    if not isinstance(rows, list) or not rows:
        raise ValueError("dataset must be a nonempty array")
    cases = []
    ids = set()
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"id", "prompt", "expected"}
                or any(not isinstance(v, str) or not v.strip() for v in row.values())):
            raise ValueError("each case requires nonempty id, prompt, expected strings")
        if row["id"] in ids:
            raise ValueError("duplicate case id")
        ids.add(row["id"])
        cases.append(Case(**row))
    return cases, hashlib.sha256(raw).hexdigest()

def exact_match(actual: str, expected: str) -> bool:
    return " ".join(actual.casefold().split()) == " ".join(expected.casefold().split())

def evaluate(cases: list[Case], provider: Provider,
             scorer: Callable[[str, str], bool] = exact_match) -> list[Result]:
    results = []
    def attempts():
        getter = getattr(provider, "attempt_records", None)
        return getter() if callable(getter) else []
    for case in cases:
        start = perf_counter()
        try:
            actual = provider.generate(case.prompt)
            if not isinstance(actual, str):
                raise TypeError("provider must return str")
        except Exception as exc:
            results.append(Result(case.id, "error", None, case.expected,
                                  (perf_counter()-start)*1000, type(exc).__name__, attempts()))
            continue
        latency = (perf_counter()-start)*1000
        # Scorer defects should fail the run rather than masquerade as model errors.
        passed = scorer(actual, case.expected)
        results.append(Result(case.id, "pass" if passed else "fail", actual,
                              case.expected, latency, attempts=attempts()))
    return results

def report(results: list[Result], provider: str, dataset_sha256: str) -> dict:
    if not results:
        raise ValueError("cannot summarize an empty run")
    total = len(results)
    counts = {s: sum(r.status == s for r in results) for s in ("pass", "fail", "error")}
    completed = total - counts["error"]
    all_attempts = [a for r in results for a in r.attempts]
    retried = [r for r in results if len(r.attempts)>1]
    def percentile(values, p):
        return sorted(values)[ceil(len(values)*p)-1] if values else None
    return {"schema_version": 2, "provider": provider, "dataset_sha256": dataset_sha256,
            "total": total, **counts, "accuracy": counts["pass"]/total,
            "completed_accuracy": counts["pass"]/completed if completed else None,
            "mean_attempt_latency_ms": sum(r.latency_ms for r in results)/total,
            "completion_rate": completed/total,
            "mean_case_latency_ms": sum(r.latency_ms for r in results)/total,
            "case_latency_p50_ms": percentile([r.latency_ms for r in results], .5),
            "case_latency_p95_ms": percentile([r.latency_ms for r in results], .95),
            "attempt_latency_p50_ms": percentile([a["latency_ms"] for a in all_attempts], .5),
            "attempt_latency_p95_ms": percentile([a["latency_ms"] for a in all_attempts], .95),
            "recorded_attempts": len(all_attempts),
            "retry_count": sum(len(r.attempts)-1 for r in results if r.attempts),
            "retry_success_rate": sum(r.status != "error" for r in retried)/len(retried) if retried else None,
            "attempt_error_categories": dict(Counter(a["category"] for a in all_attempts if a["category"])),
            "results": [asdict(r) for r in results]}

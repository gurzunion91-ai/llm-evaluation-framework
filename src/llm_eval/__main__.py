import argparse
import json
from pathlib import Path
from .core import load_dataset, ReplayProvider, evaluate, report

def main() -> int:
    parser = argparse.ArgumentParser(description="Run offline replay evaluation")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-accuracy", type=float, default=0.0)
    args = parser.parse_args()
    if not 0 <= args.min_accuracy <= 1:
        parser.error("--min-accuracy must be between 0 and 1")
    try:
        cases, digest = load_dataset(args.dataset)
        responses = json.loads(args.responses.read_bytes())
        if not isinstance(responses, dict) or any(not isinstance(v, str) for v in responses.values()):
            raise ValueError("responses must be an object mapping prompts to strings")
        provider = ReplayProvider(responses)
        result = report(evaluate(cases, provider), provider.name, digest)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Input/output error: {exc}\n")
    print(f"{result['pass']}/{result['total']} passed; {result['error']} errors; accuracy={result['accuracy']:.1%}")
    return int(result["accuracy"] < args.min_accuracy)

if __name__ == "__main__":
    raise SystemExit(main())

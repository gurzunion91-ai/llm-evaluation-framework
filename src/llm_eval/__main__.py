import argparse
import json
import os
from .providers import HTTPProvider, RetryingProvider, RetryPolicy
from pathlib import Path
from .core import load_dataset, ReplayProvider, evaluate, report

def main() -> int:
    parser = argparse.ArgumentParser(description="Run provider-agnostic evaluation")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--responses", type=Path, )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-accuracy", type=float, default=0.0)
    parser.add_argument("--provider", choices=["replay","openai","anthropic","gemini"], default="replay")
    parser.add_argument("--model")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--max-tokens", type=int, default=256)
    args = parser.parse_args()
    if not 0 <= args.min_accuracy <= 1:
        parser.error("--min-accuracy must be between 0 and 1")
    try:
        cases, digest = load_dataset(args.dataset)
        if args.provider == "replay":
            if not args.responses: raise ValueError("--responses required for replay")
            responses = json.loads(args.responses.read_bytes())
            if not isinstance(responses, dict) or any(not isinstance(v, str) for v in responses.values()):
                raise ValueError("responses must be an object mapping prompts to strings")
            provider = ReplayProvider(responses)
        else:
            if not args.model: raise ValueError("--model required for live providers")
            env = {"openai":"OPENAI_API_KEY", "anthropic":"ANTHROPIC_API_KEY", "gemini":"GEMINI_API_KEY"}[args.provider]
            provider = HTTPProvider(args.provider,args.model,os.environ.get(env,""),args.timeout,args.max_tokens)
        provider = RetryingProvider(provider, RetryPolicy(args.max_attempts))
        result = report(evaluate(cases, provider), provider.name, digest)
        result["configuration"] = {"max_attempts": args.max_attempts, "timeout_seconds": args.timeout if args.provider != "replay" else None, "max_output_tokens": args.max_tokens if args.provider != "replay" else None}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Input/output error: {exc}\n")
    print(f"{result['pass']}/{result['total']} passed; {result['error']} errors; accuracy={result['accuracy']:.1%}")
    return int(result["accuracy"] < args.min_accuracy)

if __name__ == "__main__":
    raise SystemExit(main())

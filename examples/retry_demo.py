"""Simulate a transient failure, wrong answer and permanent failure offline."""
import json
from llm_eval.core import Case, evaluate, report
from llm_eval.providers import ProviderError, RetryingProvider, RetryPolicy
class DemoProvider:
    name = 'scripted-retry-demo'
    def __init__(self): self.calls = 0
    def generate(self, prompt):
        self.calls += 1
        if prompt == 'recover' and self.calls == 1: raise ProviderError('rate_limit', True, 429)
        if prompt == 'broken': raise ProviderError('authentication', False, 401)
        return 'no' if prompt == 'wrong' else 'yes'
if __name__ == '__main__':
    import hashlib
    cases = [Case(x,x,'yes') for x in ('recover','wrong','broken')]
    from dataclasses import asdict
    digest = hashlib.sha256(json.dumps([asdict(c) for c in cases],sort_keys=True).encode()).hexdigest()
    provider = RetryingProvider(DemoProvider(),RetryPolicy(base_delay=.01),jitter=lambda a,b:b)
    print(json.dumps(report(evaluate(cases,provider),provider.name,digest),indent=2))

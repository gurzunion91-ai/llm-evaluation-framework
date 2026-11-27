"""Text-only HTTP adapters and sequential retry telemetry."""
from dataclasses import dataclass, asdict
import json
import math
import random
import time
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from http.client import HTTPException
from typing import Callable

class ProviderError(Exception):
    def __init__(self, category, retryable=False, status=None):
        super().__init__(category)
        self.category, self.retryable, self.status = category, retryable, status

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def post_json(url, headers, payload, timeout):
    request = Request(url, json.dumps(payload).encode(),
                      {'Content-Type': 'application/json', **headers}, method='POST')
    try:
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(2_000_001)
    except HTTPError as exc:
        status = exc.code
        exc.close()
        category = ('rate_limit' if status == 429 else 'authentication' if status in (401,403)
                    else 'server' if 500 <= status < 600 else 'http_error')
        raise ProviderError(category, status in (408,429,500,502,503,504,529), status) from None
    except (TimeoutError, URLError, HTTPException, OSError) as exc:
        reason = getattr(exc, 'reason', exc)
        # Certificate failures are not transient.
        import ssl
        if isinstance(reason, ssl.SSLCertVerificationError):
            raise ProviderError('tls') from None
        raise ProviderError('timeout' if isinstance(reason, TimeoutError) else 'network', True) from None
    try:
        if len(raw) > 2_000_000: raise ValueError()
        data = json.loads(raw)
        if not isinstance(data, dict): raise ValueError()
        return data
    except (ValueError, UnicodeError):
        raise ProviderError('invalid_response') from None

class HTTPProvider:
    def __init__(self, vendor, model, key, timeout=30, max_tokens=256, transport=post_json):
        if vendor not in ('openai','anthropic','gemini') or not model.strip() or not key.strip():
            raise ValueError('vendor, model and API key required')
        if not math.isfinite(timeout) or timeout <= 0 or max_tokens < 1:
            raise ValueError('positive timeout and max_tokens required')
        self.vendor, self.model, self._key = vendor, model, key
        self.timeout, self.max_tokens, self.transport = timeout, max_tokens, transport
        self.name = f'{vendor}:{model}'
    def generate(self, prompt):
        if self.vendor == 'openai':
            url = 'https://api.openai.com/v1/chat/completions'
            headers = {'Authorization': f'Bearer {self._key}'}
            payload = {'model':self.model,'messages':[{'role':'user','content':prompt}], 'max_completion_tokens':self.max_tokens}
        elif self.vendor == 'anthropic':
            url = 'https://api.anthropic.com/v1/messages'
            headers = {'x-api-key':self._key,'anthropic-version':'2023-06-01'}
            payload = {'model':self.model,'messages':[{'role':'user','content':prompt}], 'max_tokens':self.max_tokens}
        else:
            url = 'https://generativelanguage.googleapis.com/v1beta/models/'+quote(self.model,safe='')+':generateContent'
            headers = {'x-goog-api-key':self._key}
            payload = {'contents':[{'role':'user','parts':[{'text':prompt}]}], 'generationConfig':{'maxOutputTokens':self.max_tokens}}
        data = self.transport(url, headers, payload, self.timeout)
        try:
            if self.vendor == 'openai':
                choice = data['choices'][0]
                if choice['finish_reason'] != 'stop': raise ProviderError('incomplete_output')
                text = choice['message']['content']
            elif self.vendor == 'anthropic':
                if data['stop_reason'] != 'end_turn': raise ProviderError('incomplete_output')
                text = ''.join(b['text'] for b in data['content'] if b['type']=='text')
            else:
                candidate = data['candidates'][0]
                if candidate['finishReason'] != 'STOP': raise ProviderError('incomplete_output')
                text = ''.join(p['text'] for p in candidate['content']['parts'] if 'text' in p and not p.get('thought'))
            if not isinstance(text,str) or not text.strip(): raise ValueError()
            return text
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            raise ProviderError('invalid_response') from None

@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 0.5
    max_delay: float = 8.0
    def __post_init__(self):
        if not isinstance(self.max_attempts,int) or not 1 <= self.max_attempts <= 10 or not all(math.isfinite(x) and x >= 0 for x in (self.base_delay,self.max_delay)):
            raise ValueError('invalid retry policy')

@dataclass(frozen=True)
class Attempt:
    number: int
    latency_ms: float
    category: str | None
    http_status: int | None
    backoff_ms: float

class RetryingProvider:
    """One instance per sequential evaluation; not thread-safe."""
    def __init__(self, provider, policy=RetryPolicy(), sleep=time.sleep, jitter=random.uniform, clock=time.perf_counter):
        self.provider, self.name, self.policy = provider, provider.name, policy
        self.sleep, self.jitter, self.clock = sleep, jitter, clock
        self.attempts = []
    def generate(self, prompt):
        self.attempts = []
        for number in range(1,self.policy.max_attempts+1):
            start = self.clock()
            try:
                text = self.provider.generate(prompt)
                if not isinstance(text,str): raise TypeError('provider must return str')
            except Exception as exc:
                elapsed = (self.clock()-start)*1000
                typed = isinstance(exc,ProviderError)
                retry = typed and exc.retryable and number < self.policy.max_attempts
                delay = self.jitter(0,min(self.policy.max_delay,self.policy.base_delay*2**(number-1))) if retry else 0
                self.attempts.append(Attempt(number,elapsed,exc.category if typed else type(exc).__name__,exc.status if typed else None,delay*1000))
                if not retry: raise
                self.sleep(delay)
            else:
                self.attempts.append(Attempt(number,(self.clock()-start)*1000,None,None,0))
                return text
    def attempt_records(self):
        return [asdict(a) for a in self.attempts]

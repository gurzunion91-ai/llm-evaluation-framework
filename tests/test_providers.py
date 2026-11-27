import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from io import BytesIO
from llm_eval.providers import HTTPProvider, ProviderError, RetryingProvider, RetryPolicy, post_json
from llm_eval.core import Case, evaluate, report

FIXTURES = {
 'openai': {'choices':[{'finish_reason':'stop','message':{'content':'yes'}}]},
 'anthropic': {'stop_reason':'end_turn','content':[{'type':'text','text':'yes'}]},
 'gemini': {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'secret thought','thought':True},{'text':'yes'}]}}]},
}
class AdapterTests(unittest.TestCase):
    def test_adapters(self):
        for vendor, fixture in FIXTURES.items():
            with self.subTest(vendor=vendor):
                calls=[]
                def transport(*args): calls.append(args); return fixture
                p=HTTPProvider(vendor,'model','fake-key',transport=transport)
                self.assertEqual(p.generate('question'),'yes')
                url,headers,payload,timeout=calls[0]
                self.assertTrue(url.startswith('https://'))
                self.assertIn('question',str(payload))
                self.assertEqual(timeout,30)
                self.assertNotIn('fake-key',url)
                self.assertIn('fake-key',str(headers))
    def test_invalid_payloads(self):
        for vendor in FIXTURES:
            with self.subTest(vendor=vendor), self.assertRaises(ProviderError) as ctx:
                HTTPProvider(vendor,'m','k',transport=lambda *a:{}).generate('q')
            self.assertEqual(ctx.exception.category,'invalid_response')
    def test_truncated(self):
        with self.assertRaises(ProviderError) as ctx:
            HTTPProvider('openai','m','k',transport=lambda *a:{'choices':[{'finish_reason':'length'}]}).generate('q')
        self.assertEqual(ctx.exception.category,'incomplete_output')
    def test_missing_key(self):
        with self.assertRaises(ValueError): HTTPProvider('openai','m','')
    def test_status_mapping(self):
        for status,retry in [(429,True),(503,True),(401,False),(400,False),(302,False)]:
            with self.subTest(status=status), patch('llm_eval.providers.build_opener') as opener:
                opener.return_value.open.side_effect=HTTPError('https://example.com',status,'secret',{},BytesIO(b'secret'))
                with self.assertRaises(ProviderError) as ctx: post_json('https://example.com',{}, {},1)
                self.assertEqual(ctx.exception.retryable,retry)
                self.assertEqual(ctx.exception.status,status)
                self.assertNotIn('secret',str(ctx.exception))
    def test_timeout(self):
        with patch('llm_eval.providers.build_opener') as opener:
            opener.return_value.open.side_effect=URLError(TimeoutError())
            with self.assertRaises(ProviderError) as ctx: post_json('https://example.com',{}, {},1)
            self.assertEqual(ctx.exception.category,'timeout')
    def test_invalid_json(self):
        with patch('llm_eval.providers.build_opener') as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value=b'not JSON'
            with self.assertRaises(ProviderError): post_json('https://example.com',{}, {},1)

class Scripted:
    name='scripted'
    def __init__(self,steps): self.steps=iter(steps)
    def generate(self,prompt):
        step=next(self.steps)
        if isinstance(step,Exception): raise step
        return step
class RetryTests(unittest.TestCase):
    def test_recovery_and_report(self):
        sleeps=[]
        p=RetryingProvider(Scripted([ProviderError('rate_limit',True,429),'yes','no']),sleep=sleeps.append,jitter=lambda a,b:b)
        rows=evaluate([Case('a','q','yes'),Case('b','q2','yes')],p)
        summary=report(rows,p.name,'hash')
        self.assertEqual(sleeps,[.5])
        self.assertEqual(summary['recorded_attempts'],3)
        self.assertEqual(summary['retry_count'],1)
        self.assertEqual(summary['retry_success_rate'],1)
        self.assertEqual(summary['attempt_error_categories'],{'rate_limit':1})
        self.assertEqual(summary['completed_accuracy'],.5)
        self.assertEqual(len(rows[1].attempts),1)
    def test_exhaustion(self):
        p=RetryingProvider(Scripted([ProviderError('server',True,503)]*3),sleep=lambda _:None)
        rows=evaluate([Case('a','q','yes')],p)
        self.assertEqual(rows[0].status,'error')
        self.assertEqual(len(rows[0].attempts),3)
        self.assertEqual(report(rows,p.name,'hash')['retry_success_rate'],0)
    def test_permanent_error(self):
        p=RetryingProvider(Scripted([ProviderError('authentication')]),sleep=lambda _:self.fail('slept'))
        self.assertEqual(evaluate([Case('a','q','yes')],p)[0].status,'error')
        self.assertEqual(len(p.attempts),1)
    def test_invalid_policy(self):
        for n in (0,11):
            with self.assertRaises(ValueError): RetryPolicy(n)
    def test_no_retry_rate(self):
        p=RetryingProvider(Scripted(['yes']))
        self.assertIsNone(report(evaluate([Case('a','q','yes')],p),p.name,'hash')['retry_success_rate'])
    def test_timing(self):
        clock=iter([0,.1,.6,.8])
        p=RetryingProvider(Scripted([ProviderError('timeout',True),'yes']),sleep=lambda _:None,jitter=lambda a,b:b,clock=lambda:next(clock))
        p.generate('q')
        self.assertAlmostEqual(p.attempts[0].latency_ms,100)
        self.assertAlmostEqual(p.attempts[1].latency_ms,200)
        self.assertEqual(p.attempts[0].backoff_ms,500)

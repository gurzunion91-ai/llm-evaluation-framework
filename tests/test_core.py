import json
import tempfile
import unittest
from pathlib import Path
from llm_eval.core import Case, ReplayProvider, evaluate, report, exact_match, load_dataset

class CoreTests(unittest.TestCase):
    def test_normalization(self):
        self.assertTrue(exact_match('  Git\tADD ', 'git add'))
    def test_not_substring(self):
        self.assertFalse(exact_match('not 404', '404'))
    def test_pass_fail_error(self):
        cases = [Case('a','a','yes'), Case('b','b','yes'), Case('c','c','yes')]
        rows = evaluate(cases, ReplayProvider({'a':'YES','b':'no'}))
        self.assertEqual([r.status for r in rows], ['pass','fail','error'])
        self.assertEqual(rows[2].error_type, 'KeyError')
        self.assertTrue(all(r.latency_ms >= 0 for r in rows))
        summary = report(rows, 'replay', 'hash')
        self.assertEqual(summary['accuracy'], 1/3)
        self.assertEqual(summary['completed_accuracy'], 1/2)
    def test_all_errors(self):
        summary = report(evaluate([Case('a','a','b')], ReplayProvider({})), 'replay','hash')
        self.assertIsNone(summary['completed_accuracy'])
    def test_empty_report(self):
        with self.assertRaises(ValueError): report([], 'replay','hash')
    def test_custom_scorer(self):
        self.assertEqual(evaluate([Case('a','a','b')], ReplayProvider({'a':'c'}), lambda a,b: True)[0].status,'pass')
    def test_scorer_failure_propagates(self):
        def broken(a,b): raise RuntimeError('bug')
        with self.assertRaises(RuntimeError): evaluate([Case('a','a','b')], ReplayProvider({'a':'c'}), broken)
    def test_invalid_provider_output(self):
        self.assertEqual(evaluate([Case('a','a','b')], ReplayProvider({'a':None}))[0].error_type,'TypeError')
    def test_dataset_validation(self):
        row = {'id':'x','prompt':'q','expected':'a'}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'cases.json'
            for invalid in ([], {}, [row,row], [{'id':'x','prompt':'','expected':'a'}], [None]):
                with self.subTest(invalid=invalid):
                    path.write_text(json.dumps(invalid))
                    with self.assertRaises(ValueError): load_dataset(path)
            path.write_text(json.dumps([row]))
            cases, digest = load_dataset(path)
            self.assertEqual(cases,[Case(**row)])
            self.assertEqual(len(digest),64)

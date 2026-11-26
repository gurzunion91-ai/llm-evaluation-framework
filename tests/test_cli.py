import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
class CLITests(unittest.TestCase):
    def test_thresholds(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)/'report.json'
            cmd = [sys.executable,'-m','llm_eval','--dataset',str(ROOT/'datasets/cases.json'),'--responses',str(ROOT/'datasets/replay.json'),'--output',str(output)]
            for threshold, expected in [('0.8',0),('0.81',1),('nan',2)]:
                run = subprocess.run(cmd+['--min-accuracy',threshold],capture_output=True,text=True)
                self.assertEqual(run.returncode,expected,run.stderr)
            self.assertEqual(json.loads(output.read_text())['accuracy'],0.8)

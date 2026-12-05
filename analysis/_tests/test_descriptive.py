import json
from pathlib import Path
import subprocess
import sys
import unittest

from analysis.descriptive import MAX_VALUES, analyze_request, summarize


class DescriptiveTests(unittest.TestCase):
    def test_numeric_summary_and_missing_values(self):
        result = summarize([1, 2, None, 3, 4, 5])
        self.assertEqual(result, {
            "total_count": 6, "valid_count": 5, "missing_count": 1,
            "mean": 3, "median": 3, "minimum": 1, "maximum": 5,
            "sample_stddev": 2.5**0.5,
        })

    def test_single_value_and_all_missing(self):
        self.assertIsNone(summarize([4, None])["sample_stddev"])
        result = summarize([None, None])
        self.assertEqual(result["valid_count"], 0)
        self.assertEqual(result["missing_count"], 2)
        self.assertTrue(all(result[k] is None for k in (
            "mean", "median", "minimum", "maximum", "sample_stddev")))

    def test_reject_invalid_values_and_payload(self):
        for values in ([], [1]*(MAX_VALUES+1), [True], ["2"], [float("nan")],
                       [float("inf")], [10**400], [1, {}]):
            with self.subTest(values=repr(values)[:80]), self.assertRaises(ValueError):
                summarize(values)
        with self.assertRaises(ValueError):
            analyze_request({"values": [1], "path": "/etc/passwd"})

    def test_cli_actual_stdin_stdout(self):
        script = Path(__file__).resolve().parents[1] / "descriptive.py"
        result = subprocess.run([sys.executable, "-I", "-B", str(script)],
            input=b'{"values":[1,2,3,null]}', capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["statistics"]["mean"], 2)
        invalid = subprocess.run([sys.executable, "-I", "-B", str(script)],
            input=b'{"values":[true]}', capture_output=True, timeout=5)
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(json.loads(invalid.stdout)["status"], "INVALID_INPUT")

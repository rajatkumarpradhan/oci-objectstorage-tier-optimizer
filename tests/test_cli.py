"""Tests for the tier optimizer CLI."""

import contextlib
import io
import json
import os
import unittest

from tiering.cli import EXIT_MISSED_SAVINGS, EXIT_OK, EXIT_USAGE, main

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "..", "samples")
USAGE = os.path.join(SAMPLES, "usage.csv")
RATES = os.path.join(SAMPLES, "rates.json")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_the_sample_report_succeeds(self):
        code, output, _ = run([USAGE, "--rates", RATES])
        self.assertEqual(code, EXIT_OK)
        self.assertIn("monthly savings     112.74", output)
        self.assertIn("MOVE_TO_ARCHIVE", output)

    def test_json_output_lists_every_bucket(self):
        code, output, _ = run([USAGE, "--rates", RATES, "--format", "json"])
        self.assertEqual(code, EXIT_OK)
        payload = json.loads(output)
        self.assertEqual(payload["buckets"], 8)
        self.assertAlmostEqual(payload["monthly_savings"], 112.74)
        self.assertEqual(len(payload["recommendations"]), 8)

    def test_a_savings_floor_can_fail_the_run(self):
        code, _, _ = run([USAGE, "--rates", RATES, "--min-savings", "500"])
        self.assertEqual(code, EXIT_MISSED_SAVINGS)

    def test_default_rates_apply_without_a_rate_file(self):
        code, output, _ = run([USAGE])
        self.assertEqual(code, EXIT_OK)
        self.assertIn("monthly savings", output)

    def test_a_missing_report_exits_with_usage(self):
        code, output, err = run(["/nonexistent/usage.csv"])
        self.assertEqual(code, EXIT_USAGE)
        self.assertEqual(output, "")
        self.assertIn("usage report not found", err)

    def test_a_negative_savings_floor_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main([USAGE, "--min-savings", "-1"])
        self.assertEqual(caught.exception.code, EXIT_USAGE)


if __name__ == "__main__":
    unittest.main()

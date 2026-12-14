import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from seatlog import audit

ROOT = Path(__file__).resolve().parents[1]
HEADER = "timestamp,event,feature,session_id\n"
T = "2026-01-01T00:00:00Z"

def run(*events):
    return audit(io.StringIO(HEADER + "".join(f"{T},{e}\n" for e in events)))

class AuditTests(unittest.TestCase):
    def test_peak_and_open(self):
        self.assertEqual(run("OUT,x,a", "OUT,x,b", "IN,x,a")["features"]["x"],
                         {"peak_observed": 2, "open_at_end": 1, "denied_events": 0})

    def test_denial_never_consumes_a_seat(self):
        self.assertEqual(run("DENY,x,a")["features"]["x"],
                         {"peak_observed": 0, "open_at_end": 0, "denied_events": 1})

    def test_duplicate_checkout_and_unmatched_return(self):
        result = run("OUT,x,a", "OUT,x,a", "IN,x,b")
        self.assertEqual(result["features"]["x"]["open_at_end"], 1)
        self.assertEqual([(x["line"], x["kind"]) for x in result["anomalies"]],
                         [(3, "duplicate_checkout"), (4, "unmatched_checkin")])

    def test_features_are_separate(self):
        result = run("OUT,x,a", "OUT,y,a", "IN,x,a")
        self.assertEqual(result["features"]["x"]["open_at_end"], 0)
        self.assertEqual(result["features"]["y"]["open_at_end"], 1)

    def test_return_allows_reuse(self):
        result = run("OUT,x,a", "IN,x,a", "OUT,x,a")
        self.assertEqual(result["anomalies"], [])
        self.assertEqual(result["features"]["x"]["peak_observed"], 1)

    def test_no_events(self):
        self.assertEqual(run(), {"basis": "observed_from_empty", "features": {}, "anomalies": []})

    def test_reject_naive_timestamp(self):
        with self.assertRaisesRegex(ValueError, "with offset"):
            audit(io.StringIO(HEADER + "2026-01-01T00:00:00,OUT,x,a\n"))

    def test_reject_reversed_instant_even_across_timezones(self):
        with self.assertRaisesRegex(ValueError, "nondecreasing"):
            audit(io.StringIO(HEADER + f"{T},OUT,x,a\n2026-01-01T08:59:00+09:00,IN,x,a\n"))

    def test_invalid_fields(self):
        for event in ("OTHER,x,a", "OUT,x,", "OUT, x,a", "OUT,x"):
            with self.subTest(event=event), self.assertRaisesRegex(ValueError, "line 2"):
                run(event)

    def test_example_cli(self):
        result = subprocess.run([sys.executable, str(ROOT / "seatlog.py"),
                                 str(ROOT / "examples/synthetic.csv")],
                                capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), json.loads(
            (ROOT / "examples/expected.json").read_text(encoding="utf8")))

    def test_bad_input_writes_no_partial_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "invalid.csv"
            p.write_text(HEADER + f"{T},OUT,x,a\n{T},BOGUS,x,b\n", encoding="utf8")
            result = subprocess.run([sys.executable, str(ROOT / "seatlog.py"), str(p)],
                                    capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertIn("line 3", result.stderr)

if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from ledger.cash import series
from ledger.inputs import read
from ledger.report import build
from ledger.review import review

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples" / "orders.json"
CASH = ROOT / "examples" / "retail.csv"


class Report(unittest.TestCase):
    def test_dashboard_freeze_and_safety(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            build(out, "2026-01-15")
            raw = (out / "index.html").read_text(encoding="utf8")
            self.assertNotIn("TEST-B-LATER", raw)
            self.assertNotIn("script src=", raw)
            payload = read(out / "analysis.json")
            self.assertEqual(payload["order"]["stress"], 2160)
            self.assertEqual(len(payload["retail"]), 10)
            with self.assertRaises(FileExistsError):
                build(out, "2026-01-31")
            self.assertEqual(raw, (out / "index.html").read_text(encoding="utf8"))

    def test_user_text_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "report"
            raw = Path(temp) / "orders.json"
            raw.write_text('{"a":1, "a":2}', encoding="utf8")
            with self.assertRaises(ValueError):
                read(raw)
            case = read(DATA)
            case["name"] = "</script><script>alert(1)</script>"
            raw.write_text(json.dumps(case), encoding="utf8")
            build(out, "2026-01-31", case=raw)
            self.assertNotIn(case["name"], (out / "index.html").read_text(encoding="utf8"))
            self.assertFalse(read(out / "analysis.json")["synthetic"])

    def test_retail_only_filter(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "report"
            build(out, "2024-12-31", retail_only=True)
            payload = read(out / "analysis.json")
            self.assertIsNone(payload["order"])
            self.assertEqual(len(payload["retail"]), 5)
            self.assertNotIn("2025-10-08", (out / "index.html").read_text(encoding="utf8"))

    def test_dates_scope_identity(self):
        d = read(DATA)
        for doc in d["evidence"]:
            if doc["deal"] == "A" and doc["source"] != "bank":
                doc["occurred"] = "2024-12-30"
        a = review(d, "2026-01-31")
        self.assertEqual(a["rows"][0]["cutoff"], "prior")
        self.assertEqual(a["stress"], 2400)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "cash.csv"
            for old, new in [("Dillards,2023", "Nordstrom,2023"), (",1,F-8,", ",0,F-8,")]:
                path.write_text(CASH.read_text(encoding="utf8").replace(old, new, 1), encoding="utf8")
                with self.assertRaises(ValueError):
                    series(path, "2025-12-31")

    def test_shorter_year(self):
        c = next(p for p in series(CASH, "2024-12-31") if p["now"]["company"] == "Costco")
        self.assertTrue(c["weekly_flip"])
        self.assertLess(c["values"][0], 0)

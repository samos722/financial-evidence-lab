import json
import unittest
from pathlib import Path

from ledger.review import review

ROOT = Path(__file__).resolve().parents[1]


class Review(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "examples" / "orders.json").read_text(encoding="utf8"))

    def run_at(self, when="2026-01-15"):
        return review(self.d, when)

    def test_materiality_and_receipts(self):
        r = self.run_at()
        self.assertEqual((r["base"], r["floor"], r["stress"]), (3000, 2500, 2160))
        self.assertEqual(r["witness"], ["A"])
        a, b, c = r["rows"][:3]
        self.assertEqual((a["cutoff"], a["cash"], a["exposure"]), ("conflict", "matched", 600))
        self.assertEqual((b["cutoff"], b["cash"], b["exposure"]), ("missing", "not_due", 240))
        self.assertEqual((c["cutoff"], c["cash"], c["exposure"]), ("supported", "overdue", 0))
        self.assertEqual(r["screen"]["gap"], 2800)
        self.assertIn("receivables", r["screen"]["flags"])
        self.assertEqual(r["screen"]["sample"], 3700)

    def test_evidence_time_and_control(self):
        r = self.run_at("2026-01-05")
        self.assertNotIn("TEST-B-LATER", json.dumps(r))
        self.assertEqual(r["rows"][0]["cutoff"], "missing")
        self.assertEqual(self.run_at("2026-01-31")["stress"], 2400)
        self.assertEqual(self.run_at("2026-01-31")["rows"][1]["cutoff"], "supported")
        for x in self.d["evidence"]:
            if x["deal"] == "A" and x["source"] == "customer":
                x["occurred"] = "2025-12-30"
        self.assertEqual(self.run_at("2026-01-31")["stress"], 3000)
        with self.assertRaises(ValueError):
            self.run_at("2025-12-31")

    def test_equality_joint_and_prior_failure(self):
        for floor, expected in [(2160, []), (2161, ["A", "B"]), (2400, ["A", "B"]), (2401, ["A"]), (3100, [])]:
            self.d["floor"] = floor
            self.assertEqual(self.run_at()["witness"], expected)

    def test_missing_is_not_clearance(self):
        self.d["deals"][0]["acceptance"] = "unknown"
        self.assertEqual(self.run_at()["rows"][0]["cutoff"], "terms")
        self.d["evidence"] = []
        self.assertEqual(self.run_at()["stress"], 1360)
        self.d["deals"][0]["acceptance"] = "no"
        self.assertEqual(self.run_at()["rows"][0]["cutoff"], "outside")

    def test_which_evidence_decides_both_outcomes(self):
        for floor, expected in [
            (2160, {}),
            (2161, {"A": "keep", "B": "keep"}),
            (2500, {"A": "both", "B": "neither"}),
            (2900, {"A": "defer", "B": "defer"}),
            (3001, {}),
        ]:
            self.d["floor"] = floor
            r = self.run_at()
            self.assertEqual({x["id"]: x["decides"] for x in r["queue"]}, expected)
        self.d["floor"] = 2500
        self.assertEqual(self.run_at()["queue"][0]["keep_min"], 2760)
        self.assertEqual(self.run_at()["queue"][0]["defer_max"], 2400)
        self.assertEqual(len(self.run_at("2026-01-31")["queue"]), 1)

    def test_partial_payment_not_counted_twice(self):
        next(x for x in self.d["evidence"] if x["source"] == "bank")["amount"] = 250
        a = self.run_at()["rows"][0]
        self.assertEqual((a["exposure"], a["cash"]), (600, "difference"))
        self.assertEqual(self.run_at()["stress"], 2160)

    def test_source_and_value_errors(self):
        for key, val in [("known", "2024-01-01"), ("deal", "NONE"), ("amount", -1), ("source", "rumour")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.d["evidence"][0][key] = val
                self.run_at()
            self.setUp()
        for key, val in [("cost", 1501), ("sales", True), ("acceptance", None), ("booked", "2026-01-01")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.d["deals"][0][key] = val
                self.run_at()
            self.setUp()
        for key in ["deals", "evidence"]:
            self.d[key].append(self.d[key][0].copy())
            with self.assertRaises(ValueError):
                self.run_at()
            self.setUp()
        self.d["sample_sales"] += 1
        with self.assertRaises(ValueError):
            self.run_at()

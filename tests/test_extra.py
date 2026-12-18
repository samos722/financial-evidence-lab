import json
import unittest
from itertools import product
from pathlib import Path

from ledger.review import review

ROOT = Path(__file__).resolve().parents[1]


class MoreEvidence(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "examples" / "orders.json").read_text(encoding="utf8"))

    def test_all_thresholds_against_independent_enumeration(self):
        # Expected exposures are hand-calculated from the dated evidence, not from review().
        for date, items in [
            ("2026-01-05", {"A": 600, "B": 240}),
            ("2026-01-15", {"A": 600, "B": 240}),
            ("2026-01-31", {"A": 600}),
        ]:
            options = {}
            for bits in product([False, True], repeat=len(items)):
                removed = frozenset(k for k, bit in zip(items, bits) if bit)
                options[removed] = 3000 - sum(items[k] for k in removed)
            for floor in range(2158, 3003):
                r = review(dict(self.d, floor=floor), date)
                below = [s for s, v in options.items() if v < floor]
                self.assertEqual(len(r["witness"]), min(map(len, below), default=0))
                if not below or len(below) == len(options):
                    self.assertEqual(r["queue"], [])
                    continue
                self.assertIn(frozenset(r["witness"]), below)
                self.assertEqual({q["id"] for q in r["queue"]}, set(items))
                for q in r["queue"]:
                    low = min(v for s, v in options.items() if q["id"] not in s)
                    high = max(v for s, v in options.items() if q["id"] in s)
                    self.assertEqual((q["keep_min"], q["defer_max"]), (low, high))
                    self.assertEqual(q["decides"] in {"both", "keep"}, low >= floor)
                    self.assertEqual(q["decides"] in {"both", "defer"}, high < floor)

    def test_late_document_is_not_clearance(self):
        self.d["deals"][0].update(sales=100, cost=80)
        self.d["sample_sales"] -= 1400
        for e in self.d["evidence"]:
            if e["deal"] == "A":
                e["amount"] = 100
        a = review(self.d, "2026-01-31")["rows"][0]
        self.assertEqual([a["cash"], a["cutoff"], a["exposure"]], ["matched", "conflict", 20])

    def test_amount_and_source_collisions(self):
        customer = next(x for x in self.d["evidence"] if x["source"] == "customer" and x["deal"] == "C")
        customer["amount"] -= 1
        self.assertEqual(review(self.d, "2026-01-15")["rows"][2]["cutoff"], "conflict")
        self.d["evidence"].append(dict(customer, ref="DUP-1"))
        with self.assertRaises(ValueError):
            review(self.d, "2026-01-15")

    def test_apparent_early_clearance(self):
        self.d["evidence"] = [x for x in self.d["evidence"] if x["source"] != "internal"]
        self.assertEqual(review(self.d, "2026-01-15")["rows"][0]["cutoff"], "late")
        self.d["deals"][0]["acceptance"] = "no"
        self.assertEqual(review(self.d, "2026-01-15")["rows"][0]["exposure"], 0)

    def test_as_of_evidence_excluded(self):
        v = review(self.d, "2026-01-05")
        self.d["evidence"] = [x for x in self.d["evidence"] if x["known"] <= "2026-01-05"]
        self.assertEqual(v, review(self.d, "2026-01-05"))

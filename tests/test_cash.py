import csv
import tempfile
import unittest
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ledger.cash import series

CSV = Path(__file__).resolve().parents[1] / "examples" / "retail.csv"


class Annual(unittest.TestCase):
    def test_reviewed_annual_snapshot(self):
        # Normalise line endings. Formula checks alone cannot detect every transcription error.
        digest = sha256(CSV.read_text(encoding="utf8").encode()).hexdigest()
        self.assertEqual(digest, "49ec53fd83544c0acc8fa49f6c166abfed8d86cd1accd9f715a78c4547a772c8")

    def test_issuer_alias_swap(self):
        swapped = (
            CSV.read_text(encoding="utf8")
            .replace("Dillards,", "Other,")
            .replace("Nordstrom,", "Dillards,")
            .replace("Other,", "Nordstrom,")
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "swapped.csv"
            p.write_text(swapped, encoding="utf8")
            with self.assertRaises(ValueError):
                series(p, "2025-12-31")

    def test_signed_scenarios(self):
        pairs = series(CSV, "2025-12-31")
        self.assertEqual(len(pairs), 10)
        self.assertEqual(Counter(x["minimum"] for x in pairs), {None: 3, 1: 4, 2: 2, 3: 1})
        self.assertEqual(sum(7 in x["flips"] for x in pairs), 4)
        self.assertEqual(sum(len(x["values"]) for x in pairs), 80)
        cost = next(x for x in pairs if x["now"]["company"] == "Costco" and x["now"]["fy"] == 2025)
        self.assertEqual(
            cost["values"], [1208000, -1419000, 2742000, 115000, 1996000, -631000, 3530000, 903000]
        )
        dg = next(x for x in pairs if x["now"]["company"] == "DollarGeneral" and x["now"]["fy"] == 2024)
        self.assertEqual(dg["flips"], [7])
        self.assertEqual(dg["values"][-1], -190983)
        self.assertEqual(dg["values"][0], 994600)

    def test_asof_and_tampering(self):
        self.assertEqual(series(CSV, "2023-01-01"), [])
        for item in series(CSV, "2024-12-31"):
            self.assertLessEqual(item["now"]["filed"], "2024-12-31")
        with CSV.open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        for key, val in [
            ("capex", "-1"),
            ("start", "2020-01-01"),
            ("filed", "2018-01-01"),
            ("url", "https://www.sec.gov.example.org/"),
            ("inventory", ""),
            ("combined", "2"),
        ]:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as t:
                file = Path(t) / "review.csv"
                with file.open("w", newline="", encoding="utf8") as f:
                    w = csv.DictWriter(f, fieldnames=rows[0].keys())
                    w.writeheader()
                    w.writerows([dict(rows[0], **{key: val})] + rows[1:])
                with self.assertRaises(ValueError):
                    series(file, "2025-12-31")

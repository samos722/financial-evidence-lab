import json
import tempfile
import unittest
from pathlib import Path

from ledger.replay import ANNUAL, replay
from ledger.report import build


class Historical(unittest.TestCase):
    def test_disabled_and_hidden(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "absent.json"
            self.assertEqual(replay("2026-01-31", events=missing)["events"], [])
            with self.assertRaises(ValueError):
                build(Path(tmp) / "no", "2017-04-01", retail_only=True, with_followup=True)
            tampered = Path(tmp) / "events.json"
            tampered.write_text("[]", encoding="utf8")
            with self.assertRaises(ValueError):
                replay("2026-01-31", True, events=tampered)

    def test_yearly_workload(self):
        sample = replay("2017-04-01")["comparisons"]
        for fy, expected in [(2015, [6, 3, 2]), (2016, [4, 1, 0])]:
            counts = [len(x["flags"]) for x in sample if x["fy"] == fy]
            self.assertEqual([sum(n >= t for n in counts) for t in (1, 2, 3)], expected)

    def test_original_vs_future_data(self):
        early = replay("2017-04-01", True)
        self.assertEqual(len(early["comparisons"]), 12)
        self.assertEqual(early["events"], [])
        self.assertEqual(replay("2014-12-31")["comparisons"], [])
        self.assertEqual(len(replay("2017-02-22")["comparisons"]), 9)
        for day, n in [
            ("2019-05-16", 0),
            ("2019-05-17", 1),
            ("2020-08-24", 1),
            ("2020-08-25", 2),
            ("2021-05-02", 2),
            ("2021-05-03", 3),
        ]:
            result = replay(day, True)
            self.assertEqual(len(result["events"]), n)
            self.assertEqual(result["comparisons"], early["comparisons"])
        self.assertEqual(replay("2026-01-31")["events"], [])

    def test_financial_basis(self):
        rows = {(r["company"], r["fy"]): r for r in replay("2017-04-01")["comparisons"]}
        self.assertEqual(rows["SMCI", 2016]["current"]["profit"], 72041)
        self.assertEqual(rows["SMCI", 2016]["current"]["revenue"], 2215573)
        self.assertEqual(rows["SMCI", 2016]["flags"], [])
        self.assertEqual(rows["UAA", 2016]["flags"], ["receivables"])
        self.assertEqual(rows["WDC", 2016]["flags"], ["receivables", "inventory"])
        self.assertEqual(rows["SMCI", 2015]["flags"], ["receivables", "inventory", "divergence"])
        self.assertEqual(rows["UAA", 2015]["current"]["cfo"], -44104)

    def test_archive_tampering(self):
        source = ANNUAL.read_text(encoding="utf8")
        for before, after in [
            ("2215573", "2225022"),
            ("2016-08-26", "2016-07-01"),
            ("SMCI,", "WDC,"),
            ("www.sec.gov/", "www.sec.gov.invalid/"),
            ("2016-06-30", "2016-07-01"),
        ]:
            with self.subTest(before=before), tempfile.TemporaryDirectory() as tmp:
                alt = Path(tmp) / "report.csv"
                self.assertIn(before, source)
                alt.write_text(source.replace(before, after, 1), encoding="utf8")
                with self.assertRaises(ValueError):
                    replay("2017-04-01", annual=alt)
        for broken in [source + "\n" + source.splitlines()[1], "\n".join(source.splitlines()[:-1])]:
            with tempfile.TemporaryDirectory() as tmp:
                alt = Path(tmp) / "report.csv"
                alt.write_text(broken, encoding="utf8")
                with self.assertRaises(ValueError):
                    replay("2017-04-01", annual=alt)

    def test_html_is_really_sealed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "early"
            build(out, "2017-04-01", replay_only=True, with_followup=True)
            for name in ["index.html", "analysis.json"]:
                data = (out / name).read_text(encoding="utf8")
                for later in [
                    "33-10940",
                    "33-10822",
                    "2021-05-03",
                    "2020-08-25",
                    "2019-05-17",
                    "2225022",
                    "TEST-B-LATER",
                    "2025-10-08",
                    "加拿大业务退出",
                    "Nordstrom",
                    "2023",
                    "2025",
                    "订单 A",
                    "虚构教学样本",
                ]:
                    self.assertNotIn(later, data)
            payload = json.loads((out / "analysis.json").read_bytes())
            self.assertEqual(len(payload["replay"]["comparisons"]), 12)
            self.assertIsNone(payload["order"])
            self.assertEqual(payload["retail"], [])
            build(Path(tmp) / "before", "2016-08-25", replay_only=True)
            self.assertNotIn(
                "smci-2016630x10k", (Path(tmp) / "before" / "index.html").read_text(encoding="utf8")
            )

    def test_early_date_without_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            early = build(Path(tmp) / "default", "2017-04-01")
            self.assertTrue(early["replay_only"])
            self.assertIsNone(early["order"])
            self.assertFalse(early["synthetic"])
            self.assertFalse(early["replay"]["events"])
            self.assertEqual(early["replay"], replay("2017-04-01"))

"""Public snapshot checks. Only standard-library, public data or constructed rows."""
import csv
import hashlib
import json
import unittest
from datetime import date

from ledger import reproduce as r


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(r.SNAPSHOT.read_text(encoding="utf-8"))
        with r.WINDOWS.open(encoding="utf-8", newline="") as stream:
            self.rows = list(csv.DictReader(stream))

    def test_release_fixtures(self):
        # Pin the independently checked public edition, including dates and source URLs.
        expected = {
            r.WINDOWS: 'aa9f1a0eb7a9f8657e3660d9151daf43ea1aeb30de7fc72adfd4ced6a35e6fdb',
            r.SNAPSHOT: '9f740823aa1112e23ec1d02c0be07be2b98c74db2d7ee3fa0c254189e2ca00b3',
        }
        for path, checksum in expected.items():
            self.assertEqual(hashlib.sha256(path.read_text(encoding='utf-8').encode()).hexdigest(),
                             checksum)

    def test_all_observed_prompt_thresholds(self):
        e = self.data['experiment']
        self.assertEqual(e['submitted'], [489, 543, 546])
        self.assertEqual(e['explicit'], [545, 556, 547])
        self.assertEqual(e['external_counts'], [[488, 540, 544], [188, 543, 555], [134, 471, 546]])
        for row in self.data['paired_subset'].values():
            a, b = row['qualified_at95']
            exclusive = row['only_one_at95']
            common, rem = divmod(a + b - exclusive, 2)
            self.assertEqual(rem, 0)
            self.assertTrue(0 <= common <= min(a, b) and common + exclusive <= row['paired'])

    def test_counts(self):
        out = r.summary(self.data)
        self.assertEqual(out["submission_net"], 57)
        self.assertEqual(out["full_sample_net_bounds"], [53, 59])
        self.assertEqual(out["external95_drop"], 300)
        self.assertAlmostEqual(out["brier_gain"], 0.00071687865, places=10)
        self.assertAlmostEqual(out["forward_gap_pp"], -15.51614, places=4)
        self.assertEqual(out["questions"], 2613)
        self.assertEqual(out["three_arm_n"], 643)

    def test_reject_bad_totals(self):
        for group, field in [("dispatch", "received"), ("experiment", "all_n"),
                             ("forward", "pairs"), ("rolling", "skipped")]:
            changed = json.loads(json.dumps(self.data))
            changed[group][field] += 1
            with self.subTest(group=group), self.assertRaises(ValueError):
                r.summary(changed)

    def test_partial_identification(self):
        self.assertEqual(r.bounds(57, 3, 1, 1), [53, 59])
        self.assertEqual(r.bounds(0, 0, 0, 0), [0, 0])
        with self.assertRaises(ValueError):
            r.bounds(2, 1, -1, 0)

    def test_windows(self):
        results = r.windows(self.rows)
        self.assertEqual(len(results), 8)
        self.assertEqual(sum(t["direction"] == "crosses_zero" for t in results), 1)
        self.assertEqual((results[0]["raw"], results[0]["low"], results[0]["high"]),
                         (4991, -63535, 100142))
        self.assertEqual((results[1]["low"], results[1]["high"]), (327461, 520113))
        self.assertEqual([t["low"] for t in results if t["issuer"] == "Draganfly"],
                         [-2418920, 6950198, -12071824])
        self.assertEqual(r.windows(self.rows, date(2025, 3, 26)), [])
        self.assertEqual(len(r.windows(self.rows, date(2025, 3, 27))), 2)

    def test_touch_zero(self):
        row = dict(self.rows[0], cfo0="100", cfo1="105", paid0="5")
        self.assertEqual(r.windows([row])[0]["direction"], "touches_zero")

    def test_reject_invalid_input(self):
        for field, value in [("paid0", "-2"), ("paid1", ""), ("cfo1", "1.5"),
                             ("basis", "assume"), ("issuer", "Draganfly"), ("cik", "1"),
                             ("currency", "GBP"), ("scale", "0"), ("filed", "2024-01-01"),
                             ("end0", "2018-03-31"), ("url", "https://example.org")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                r.windows([dict(self.rows[0], **{field: value})])
        with self.assertRaises(ValueError):
            r.windows(self.rows + self.rows[:1])

    def test_as_of_report_omits_later_research(self):
        out = r.report(date(2025, 3, 27))
        self.assertNotIn("snapshot", out)
        self.assertEqual({w["issuer"] for w in out["interest_windows"]}, {"Draganfly"})
        self.assertIn("snapshot", r.report(None))

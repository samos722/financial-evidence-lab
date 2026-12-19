"""Tests for the two matched eligibility comparisons in the research brief."""
import csv
import json
import unittest

from ledger import coverage as c


class Coverage(unittest.TestCase):
    def setUp(self):
        self.exp = json.loads(c.SNAPSHOT.read_text(encoding="utf-8"))["experiment"]
        with c.OVERLAP.open(encoding="utf-8", newline="") as f:
            self.rows = list(csv.DictReader(f))

    def test_high_cutoff(self):
        out = c.compare(self.exp, self.rows)[0]
        self.assertEqual(out["eligible"], [488, 188])
        self.assertEqual(out["review_if_all_others_referred"], [155, 455])
        self.assertEqual(out["eligible_net"], -300)
        self.assertEqual(out["switched"], 302)
        self.assertEqual([out["exits"], out["entries"]], [301, 1])
        self.assertEqual(out["same_verdict_exits"], 289)

    def test_similar_totals_different_items(self):
        out = c.compare(self.exp, list(reversed(self.rows)))[1]
        self.assertEqual(out["eligible"], [544, 546])
        self.assertEqual(out["eligible_net"], 2)
        self.assertEqual(out["switched"], 44)
        self.assertEqual([out["exits"], out["entries"]], [21, 23])

    def test_decomposition_depends_on_external_cutoff(self):
        high, low = c.compare(self.exp, self.rows)
        self.assertEqual(high["switch_reasons"],
                         {"same_verdict": 289, "opposite": 1, "only_one_explicit": 12})
        self.assertEqual(low["switch_reasons"],
                         {"same_verdict": 2, "opposite": 0, "only_one_explicit": 42})
        for comparison in (high, low):
            self.assertEqual(sum(comparison["switch_reasons"].values()), comparison["switched"])

    def test_malformed_or_impossible_counts(self):
        for field, value in [("both", "188"), ("first_only", "-1"), ("second_only", "1.5"),
                             ("neither", "155"), ("cutoff", "65"),
                             ("same_verdict_entries", "2"), ("opposite_entries", "-1"),
                             ("opposite_exits", "13"), ("same_verdict_exits", "302"), ("first_prompt", "80")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.compare(self.exp, [dict(self.rows[0], **{field: value}), self.rows[1]])

    def test_missing_or_duplicate_comparison(self):
        for rows in [[], self.rows[:1], self.rows * 2, self.rows + [self.rows[0]]]:
            with self.assertRaises(ValueError):
                c.compare(self.exp, rows)

    def test_check_against_independent_aggregates(self):
        for key in ("only_one_at65", "same_verdict_lost_at95", "common_n"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.compare(dict(self.exp, **{key: self.exp[key] + 1}), self.rows)

"""Reconcile matched eligibility tables with the published study totals.

Run from the repository root with python -m ledger.coverage.
All inputs are aggregate counts. No answers, filings or network access needed.
"""
import csv
import json
from pathlib import Path

from .reproduce import SNAPSHOT, require

OVERLAP = Path(__file__).resolve().parents[1] / "examples" / "review_overlap.csv"
COMPARISONS = ((95, 80, 95), (95, 65, 65))
FIELDS = ("first_prompt", "second_prompt", "cutoff", "both", "first_only",
          "second_only", "neither", "same_verdict_exits",
          "same_verdict_entries", "opposite_exits", "opposite_entries")


def compare(experiment, rows):
    """Read each row as a 2x2 table on the same three-arm intersection."""
    n = experiment["common_n"]
    arms = experiment["arms"]
    matrix = experiment["external_counts"]
    require(arms == [95, 80, 65] and isinstance(n, int) and n > 0, "unexpected design")
    require(len(matrix) == len(arms) and all(len(row) == len(arms) for row in matrix),
            "expected a square threshold matrix")
    out = {}
    for row in rows:
        require(row.keys() == set(FIELDS) and all(isinstance(v, str) and v.isascii()
                and v.isdecimal() for v in row.values()), "expected nonnegative integer counts")
        first, second, cutoff, both, exits, entries, neither, same, gained, flip_out, flip_in = (
            int(row[k]) for k in FIELDS
        )
        key = first, second, cutoff
        require(key in COMPARISONS and key not in out, "unknown or repeated comparison")
        require(both + exits + entries + neither == n, "wrong paired denominator")
        require(same + flip_out <= exits and gained + flip_in <= entries,
                "explicit comparisons cannot exceed exits or entries")
        # An eligible response is necessarily explicit. If the other response
        # has neither the same nor the opposite explicit verdict, it is non-explicit.
        reasons = {
            "same_verdict": same + gained,
            "opposite": flip_out + flip_in,
            "only_one_explicit": exits + entries - same - gained - flip_out - flip_in,
        }
        eligible = [both + exits, both + entries]
        expected = [matrix[arms.index(p)][arms.index(cutoff)] for p in (first, second)]
        require(eligible == expected, "paired counts do not reconcile with the threshold matrix")
        if cutoff == 95:
            require(same == experiment["same_verdict_lost_at95"], "wrong unchanged-verdict total")
        if cutoff == 65:
            require(exits + entries == experiment["only_one_at65"], "wrong switch total")
        out[key] = {
            "prompt_pair": [first, second], "external_cutoff": cutoff, "n": n,
            "eligible": eligible, "eligible_pct": [round(100 * a / n, 1) for a in eligible],
            "review_if_all_others_referred": [n - a for a in eligible],
            "both": both, "neither": neither, "exits": exits, "entries": entries,
            "eligible_net": entries - exits, "switched": exits + entries,
            "same_verdict_exits": same, "switch_reasons": reasons,
        }
    require(len(out) == len(COMPARISONS), "missing comparison")
    return [out[k] for k in COMPARISONS]


if __name__ == "__main__":
    experiment = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["experiment"]
    with OVERLAP.open(encoding="utf-8", newline="") as stream:
        print(json.dumps(compare(experiment, csv.DictReader(stream)), indent=2))

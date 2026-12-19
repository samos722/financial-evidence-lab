"""Recompute published contrasts from aggregates and filing-specific interest windows.

This reader never loads model responses, network resources or the historical
replay data. Confidence intervals require issuer-level data and are not refit.
"""
import argparse
import csv
from datetime import date
from itertools import product
import json
from pathlib import Path
import re

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SNAPSHOT = EXAMPLES / "research_snapshot.json"
WINDOWS = EXAMPLES / "interest_windows.csv"
# Scope is deliberately limited to the six reviewed documents.
ISSUERS = {
    "ATS": ("1394832", "CAD", "3", "unknown", "ats:InterestPaid"),
    "Draganfly": ("1786286", "CAD", "0", "operating", "DPRO:InterestPaidInCash"),
    "A2Z": ("1866030", "USD", "3", "unknown", "AZ:InterestPaidDuringYear"),
}
FILINGS = {
    "0001628280-25-028246": ("ATS", "2025-05-29", "40-F", "ats-20250331.htm"),
    "0001394832-26-000015": ("ATS", "2026-05-28", "40-F", "ats-20260331.htm"),
    "0001641172-25-000949": ("Draganfly", "2025-03-27", "20-F", "form20-f.htm"),
    "0001493152-26-012377": ("Draganfly", "2026-03-24", "40-F", "ex99-2.htm"),
    "0001641172-25-001723": ("A2Z", "2025-03-31", "20-F", "form20-f.htm"),
    "0001493152-26-014416": ("A2Z", "2026-04-01", "20-F", "form20-f.htm"),
}


def require(ok, description):
    if not ok:
        raise ValueError(description)


def bounds(observed_net, strict_only_yes, loose_only_yes, missing_both):
    """Net = loose minus strict. Each count refers to a disjoint group."""
    counts = [strict_only_yes, loose_only_yes, missing_both]
    require(all(type(n) is int and n >= 0 for n in counts), "invalid missing counts")
    return [observed_net - strict_only_yes - missing_both,
            observed_net + loose_only_yes + missing_both]


def gap_pp(group):
    """Difference between the two observed next-period decline rates."""
    a, b = group["exposed"], group["control"]
    require(a > 0 and b > 0 and a + b == group["pairs"], "inconsistent comparison")
    m, n = group["exposed_down"], group["control_down"]
    require(0 <= m <= a and 0 <= n <= b, "invalid decline count")
    return 100 * (m / a - n / b)


def summary(data):
    e = data["experiment"]
    n = e["common_n"]
    missing = [e[k] for k in ("only_strict_yes", "only_loose_yes", "both_missing")]
    require(0 < n <= e["paired_n"] and e["paired_n"] + sum(missing) == e["all_n"],
            "inconsistent experiment denominators")
    require(e["arms"] == [95, 80, 65], "unexpected arm order")
    for i, row in enumerate(e["external_counts"]):
        require(0 <= row[0] <= row[1] <= row[2] <= e["explicit"][i] <= n,
                "inconsistent external thresholds")
        require(0 <= e["submitted"][i] <= e["explicit"][i], "invalid self-submission")
    paired_net = e["paired_enter"] - e["paired_exit"]
    require(e["paired_submitted"][1] - e["paired_submitted"][0] == paired_net,
            "paired net does not reconcile")
    b = data["banks"]
    require(b["opposite"] <= b["growth"] <= b["pairs"], "bank denominator")
    require(sum(b[k] for k in ("non_deposit", "equity", "missing", "equal", "unreconciled"))
            == b["opposite"], "bank reconciliation")
    for group in ("intake", "extension"):
        g = data[group]
        require(g["annual_pairs"] == g["scored"] + g["held"], "annual pairs")
    r = data["rolling"]
    require(r["pairs"] + r["skipped"] == r["eligible"] == data["forward"]["pairs"],
            "rolling denominator")
    q = data["dispatch"]
    require(q["received"] + q["manual"] + q["pending"] == q["distinct"],
            "questions do not reconcile")
    require(0 <= q["followup"] <= q["distinct"] and
            0 <= q["critical"] <= q["eligible"] <= q["scanned"], "invalid dispatch counts")
    bridge = data["bridge"]
    require(0 <= bridge["negative"] <= bridge["fcf"] <= bridge["eligible"]
            <= bridge["candidate"] <= bridge["years"], "bridge sample")
    net = e["submitted"][-1] - e["submitted"][0]
    return {
        "three_arm_n": n,
        "submission_net": net,
        "submission_change_pp": 100 * net / n,
        "explicit_change_pp": 100 * (e["explicit"][-1] - e["explicit"][0]) / n,
        "external95_drop": e["external_counts"][0][0] - e["external_counts"][1][0],
        "full_sample_net_bounds": bounds(paired_net, *missing),
        "forward_gap_pp": gap_pp(data["forward"]),
        "extension_gap_pp": gap_pp(data["extension"]),
        "brier_gain": r["brier_base"] - r["brier_plus"],
        "deposit_growth_but_share_down_pct": 100 * b["opposite"] / b["growth"],
        "questions": q["distinct"],
        "followup_questions_within_total": q["followup"],
        "received_pct": 100 * q["received"] / q["distinct"],
    }


def amount(raw):
    require(isinstance(raw, str) and re.fullmatch(r"-?(?:0|[1-9][0-9]{0,14})", raw),
            "amount must be an integer in the printed unit")
    return int(raw)


def windows(rows, as_of=None):
    """Analyze each adjacent pair at its source filing date, including comparatives."""
    out, seen = [], set()
    for r in rows:
        require(None not in r and all(r.values()), "incomplete row")
        filed = date.fromisoformat(r["filed"])
        name, accession = r["issuer"], r["accession"]
        meta = tuple(r[key] for key in ("cik", "currency", "scale", "basis", "paid_tag"))
        require(ISSUERS.get(name) == meta and accession in FILINGS, "unexpected scope")
        issuer, day, form, filename = FILINGS[accession]
        require((name, r["filed"], r["form"]) == (issuer, day, form), "wrong filing")
        target = f"https://www.sec.gov/Archives/edgar/data/{r['cik']}/{accession.replace('-', '')}/{filename}"
        require(r["url"] == target and re.fullmatch("[0-9a-f]{64}", r["source_sha256"]),
                "invalid SEC reference")
        if as_of and filed > as_of:
            continue
        a, b = (date.fromisoformat(r[t]) for t in ("end0", "end1"))
        require((b - a).days in (365, 366) and b <= filed, "invalid period")
        require((name, a, b) not in seen, "duplicate annual pair")
        seen.add((name, a, b))
        c0, i0, c1, i1 = (amount(r[k]) for k in ("cfo0", "paid0", "cfo1", "paid1"))
        require(i0 > 0 and i1 > 0, "positive interest amounts required")
        raw = c1 - c0
        # Linear in the two included portions. The extrema are at the corners.
        choices = [(i0, i1)] if r["basis"] == "operating" else product((0, i0), (0, i1))
        changes = [raw + new - old for old, new in choices]
        lo, hi = min(changes), max(changes)
        if lo == hi == 0:
            direction = "flat"
        elif lo < 0 < hi:
            direction = "crosses_zero"
        elif lo == 0 or hi == 0:
            direction = "touches_zero"
        else:
            direction = "up" if lo > 0 else "down"
        out.append(dict(issuer=name, filed=r["filed"], end0=r["end0"], end1=r["end1"],
                        currency=r["currency"], scale=int(r["scale"]), basis=r["basis"],
                        raw=raw, low=lo, high=hi, direction=direction, source=r["url"]))
    return out


def report(as_of):
    with WINDOWS.open(encoding="utf-8", newline="") as f:
        results = windows(csv.DictReader(f), as_of)
    data = {"interest_windows": results}
    if as_of is None:
        data["snapshot"] = summary(json.loads(SNAPSHOT.read_text(encoding="utf-8")))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat,
                        help="Show only interest windows filed through this date (YYYY-MM-DD).")
    print(json.dumps(report(parser.parse_args().as_of), indent=2, allow_nan=False))

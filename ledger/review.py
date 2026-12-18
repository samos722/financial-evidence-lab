"""Separate year-end acceptance tests from collection evidence."""

from .inputs import validate


def cutoff(row, docs, start, end):
    if row["acceptance"] == "unknown":
        return "terms"
    if row["acceptance"] == "no":
        return "outside"
    entries = [docs[k] for k in ["internal", "customer"] if k in docs]
    if any(x["amount"] != row["sales"] for x in entries) or len({x["occurred"] for x in entries}) > 1:
        return "conflict"
    if "customer" not in docs:
        return "missing"
    if docs["customer"]["occurred"] < start:
        return "prior"
    if docs["customer"]["occurred"] > end:
        return "late"
    return "supported"


def payment(row, docs, asof):
    if "bank" not in docs:
        return "overdue" if row["due"] < asof else "not_due"
    return "matched" if docs["bank"]["amount"] == row["sales"] else "difference"


def flags_for(old, new):
    flags = [k for k in ("receivables", "inventory") if new[k] * old["revenue"] > old[k] * new["revenue"]]
    if new["profit"] > old["profit"] and new["cfo"] < old["cfo"]:
        flags.append("divergence")
    return flags


def screen(d):
    old, new = d["prior"], d["current"]
    return {
        "prior": old,
        "current": new,
        "flags": flags_for(old, new),
        "gap": new["profit"] - new["cfo"],
        "sample": d["sample_sales"],
    }


def decision_queue(rows, total, stress, threshold):
    """Hold one item fixed. Bound the outcome over all choices of remaining items."""
    if not stress < threshold <= total:
        return []
    queue = []
    for r in rows:
        if not r["unresolved"] or not r["exposure"]:
            continue
        keep_min = stress + r["exposure"]
        defer_max = total - r["exposure"]
        label = ("neither", "keep", "defer", "both")[(keep_min >= threshold) + 2 * (defer_max < threshold)]
        queue.append(
            {
                "id": r["id"],
                "exposure": r["exposure"],
                "keep_min": keep_min,
                "defer_max": defer_max,
                "decides": label,
                "issue": r["cutoff"],
            }
        )
    return sorted(queue, key=lambda x: (-x["exposure"], x["id"]))


def review(d, asof):
    docs = validate(d, asof)
    rows = []
    for item in d["deals"]:
        evidence = docs[item["id"]]
        status = cutoff(item, evidence, d["start"], d["end"])
        cash = payment(item, evidence, asof)
        exposed = status not in {"outside", "supported"}
        amount = item["sales"] - item["cost"] if exposed else 0
        rows.append(
            dict(
                **item,
                cutoff=status,
                cash=cash,
                exposure=amount,
                unresolved=exposed,
                documents=list(evidence.values()),
                alone=d["base"] - amount,
            )
        )
    # With nonnegative margins the largest k maximize the reduction at size k.
    # This is one minimum-cardinality witness, not necessarily a unique set.
    threshold, total = d["floor"], d["base"]
    witness, running = [], total
    stress = total - sum(r["exposure"] for r in rows)
    if stress < threshold <= total:
        for r in sorted(rows, key=lambda r: (-r["exposure"], r["id"])):
            running -= r["exposure"]
            witness.append(r["id"])
            if running < threshold:
                break
    brief = {k: d[k] for k in ["name", "unit", "start", "end", "available", "base", "floor"]}
    return dict(
        **brief,
        asof=asof,
        screen=screen(d),
        rows=rows,
        stress=stress,
        witness=witness,
        queue=decision_queue(rows, total, stress, threshold),
    )

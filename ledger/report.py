"""Build an offline evidence snapshot. Include only observations available by the cutoff."""

import json
from pathlib import Path

from .cash import series
from .inputs import check, day, read
from .replay import replay
from .review import review

ROOT = Path(__file__).resolve().parents[1]


def build(out, asof, case=None, retail_only=False, replay_only=False, with_followup=False):
    check(sum([case is not None, retail_only, replay_only]) <= 1, "交易文件与两个独立模式互斥")
    check(not (with_followup and (retail_only or case is not None)), "此模式无历史复核")
    pairs = [] if replay_only else series(ROOT / "examples" / "retail.csv", asof)
    order = None
    history = []
    if not (retail_only or replay_only):
        doc = read(case or ROOT / "examples" / "orders.json")
        if case is None and day(asof) < day(doc["available"]):
            replay_only = not pairs
        else:
            order = review(doc, asof)
        # Only expose earlier snapshots in a teaching demo, never embed later evidence.
        if order and case is None:
            for t in ["2026-01-05", "2026-01-15", "2026-01-31"]:
                if t < asof:
                    history.append(review(doc, t))
    payload = {
        "version": 2,
        "asof": asof,
        "synthetic": case is None and order is not None,
        "order": order,
        "history": history,
        "retail": pairs,
        "replay": replay(asof, with_followup) if case is None and not retail_only else None,
        "replay_only": replay_only,
    }
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    web = ROOT / "web"
    page = (web / "layout.html").read_text(encoding="utf8")
    for slot, name in [
        ("STYLE", "style.css"),
        ("COMMON", "common.js"),
        ("CODE", "ui.js"),
        ("EXAMPLES", "examples.html"),
        ("PANEL", "replay.html"),
        ("PANELCSS", "replay.css"),
        ("PANELJS", "replay.js"),
    ]:
        skip = replay_only and slot in {"CODE", "EXAMPLES"}
        page = page.replace("@@" + slot + "@@", "" if skip else (web / name).read_text(encoding="utf8"))
    page = page.replace("@@INPUT@@", data.replace("<", r"\u003c"))
    out.mkdir(parents=True, exist_ok=False)
    for filename, body in [("analysis.json", data), ("index.html", page)]:
        with (out / filename).open("x", encoding="utf8", newline="\n") as f:
            f.write(body + "\n")
    return payload

"""Build an offline evidence snapshot. Include only observations available by the cutoff."""

import json
from pathlib import Path

from .cash import series
from .inputs import check, read
from .review import review

ROOT = Path(__file__).resolve().parents[1]


def build(out, asof, case=None, retail_only=False):
    check(not (case and retail_only), "不能同时选择交易文件和仅年报")
    pairs = series(ROOT / "examples" / "retail.csv", asof)
    order = None
    history = []
    if not retail_only:
        doc = read(case or ROOT / "examples" / "orders.json")
        order = review(doc, asof)
        # Only expose earlier snapshots in a teaching demo, never embed later evidence.
        if case is None:
            for t in ["2026-01-05", "2026-01-15", "2026-01-31"]:
                if t < asof:
                    history.append(review(doc, t))
    payload = {
        "version": 1,
        "asof": asof,
        "synthetic": case is None and not retail_only,
        "order": order,
        "history": history,
        "retail": pairs,
    }
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    web = ROOT / "web"
    page = (web / "layout.html").read_text(encoding="utf8")
    for slot, name in [("STYLE", "style.css"), ("CODE", "ui.js")]:
        page = page.replace("@@" + slot + "@@", (web / name).read_text(encoding="utf8"))
    page = page.replace("@@INPUT@@", data.replace("<", r"\u003c"))
    out.mkdir(parents=True, exist_ok=False)
    for filename, body in [("analysis.json", data), ("index.html", page)]:
        with (out / filename).open("x", encoding="utf8", newline="\n") as f:
            f.write(body + "\n")
    return payload

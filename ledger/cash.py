"""Annual CFO less reported capital spending. All values in thousands of USD."""

import csv
import itertools
import re
from collections import defaultdict
from datetime import timedelta

from .inputs import check, day, number

COLUMNS = [
    "company",
    "fy",
    "start",
    "end",
    "filed",
    "weeks",
    "cfo",
    "capex",
    "inventory",
    "payable",
    "combined",
    "page",
    "url",
]
# Identity checks on the five public filing links, not firm-specific adjustments.
CIKS = {"BJs": 1531152, "Costco": 909832, "Dillards": 28917, "DollarGeneral": 29534, "Nordstrom": 72333}
LINK = r"https://www\.sec\.gov/Archives/edgar/data/[0-9]+/[0-9]{18}/[a-zA-Z0-9_.-]+\.htm"


def validate(raw):
    check(set(raw) == set(COLUMNS) and all(raw.values()), "年表列数或内容不完整")
    r = dict(raw)
    for k in ["fy", "weeks", "cfo", "capex", "inventory", "payable", "combined"]:
        check(re.fullmatch("-?[0-9]+", r[k]), "需要整数")
        r[k] = number(int(r[k]))
    check(r["capex"] >= 0 and r["combined"] in (0, 1), "购建支出或合并标记无效")
    check(
        r["weeks"] in [52, 53] and (day(r["end"]) - day(r["start"])).days + 1 == r["weeks"] * 7,
        "周数与日期不符",
    )
    check(
        day(r["end"]) <= day(r["filed"]) and r["fy"] in [day(r["end"]).year - 1, day(r["end"]).year],
        "财年或披露日错误",
    )
    check(re.fullmatch(LINK, r["url"]), "需要 SEC 原始申报链接")
    return r


def pair(old, now):
    check(old["combined"] == now["combined"], "应付范围不一致")
    check(
        old["fy"] + 1 == now["fy"] and day(old["end"]) + timedelta(days=1) == day(now["start"]),
        "非连续财年或重复申报",
    )
    change = now["cfo"] - old["cfo"] + old["capex"] - now["capex"]
    parts = [now["inventory"] - old["inventory"], now["payable"] - old["payable"], old["capex"] - now["capex"]]
    values = [change - sum(x for i, x in enumerate(parts) if mask & (1 << i)) for mask in range(8)]
    flips = [m for m, v in enumerate(values) if v * change < 0]
    weekly = (now["cfo"] - now["capex"]) * old["weeks"] - (old["cfo"] - old["capex"]) * now["weeks"]
    return {
        "old": old,
        "now": now,
        "parts": parts,
        "values": values,
        "flips": flips,
        "weekly_flip": weekly * change < 0,
        "scope_note": (
            "留意加拿大业务退出导致的合并范围变化。"
            if now["company"] == "Nordstrom" and now["fy"] >= 2023
            else ""
        ),
        "minimum": min((m.bit_count() for m in flips), default=None),
    }


def series(path, asof):
    groups = defaultdict(list)
    links = set()
    day(asof)
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        check(reader.fieldnames == COLUMNS, "年度字段与模板不符")
        for raw in reader:
            row = validate(raw)
            if row["filed"] <= asof:
                cik = int(row["url"].split("/")[6])
                who = row["company"]
                check(CIKS.get(who) == cik, "SEC 申报主体与名称不一致")
                check(row["url"] not in links, "申报重复")
                links.add(row["url"])
                groups[row["company"]].append(row)
    out = []
    for group in groups.values():
        group.sort(key=lambda r: r["fy"])
        for a, b in itertools.pairwise(group):
            out.append(pair(a, b))
    return out

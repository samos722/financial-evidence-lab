"""Use only original filing columns. A separate dated ledger holds subsequent records."""

import csv
import json
import re
from datetime import timedelta
from hashlib import sha256
from io import StringIO
from pathlib import Path

from .inputs import FACTS, check, day
from .review import flags_for

SAMPLES = Path(__file__).resolve().parents[1] / "examples"
ANNUAL = SAMPLES / "first_reports.csv"
EVENTS = SAMPLES / "followup.json"
ANNUAL_SHA = "3a5b7f74cd71e3d4b42154266bceb17f60348c2bc2ed556c7528e9d2ac3a8918"
EVENTS_SHA = "82e43b8fdd9d4b282570e06203d6e23ab4588d2e4c0c846d13d703b9f70be980"
ISSUERS = {
    "SMCI": (1375365, "Super Micro Computer", "硬件"),
    "NTAP": (1002047, "NetApp", "硬件"),
    "WDC": (106040, "Western Digital", "硬件"),
    "UAA": (1336917, "Under Armour", "运动服饰与鞋类"),
    "SKX": (1065837, "Skechers", "运动服饰与鞋类"),
    "COLM": (1050797, "Columbia Sportswear", "运动服饰与鞋类"),
}


def snapshot(path, digest):
    # This is a published, fixed fixture. New samples require fresh provenance review.
    text = path.read_text(encoding="utf8")
    check(sha256(text.encode()).hexdigest() == digest, "已核资料发生变化，请对照首报及披露日复验")
    return text


def filings(annual):
    data = {}
    for row in csv.DictReader(StringIO(snapshot(annual, ANNUAL_SHA))):
        ticker, fy = row.pop("company"), int(row.pop("fy"))
        check(ticker in ISSUERS and (ticker, fy) not in data, "发行人未知或重复")
        cik = ISSUERS[ticker][0]
        stem = f"https://www.sec.gov/Archives/edgar/data/{cik}/"
        check(
            row["url"].startswith(stem)
            and re.fullmatch(r"[0-9]{18}/[a-zA-Z0-9_-]+\.htm", row["url"][len(stem) :]),
            "申报编号或发行人不符",
        )
        start, end, filed = map(day, [row["start"], row["end"], row["filed"]])
        check(
            end.year == fy and end <= filed and (end - start).days + 1 in (364, 365, 366, 371), "年度期间不符"
        )
        row["days"] = (end - start).days + 1
        for field in FACTS.split():
            row[field] = int(row[field])
        check(row["revenue"] > 0 and min(row["receivables"], row["inventory"]) >= 0, "资产或收入不符")
        data[ticker, fy] = row
    check(set(data) == {(k, fy) for k in ISSUERS for fy in range(2014, 2017)}, "原报资料不完整")
    return data


def compare(data, asof):
    rows = []
    for fy in [2015, 2016]:
        for ticker, (_, name, group) in ISSUERS.items():
            a, b = data[ticker, fy - 1], data[ticker, fy]
            check(
                day(a["end"]) + timedelta(days=1) == day(b["start"]) and a["filed"] < b["filed"], "期间不连续"
            )
            if b["filed"] > asof:
                continue
            # Displayed percentage points are rounded; the decision uses exact cross-products.
            change = {
                k: round(100 * (b[k] * a["revenue"] - a[k] * b["revenue"]) / (a["revenue"] * b["revenue"]), 4)
                for k in ["receivables", "inventory"]
            }
            rows.append(
                {
                    "company": ticker,
                    "fy": fy,
                    "name": name,
                    "group": group,
                    "prior": a,
                    "current": b,
                    "flags": flags_for(a, b),
                    "change": change,
                    "context": context(ticker, fy),
                    "question": question(ticker, fy),
                }
            )
    return rows


def context(ticker, fy):
    # Notes drawn exclusively from the current original filing; never used in flag computation.
    if fy == 2016:
        return {
            "WDC": "年报解释周转天数上升时提到，期末余额包括 SanDisk，收入和销售成本只包含收购后部分。",
            "NTAP": "本年收购 SolidFire，年度也多一周。",
            "UAA": "管理层提到鞋类增长与海外扩展。",
            "SMCI": "原报收入政策提到部分订单有客户验收要求。",
        }.get(ticker, "")
    return ""


def question(ticker, fy):
    if fy != 2016:
        return ""
    return {
        "WDC": "应先索取同范围的期初、期末及期间数。",
        "NTAP": "先核实新并入的应收与收入范围，再查客户账期。",
        "UAA": "核对原定交期、改期记录和实际出库日，区分新增订单与跨季移动。",
        "SMCI": "核对订单条款、客户实际验收日期和入账日期。",
    }.get(ticker, "")


def replay(asof, with_followup=False, *, annual=ANNUAL, events=EVENTS):
    day(asof)
    rows = compare(filings(annual), asof)
    outcomes = []
    if with_followup:
        for event in json.loads(snapshot(events, EVENTS_SHA)):
            if day(event["date"]) <= day(asof):
                check(
                    event["company"] in ISSUERS and event["url"].startswith("https://www.sec.gov/"), "来源错误"
                )
                outcomes.append(event)
    return {"comparisons": rows, "events": outcomes}

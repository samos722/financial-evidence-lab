"""Strict input contracts. Dates are calendar days, amounts are integer units."""

import json
import re
from datetime import date

LIMIT = 10**12
FACTS = "revenue receivables inventory profit cfo"
CASE = "name unit start end available base floor prior current sample_sales deals evidence"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def day(s):
    check(isinstance(s, str) and date.fromisoformat(s).isoformat() == s, "需要 YYYY-MM-DD 日期")
    return date.fromisoformat(s)


def number(n, low=-LIMIT):
    check(type(n) is int and low <= n <= LIMIT, "金额超出范围或非整数")
    return n


def keys(value, spec):
    check(type(value) is dict and set(value) == set(spec.split()), "字段应恰为 " + spec)


def identifier(s):
    check(
        isinstance(s, str) and re.fullmatch("[A-Z0-9][A-Z0-9_-]{0,35}", s),
        "编号仅限大写字母、数字、短横和下划线",
    )
    return s


def read(path):
    def unique(pairs):
        data = dict(pairs)
        check(len(data) == len(pairs), "重复 JSON 字段")
        return data

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def validate(d, asof):
    keys(d, CASE)
    check(day(d["start"]) < day(d["end"]) <= day(d["available"]) <= day(asof), "尚无完整报表或期间有误")
    for s in [d["name"], d["unit"]]:
        check(isinstance(s, str) and s.strip() and len(s) <= 80, "需要名称与单位")
    for n in ["base", "floor", "sample_sales"]:
        number(d[n])
    for facts in (d["prior"], d["current"]):
        keys(facts, FACTS)
        number(facts["revenue"], 1)
        for k in ["receivables", "inventory"]:
            number(facts[k], 0)
        number(facts["profit"])
        number(facts["cfo"])
    check(type(d["deals"]) is list and d["deals"] and type(d["evidence"]) is list, "需要非空样本与证据列表")
    deals = {}
    for row in d["deals"]:
        keys(row, "id booked sales cost acceptance due")
        code = identifier(row["id"])
        check(code not in deals, "交易编号重复")
        check(day(d["start"]) <= day(row["booked"]) <= day(d["end"]), "样本入账时间越界")
        check(day(row["due"]) >= day(row["booked"]), "本例只处理非预付条款")
        check(row["acceptance"] in ["yes", "no", "unknown"], "需明确实质验收条件或标为 unknown")
        check(number(row["sales"], 1) >= number(row["cost"], 0), "仅支持非负毛利的独立订单")
        deals[code] = {}
    check(
        sum(r["sales"] for r in d["deals"]) == d["sample_sales"] <= d["current"]["revenue"], "抽样销售额未勾稽"
    )
    refs = set()
    for doc in d["evidence"]:
        keys(doc, "ref deal source occurred known amount")
        check(day(doc["occurred"]) <= day(doc["known"]), "单据可得日早于事实发生日")
        if doc["known"] > asof:
            continue
        ref = identifier(doc["ref"])
        code, source = identifier(doc["deal"]), doc["source"]
        check(ref not in refs and code in deals, "单据重复或找不到交易")
        check(
            source in ["internal", "customer", "bank"] and source not in deals[code],
            "来源无效或多份同源证据需人工核对",
        )
        number(doc["amount"], 1)
        refs.add(ref)
        deals[code][source] = doc
    return deals

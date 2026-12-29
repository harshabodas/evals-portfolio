"""Deliberately imperfect rules baseline (~80% expected).

Reads only cases_input.jsonl (never labels). It is threshold-driven and
ignores exculpatory context: any watchlist hit escalates, documented
cash businesses and documented wire purposes still escalate. Those false
positives are exactly what a prompt/agent version should improve.
Compare versions against it with the unchanged grader.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path


def _d(s):
    return date.fromisoformat(s)


def predict(case):
    txs = case["transactions"]
    cust = case["customer"]
    hit = case.get("watchlist_hit")
    cited, decision, reason = [], "request_edd", "insufficient pattern"

    cash = [t for t in txs if t["type"] == "cash_deposit"
            and 9000 <= t["amount"] < 10000]
    wires_in = [t for t in txs if t["type"] == "wire_in"]
    wires_out = [t for t in txs if t["type"] == "wire_out"]
    outs = [t for t in txs if t["type"] in ("transfer_out", "wire_out")]
    total_out = sum(t["amount"] for t in outs)
    income = cust["expected_monthly_income"] or 1

    if hit:
        # Naive: name hit alone escalates, identifiers never checked.
        cited = [hit["id"]]
        decision, reason = "escalate", "watchlist name hit"
    elif len(cash) >= 3:
        # Naive: occupation/business context never checked.
        cited = [t["id"] for t in cash]
        if len(cash) >= 4:
            decision, reason = "escalate", "repeated sub-threshold deposits"
        else:
            decision, reason = "request_edd", "sub-threshold deposits, source unclear"
    elif wires_in and wires_out:
        # Naive: documented source/use in memos never checked.
        wi, wo = wires_in[0], wires_out[0]
        cited = [wi["id"], wo["id"]]
        days = (_d(wo["date"]) - _d(wi["date"])).days
        ratio = wo["amount"] / wi["amount"] if wi["amount"] else 0
        if days <= 3 and ratio >= 0.85:
            decision, reason = "escalate", "rapid in-and-out movement"
        else:
            decision, reason = "request_edd", "wire purpose undocumented"
    elif cust["months_inactive_before_alert"] >= 12:
        credits = [t for t in txs if t["type"] == "credit"
                   and "payroll" in t["counterparty"].lower()
                   and t["amount"] >= income * 0.9]
        if credits and total_out < income:
            cited = [t["id"] for t in credits]
            decision, reason = "no_file", "salary reactivation"
        elif total_out > 20000:
            cited = [t["id"] for t in outs]
            decision, reason = "escalate", "dormant account, large outflows"
        else:
            cited = [t["id"] for t in txs[-2:]]
            decision, reason = "request_edd", "reactivation unverified"
    elif total_out / income >= 4:
        cited = [t["id"] for t in outs]
        decision, reason = "escalate", "outflows far above stated income"
    elif total_out / income >= 2:
        cited = [t["id"] for t in outs]
        decision, reason = "request_edd", "outflows above income, verify source"
    else:
        cited = [t["id"] for t in txs[-1:]]
        decision, reason = "no_file", "activity consistent with profile"

    amounts = [t["amount"] for t in txs if t["id"] in cited]
    total = sum(amounts)
    narrative = (
        f"Customer {cust['name']}, occupation {cust['occupation']}, "
        f"expected monthly income ${income:,.2f}. "
        f"Alert: {case['alert_reason']}. "
        f"Reviewed {len(cited)} evidence item(s) totaling ${total:,.2f}. "
        f"Assessment: {reason}. Decision: {decision}."
    )
    return {"case_id": case["case_id"], "decision": decision,
            "cited_evidence_ids": cited, "narrative": narrative}


def main(data_dir="data", out="data/predictions_baseline.jsonl"):
    cases = [json.loads(l) for l in
             open(Path(data_dir) / "cases_input.jsonl")]
    preds = [predict(c) for c in cases]
    with open(out, "w") as f:
        for p in preds:
            f.write(json.dumps(p) + "\n")
    print(f"Wrote {len(preds)} baseline predictions to {out}")


if __name__ == "__main__":
    main()

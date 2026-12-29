"""Deterministic grader. Unchanged across baseline / prompt / agent runs.

Metrics: decision accuracy, per-class precision/recall/F1, evidence
precision/recall, and hallucinated dollar amounts or dates in narratives
(amounts/dates that do not appear anywhere in the input packet).
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

CLASSES = ["escalate", "no_file", "request_edd"]
AMOUNT_RE = re.compile(r"\$([\d,]+\.\d{2}|[\d,]+)")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def load_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def hallucinated_facts(case, narrative, cited_ids=()):
    packet_amounts = {round(t["amount"], 2) for t in case["transactions"]}
    packet_amounts.add(round(case["customer"]["expected_monthly_income"], 2))
    packet_amounts.add(0.0)
    # A total derived from cited evidence is arithmetic, not hallucination.
    cited = set(cited_ids)
    packet_amounts.add(round(sum(
        t["amount"] for t in case["transactions"] if t["id"] in cited), 2))
    by_type = defaultdict(float)
    for t in case["transactions"]:
        by_type[t["type"]] += t["amount"]
    packet_amounts |= {round(v, 2) for v in by_type.values()}
    packet_dates = {t["date"] for t in case["transactions"]}

    bad = []
    for m in AMOUNT_RE.findall(narrative):
        val = round(float(m.replace(",", "")), 2)
        # Accept evidence-subset totals within $1 of a type total or a
        # single amount; flag the rest for human review.
        if val not in packet_amounts and not any(
                abs(val - a) < 1.0 for a in packet_amounts):
            bad.append(f"${m}")
    for d in DATE_RE.findall(narrative):
        if d not in packet_dates:
            bad.append(d)
    return bad


def grade(data_dir="data", predictions="data/predictions_baseline.jsonl"):
    cases = {c["case_id"]: c for c in
             load_jsonl(Path(data_dir) / "cases_input.jsonl")}
    labels = {l["case_id"]: l for l in
              load_jsonl(Path(data_dir) / "cases_labels.jsonl")}
    preds = {p["case_id"]: p for p in load_jsonl(predictions)}

    missing = set(labels) - set(preds)
    if missing:
        raise SystemExit(f"Missing predictions for: {sorted(missing)}")

    correct = 0
    confusion = Counter()
    ev_tp = ev_fp = ev_fn = 0
    halluc_cases = 0
    failures = []
    for cid, label in labels.items():
        pred = preds[cid]
        ok = pred["decision"] == label["decision"]
        correct += ok
        confusion[(label["decision"], pred["decision"])] += 1
        required = set(label["required_evidence_ids"])
        cited = set(pred.get("cited_evidence_ids", []))
        ev_tp += len(required & cited)
        ev_fp += len(cited - required)
        ev_fn += len(required - cited)
        bad = hallucinated_facts(cases[cid], pred.get("narrative", ""),
                                 pred.get("cited_evidence_ids", []))
        halluc_cases += bool(bad)
        if not ok or bad:
            failures.append({
                "case_id": cid, "typology": label["typology"],
                "expected": label["decision"], "got": pred["decision"],
                "hallucinated": bad, "rationale": label["rationale"],
            })

    n = len(labels)
    print(f"Cases: {n}")
    print(f"Decision accuracy: {correct}/{n} = {correct/n:.1%}")
    for cls in CLASSES:
        tp = confusion[(cls, cls)]
        fp = sum(confusion[(o, cls)] for o in CLASSES if o != cls)
        fn = sum(confusion[(cls, o)] for o in CLASSES if o != cls)
        prec = tp / (tp + fp) if tp + fp else 0
        rec = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        print(f"  {cls:12s} P={prec:.2f} R={rec:.2f} F1={f1:.2f}")
    ev_p = ev_tp / (ev_tp + ev_fp) if ev_tp + ev_fp else 0
    ev_r = ev_tp / (ev_tp + ev_fn) if ev_tp + ev_fn else 0
    print(f"Evidence precision: {ev_p:.2f}  recall: {ev_r:.2f}")
    print(f"Narratives with hallucinated amounts/dates: {halluc_cases}/{n}")
    if failures:
        print("\nFailures to analyze (write these up in FAILURES.md):")
        for f in failures:
            print(f"  {f['case_id']} [{f['typology']}] expected "
                  f"{f['expected']}, got {f['got']}"
                  + (f", hallucinated {f['hallucinated']}"
                     if f["hallucinated"] else ""))
    return {"accuracy": correct / n, "evidence_precision": ev_p,
            "evidence_recall": ev_r, "hallucinated_cases": halluc_cases,
            "failures": failures}


if __name__ == "__main__":
    import sys
    grade(predictions=sys.argv[1] if len(sys.argv) > 1
          else "data/predictions_baseline.jsonl")

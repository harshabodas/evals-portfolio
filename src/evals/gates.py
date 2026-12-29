"""Release-gate policies for model/prompt upgrades.

Each policy takes per-item outcomes for the OLD and NEW system across
repeated runs and returns a decision: ship, block, or ship_with_review
(ship, but route flagged items to a human). Policies are compared on
three outcomes measured against ground truth:

- escapes:      critical items the new system gets wrong that the gate
                let through without review
- false blocks: upgrades blocked (or items flagged) that would have
                been fine
- review cost:  items a human must look at

Severity of an error (true label -> predicted label):
- critical: escalate -> no_file   (missed true alert: an escape)
- major:    escalate -> request_edd, no_file -> escalate
- minor:    everything else wrong
"""
from __future__ import annotations

SEVERITY = {
    ("escalate", "no_file"): "critical",
    ("escalate", "request_edd"): "major",
    ("no_file", "escalate"): "major",
}


def severity(true_label, pred_label):
    if true_label == pred_label:
        return "none"
    return SEVERITY.get((true_label, pred_label), "minor")


def _accuracy(labels, preds_by_run):
    """Mean accuracy across runs. preds_by_run: list of {case_id: decision}."""
    if not preds_by_run:
        return 0.0
    total = 0.0
    for run in preds_by_run:
        total += sum(run[c] == labels[c] for c in labels) / len(labels)
    return total / len(preds_by_run)


def _item_error_rate(labels, preds_by_run, case_id):
    return sum(run[case_id] != labels[case_id]
               for run in preds_by_run) / len(preds_by_run)


def _critical_escapes(labels, preds_by_run, reviewed=()):
    """Items where the new system critically errs in a majority of runs
    and the item is not routed to review."""
    reviewed = set(reviewed)
    out = []
    for cid, true in labels.items():
        if cid in reviewed:
            continue
        crit = sum(severity(true, run[cid]) == "critical"
                   for run in preds_by_run)
        if crit > len(preds_by_run) / 2:
            out.append(cid)
    return out


def aggregate_gate(labels, old_runs, new_runs, tolerance=0.01):
    """Ship if new mean accuracy is within `tolerance` of old."""
    drop = _accuracy(labels, old_runs) - _accuracy(labels, new_runs)
    decision = "ship" if drop <= tolerance else "block"
    return {"policy": "aggregate", "decision": decision,
            "review_items": [],
            "escapes": _critical_escapes(labels, new_runs)
            if decision == "ship" else [],
            "accuracy_drop": round(drop, 4)}


def severity_gate(labels, old_runs, new_runs, tolerance=0.02):
    """Ship only if no new critical escapes appear and accuracy holds.
    Critical-escape items are routed to review instead of blocking the
    whole upgrade, unless they exceed 5% of the suite."""
    new_esc = set(_critical_escapes(labels, new_runs))
    old_esc = set(_critical_escapes(labels, old_runs))
    fresh = sorted(new_esc - old_esc)
    drop = _accuracy(labels, old_runs) - _accuracy(labels, new_runs)
    if drop > tolerance or len(fresh) > 0.05 * len(labels):
        return {"policy": "severity", "decision": "block",
                "review_items": fresh, "escapes": [],
                "accuracy_drop": round(drop, 4)}
    decision = "ship_with_review" if fresh else "ship"
    return {"policy": "severity", "decision": decision,
            "review_items": fresh,
            "escapes": _critical_escapes(labels, new_runs, reviewed=fresh),
            "accuracy_drop": round(drop, 4)}


def item_level_gate(labels, old_runs, new_runs, tolerance=0.02,
                    regress_threshold=0.5):
    """Noise-aware: an item is 'reliably regressed' if its error rate
    rises by at least `regress_threshold` across repeats (so one-off
    flips from sampling noise do not count). Regressions route to
    review; block only if they exceed 10% of the suite or accuracy
    collapses."""
    regressed = []
    for cid in labels:
        delta = (_item_error_rate(labels, new_runs, cid)
                 - _item_error_rate(labels, old_runs, cid))
        if delta >= regress_threshold:
            regressed.append(cid)
    drop = _accuracy(labels, old_runs) - _accuracy(labels, new_runs)
    if drop > tolerance or len(regressed) > 0.10 * len(labels):
        return {"policy": "item_level", "decision": "block",
                "review_items": sorted(regressed), "escapes": [],
                "accuracy_drop": round(drop, 4)}
    decision = "ship_with_review" if regressed else "ship"
    return {"policy": "item_level", "decision": decision,
            "review_items": sorted(regressed),
            "escapes": _critical_escapes(labels, new_runs,
                                         reviewed=regressed),
            "accuracy_drop": round(drop, 4)}


POLICIES = {"aggregate": aggregate_gate, "severity": severity_gate,
            "item_level": item_level_gate}


def compare_policies(labels, old_runs, new_runs):
    """Run all three policies on the same upgrade; one row each."""
    rows = []
    for name, fn in POLICIES.items():
        r = fn(labels, old_runs, new_runs)
        r["review_cost"] = len(r["review_items"])
        r["escape_count"] = len(r["escapes"])
        rows.append(r)
    return rows

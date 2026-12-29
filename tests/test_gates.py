import sys; sys.path.insert(0,"src/evals"); sys.path.insert(0,"src")
"""Gate-policy tests: the paper's core claim in miniature.

Scenario: an upgrade that improves aggregate accuracy by fixing many
minor errors, but introduces critical escapes (missed true alerts).
Aggregate gate ships it blind; severity and item-level gates catch it.
"""
import gates

LABELS = {f"C{i}": "escalate" for i in range(25)}
LABELS.update({f"N{i}": "no_file" for i in range(25)})


def run(preds):
    return [dict(preds) for _ in range(3)]  # 3 identical repeats


def test_aggregate_ships_what_severity_catches():
    # Old: misses 4 no_file cases (over-escalates), no critical escapes.
    old = {c: ("escalate" if c.startswith("N") and int(c[1:]) < 4
               else LABELS[c]) for c in LABELS}
    # New: fixes all 4, but critically misses 2 true alerts.
    new = {c: ("no_file" if c in ("C0", "C1") else LABELS[c])
           for c in LABELS}
    rows = {r["policy"]: r
            for r in gates.compare_policies(LABELS, run(old), run(new))}
    assert rows["aggregate"]["decision"] == "ship"
    assert rows["aggregate"]["escape_count"] == 2
    assert rows["severity"]["decision"] == "ship_with_review"
    assert rows["severity"]["escape_count"] == 0
    assert rows["severity"]["review_cost"] == 2
    assert rows["item_level"]["escape_count"] == 0
    assert set(rows["item_level"]["review_items"]) == {"C0", "C1"}


def test_noise_flip_is_not_a_regression():
    old = dict(LABELS)
    new_runs = [dict(LABELS) for _ in range(3)]
    new_runs[0]["C0"] = "no_file"  # one-off flip in 1 of 3 runs
    r = gates.item_level_gate(LABELS, run(old), new_runs)
    assert r["decision"] == "ship"
    assert r["review_items"] == []


def test_bad_upgrade_blocks_everywhere():
    old = dict(LABELS)
    new = {c: "no_file" for c in LABELS}
    for r in gates.compare_policies(LABELS, run(old), run(new)):
        assert r["decision"] == "block", r


def test_severity_classes():
    assert gates.severity("escalate", "no_file") == "critical"
    assert gates.severity("escalate", "request_edd") == "major"
    assert gates.severity("no_file", "no_file") == "none"

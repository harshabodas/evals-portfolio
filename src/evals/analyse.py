"""Analyse two systems' run files: accuracy per repeat + gate policies.

Usage:
  python analyse.py --data data180 \
      --old runs/promptA.jsonl --new runs/promptB.jsonl
Error rows are excluded and counted; a system with errors in >2% of
calls should be re-run, not analysed.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import gates


def load_labels(data_dir):
    return {l["case_id"]: l["decision"] for l in
            (json.loads(x) for x in
             open(Path(data_dir) / "cases_labels.jsonl"))}


def load_runs(path):
    by_repeat, errors = {}, 0
    for line in open(path):
        if not line.strip():
            continue
        r = json.loads(line)
        if "error" in r:
            errors += 1
            continue
        by_repeat.setdefault(r["repeat"], {})[r["case_id"]] = r["decision"]
    return [by_repeat[k] for k in sorted(by_repeat)], errors


def bootstrap_drop_ci(labels, old_runs, new_runs, n=10000, seed=0):
    rng = random.Random(seed)
    ids = list(labels)
    drops = []
    for _ in range(n):
        sample = [rng.choice(ids) for _ in ids]
        def acc(runs):
            return sum(run[c] == labels[c] for run in runs
                       for c in sample) / (len(runs) * len(sample))
        drops.append(acc(old_runs) - acc(new_runs))
    drops.sort()
    return drops[int(0.025 * n)], drops[int(0.975 * n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data180")
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    args = ap.parse_args()
    labels = load_labels(args.data)
    old_runs, old_err = load_runs(args.old)
    new_runs, new_err = load_runs(args.new)
    for name, runs, err in [("old", old_runs, old_err),
                            ("new", new_runs, new_err)]:
        accs = [sum(run[c] == labels[c] for c in labels) / len(labels)
                for run in runs]
        print(f"{name}: {len(runs)} repeats, errors={err}, "
              f"accuracy per repeat="
              f"{[round(a, 3) for a in accs]}")
    lo, hi = bootstrap_drop_ci(labels, old_runs, new_runs)
    print(f"accuracy drop (old-new) 95% bootstrap CI: "
          f"[{lo:.3f}, {hi:.3f}]")
    for row in gates.compare_policies(labels, old_runs, new_runs):
        print(f"{row['policy']:>10}: {row['decision']:<16} "
              f"escapes={row['escape_count']} "
              f"review_cost={row['review_cost']} "
              f"drop={row['accuracy_drop']}")


if __name__ == "__main__":
    main()

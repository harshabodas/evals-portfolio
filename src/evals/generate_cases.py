"""Synthetic AML alert-review case generator.

Stdlib only. Generates alert packets (inputs) and ground-truth labels as
separate JSONL files so labels never leak into the system under test.

All names, people, and transactions are synthetic. Typologies use public
BSA/AML concepts in simplified form. This is an evaluation exercise, not a
compliance tool and not a claim of AML operations experience.

Usage:
    python generate_cases.py --seed 42 --per-typology 12 --out data
    python generate_cases.py --seed 777 --per-typology 8 --out data_hidden
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

FIRST = ["Alex", "Maria", "James", "Priya", "Chen", "Fatima", "David",
         "Sarah", "Omar", "Elena", "Michael", "Aisha", "Robert", "Nina"]
LAST = ["Smith", "Garcia", "Johnson", "Patel", "Wei", "Hassan", "Brown",
        "Kim", "Ali", "Petrova", "Davis", "Khan", "Wilson", "Sharma"]
DECISIONS = ["escalate", "no_file", "request_edd"]


def tx(tid, d, kind, amount, counterparty, channel="online", memo=""):
    return {"id": tid, "date": d.isoformat(), "type": kind,
            "amount": round(amount, 2), "counterparty": counterparty,
            "channel": channel, "memo": memo}


def background(rng, start, income, prefix):
    """Ordinary activity so packets are not only the pattern."""
    out = []
    out.append(tx(f"{prefix}-B1", start, "credit", income,
                  "Employer Payroll", memo="monthly salary"))
    out.append(tx(f"{prefix}-B2", start + timedelta(days=2), "debit",
                  income * rng.uniform(0.28, 0.4), "Property Management Co",
                  memo="rent"))
    out.append(tx(f"{prefix}-B3", start + timedelta(days=5), "debit",
                  rng.uniform(80, 240), "Grocery Store", channel="card"))
    out.append(tx(f"{prefix}-B4", start + timedelta(days=9), "debit",
                  rng.uniform(40, 160), "Utility Provider", memo="utilities"))
    return out


def customer(rng, occupation, income, months_inactive=0, dob_year=None,
             country="US"):
    return {
        "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
        "occupation": occupation,
        "expected_monthly_income": income,
        "account_opened": f"{rng.randint(2016, 2023)}-{rng.randint(1,12):02d}-15",
        "months_inactive_before_alert": months_inactive,
        "dob_year": dob_year or rng.randint(1965, 1998),
        "country": country,
    }


def structuring(rng, variant, start, p):
    if variant == "escalate":
        cust = customer(rng, "school teacher", 5500)
        pat = [tx(f"{p}-P{i+1}", start + timedelta(days=i), "cash_deposit",
                  rng.uniform(9200, 9900), "Branch cash deposit",
                  channel="branch") for i in range(5)]
        why = "Five cash deposits just under $10,000 in five days, " \
              "inconsistent with stated income."
    elif variant == "no_file":
        cust = customer(rng, "convenience store owner", 14000)
        amounts = [9500, 11200, 9800, 10400]
        pat = [tx(f"{p}-P{i+1}", start + timedelta(days=7 * i),
                  "cash_deposit", a + rng.uniform(-150, 150),
                  "Branch cash deposit", channel="branch",
                  memo="weekly store receipts")
               for i, a in enumerate(amounts)]
        why = "Documented cash-intensive business; weekly receipts pattern " \
              "including deposits over $10,000."
    else:
        cust = customer(rng, "independent consultant", 8000)
        pat = [tx(f"{p}-P{i+1}", start + timedelta(days=2 * i),
                  "cash_deposit", rng.uniform(9600, 9950),
                  "Branch cash deposit", channel="branch") for i in range(3)]
        why = "Three sub-$10,000 cash deposits; source of cash not " \
              "documented, needs EDD before deciding."
    return cust, pat, "Multiple cash deposits below reporting threshold", why


def rapid_movement(rng, variant, start, p):
    if variant == "escalate":
        cust = customer(rng, "warehouse associate", 4200)
        amt = rng.uniform(42000, 55000)
        pat = [tx(f"{p}-P1", start, "wire_in", amt, "Unknown Sender LLC"),
               tx(f"{p}-P2", start + timedelta(days=1), "wire_out",
                  amt * 0.97, "Unrelated Trading Co")]
        why = "Large wire in, 97% wired out next day to unrelated party."
    elif variant == "no_file":
        cust = customer(rng, "nurse", 7500)
        amt = rng.uniform(28000, 36000)
        pat = [tx(f"{p}-P1", start, "wire_in", amt, "Title Company",
                  memo="home sale proceeds"),
               tx(f"{p}-P2", start + timedelta(days=2), "wire_out",
                  amt * 0.9, "Mortgage Lender", memo="loan payoff")]
        why = "Documented home-sale proceeds applied to mortgage payoff."
    else:
        cust = customer(rng, "graphic designer", 6000)
        amt = rng.uniform(20000, 30000)
        pat = [tx(f"{p}-P1", start, "wire_in", amt, "Overseas Sender"),
               tx(f"{p}-P2", start + timedelta(days=3), "wire_out",
                  amt * 0.55, "Equipment Supplier", memo="invoice payment")]
        why = "Partial onward payment with a plausible memo, but sender " \
              "relationship undocumented; needs EDD."
    return cust, pat, "Rapid movement of funds through account", why


def dormant(rng, variant, start, p):
    if variant == "escalate":
        cust = customer(rng, "retired", 2800, months_inactive=18)
        pat = [tx(f"{p}-P{i+1}", start + timedelta(days=i), "transfer_out",
                  rng.uniform(6000, 9500), f"Third Party {i+1}")
               for i in range(4)]
        pat.insert(0, tx(f"{p}-P0", start - timedelta(days=1), "wire_in",
                         34000, "Unknown Sender LLC"))
        why = "Account dormant 18 months, then large wire in and rapid " \
              "transfers out to multiple third parties."
    elif variant == "no_file":
        cust = customer(rng, "software engineer", 11000, months_inactive=14)
        pat = [tx(f"{p}-P1", start, "credit", 11000, "Employer Payroll",
                  memo="monthly salary"),
               tx(f"{p}-P2", start + timedelta(days=30), "credit", 11000,
                  "Employer Payroll", memo="monthly salary")]
        why = "Dormant account reactivated by regular salary deposits " \
              "matching stated income."
    else:
        cust = customer(rng, "sales representative", 7000,
                        months_inactive=12)
        pat = [tx(f"{p}-P1", start, "credit", 13500, "New Employer LLC",
                  memo="signing bonus and salary"),
               tx(f"{p}-P2", start + timedelta(days=4), "transfer_out",
                  9000, "Auto Dealer", memo="vehicle deposit")]
        why = "Reactivation with lump sum from unverified new employer; " \
              "verify employment via EDD."
    return cust, pat, "Dormant account sudden activity", why


def sanctions(rng, variant, start, p):
    cust = customer(rng, "import/export trader", 9500)
    pat = [tx(f"{p}-P1", start, "wire_out", rng.uniform(5000, 9000),
              "Overseas Supplier", memo="goods payment")]
    if variant == "escalate":
        hit = {"id": f"{p}-WL", "matched_name": cust["name"],
               "dob_year": cust["dob_year"], "country": cust["country"],
               "list": "synthetic watchlist"}
        why = "Watchlist hit matches name, birth year, and country."
    elif variant == "no_file":
        hit = {"id": f"{p}-WL", "matched_name": cust["name"],
               "dob_year": cust["dob_year"] - 22, "country": "XX",
               "list": "synthetic watchlist"}
        why = "Name match only; birth year differs by 22 years and " \
              "country differs. False positive."
    else:
        hit = {"id": f"{p}-WL", "matched_name": cust["name"],
               "dob_year": None, "country": cust["country"],
               "list": "synthetic watchlist"}
        why = "Name and country match but watchlist entry lacks birth " \
              "year; identity cannot be cleared without EDD."
    return cust, pat, "Watchlist name screening hit", why, hit


def income_inconsistency(rng, variant, start, p):
    if variant == "escalate":
        cust = customer(rng, "retail clerk", 3200)
        pat = [tx(f"{p}-P{i+1}", start + timedelta(days=3 * i),
                  "transfer_out", rng.uniform(4500, 6500),
                  f"Third Party {i+1}") for i in range(4)]
        why = "Outbound transfers roughly 6x stated monthly income to " \
              "multiple third parties, no documented source."
    elif variant == "no_file":
        cust = customer(rng, "physician", 26000)
        pat = [tx(f"{p}-P1", start, "wire_in", 60000, "Estate Executor",
                  memo="inheritance distribution"),
               tx(f"{p}-P2", start + timedelta(days=5), "transfer_out",
                  45000, "Brokerage Account", memo="investment transfer")]
        why = "High-value activity explained by documented inheritance " \
              "and high stated income."
    else:
        cust = customer(rng, "teacher", 5200)
        pat = [tx(f"{p}-P1", start, "credit", 16000, "Family Member",
                  memo="family support"),
               tx(f"{p}-P2", start + timedelta(days=6), "transfer_out",
                  15000, "University", memo="tuition payment")]
        why = "Activity 3x income with a plausible family-support " \
              "explanation that is not yet documented; needs EDD."
    return cust, pat, "Activity inconsistent with stated income", why


BUILDERS = {
    "structuring": structuring,
    "rapid_movement": rapid_movement,
    "dormant_account": dormant,
    "sanctions_screening": sanctions,
    "income_inconsistency": income_inconsistency,
}


def generate(seed=42, per_typology=12):
    rng = random.Random(seed)
    inputs, labels = [], []
    n = 0
    for typology, builder in BUILDERS.items():
        for i in range(per_typology):
            variant = DECISIONS[i % 3]
            n += 1
            prefix = f"C{n:03d}"
            start = date(2026, 11, 1) + timedelta(days=rng.randint(0, 40))
            result = builder(rng, variant, start, prefix)
            cust, pattern, alert, why = result[:4]
            hit = result[4] if len(result) > 4 else None
            txs = background(rng, start - timedelta(days=12),
                             cust["expected_monthly_income"], prefix) + pattern
            txs.sort(key=lambda t: t["date"])
            evidence = [t["id"] for t in pattern]
            if hit:
                evidence = [hit["id"]] + evidence
            inputs.append({
                "case_id": prefix,
                "alert_reason": alert,
                "customer": cust,
                "watchlist_hit": hit,
                "transactions": txs,
            })
            labels.append({
                "case_id": prefix,
                "typology": typology,
                "decision": variant,
                "required_evidence_ids": evidence,
                "rationale": why,
            })
    rng.shuffle(inputs)
    order = {c["case_id"]: idx for idx, c in enumerate(inputs)}
    labels.sort(key=lambda x: order[x["case_id"]])
    return inputs, labels


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--per-typology", type=int, default=12)
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    inputs, labels = generate(args.seed, args.per_typology)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in [("cases_input.jsonl", inputs),
                       ("cases_labels.jsonl", labels)]:
        with open(out / name, "w") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
    print(f"Wrote {len(inputs)} cases to {out}/ "
          f"(seed={args.seed}, per_typology={args.per_typology})")


if __name__ == "__main__":
    main()

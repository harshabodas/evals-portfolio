"""Synthetic MDM + ETL data-quality validation.

Personal side project, synthetic data only. Demonstrates source-to-target
reconciliation, golden-record matching/survivorship, transformation checks,
and completeness/consistency/accuracy data-quality rules with a defect report.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field


def normalize_email(value: str) -> str:
    return value.strip().lower()


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    return digits[-10:] if len(digits) >= 10 else digits


def normalize_name(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


@dataclass
class SourceRecord:
    source_system: str
    source_id: str
    full_name: str
    email: str
    phone: str
    city: str
    status: str
    updated_at: str  # ISO date, lexical compare is chronological


# Synthetic source records: same person appears across CRM / BILLING / SUPPORT
# with formatting differences, one stale address, one invalid email, one dupe.
SOURCE_RECORDS = [
    SourceRecord("CRM", "C-100", "Asha Rao", "asha.rao@example.com", "+1 (555) 010-1000", "Frisco", "ACTIVE", "2026-12-01"),
    SourceRecord("BILLING", "B-900", "asha  rao", "ASHA.RAO@example.com", "5550101000", "Plano", "ACTIVE", "2026-11-15"),
    SourceRecord("SUPPORT", "S-77", "Asha Rao", "asha.rao@example.com", "555-010-1000", "Frisco", "ACTIVE", "2026-12-10"),
    SourceRecord("CRM", "C-101", "Ben Lee", "ben.lee@example.com", "5550102000", "Irvine", "ACTIVE", "2026-12-02"),
    SourceRecord("BILLING", "B-901", "Ben Lee", "ben.lee@example.com", "5550102000", "Irvine", "ACTIVE", "2026-12-02"),
    SourceRecord("CRM", "C-102", "Cara Diaz", "cara.diaz-at-example.com", "5550103000", "Austin", "ACTIVE", "2026-12-03"),
    SourceRecord("CRM", "C-103", "Dev Patel", "dev.patel@example.com", "5550104000", "Dallas", "INACTIVE", "2026-10-01"),
    SourceRecord("BILLING", "B-903", "Dev Patel", "dev.patel@example.com", "5550104000", "Dallas", "ACTIVE", "2026-12-05"),
    SourceRecord("CRM", "C-104", "Eve Kim", "", "5550105000", "Seattle", "ACTIVE", "2026-12-04"),
]

# Source priority for survivorship when recency ties.
SOURCE_PRIORITY = {"CRM": 3, "BILLING": 2, "SUPPORT": 1}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class GoldenRecord:
    golden_id: str
    full_name: str
    email: str
    phone: str
    city: str
    status: str
    source_ids: list[str] = field(default_factory=list)


def match_key(record: SourceRecord) -> str:
    """Deterministic matching: normalized email, else phone+name."""
    email = normalize_email(record.email)
    if email and EMAIL_RE.match(email):
        return f"email:{email}"
    return f"phone-name:{normalize_phone(record.phone)}|{normalize_name(record.full_name)}"


def build_golden_records(records: list[SourceRecord]) -> list[GoldenRecord]:
    groups: dict[str, list[SourceRecord]] = defaultdict(list)
    for record in records:
        groups[match_key(record)].append(record)

    golden: list[GoldenRecord] = []
    for index, (_, members) in enumerate(sorted(groups.items()), start=1):
        # Survivorship: most recently updated wins per attribute; source
        # priority breaks ties. Status: latest record decides.
        ranked = sorted(
            members,
            key=lambda r: (r.updated_at, SOURCE_PRIORITY.get(r.source_system, 0)),
            reverse=True,
        )
        winner = ranked[0]
        golden.append(
            GoldenRecord(
                golden_id=f"G-{index:03d}",
                full_name=winner.full_name.strip(),
                email=normalize_email(winner.email),
                phone=normalize_phone(winner.phone),
                city=winner.city,
                status=winner.status,
                source_ids=sorted(f"{r.source_system}:{r.source_id}" for r in members),
            )
        )
    return golden


@dataclass
class Defect:
    rule: str
    severity: str
    detail: str


def run_data_quality_checks(
    records: list[SourceRecord], golden: list[GoldenRecord]
) -> list[Defect]:
    defects: list[Defect] = []

    # Completeness: required fields present.
    for r in records:
        if not r.email.strip():
            defects.append(Defect("completeness.email", "high", f"{r.source_system}:{r.source_id} missing email"))
        elif not EMAIL_RE.match(normalize_email(r.email)):
            defects.append(Defect("accuracy.email_format", "high", f"{r.source_system}:{r.source_id} invalid email format"))

    # Consistency: same matched person, conflicting city/status across sources.
    groups: dict[str, list[SourceRecord]] = defaultdict(list)
    for r in records:
        groups[match_key(r)].append(r)
    for key, members in groups.items():
        cities = {m.city for m in members}
        if len(cities) > 1:
            defects.append(Defect("consistency.city", "medium", f"{key} cities={sorted(cities)}"))
        statuses = {m.status for m in members}
        if len(statuses) > 1:
            defects.append(Defect("consistency.status", "medium", f"{key} statuses={sorted(statuses)}"))

    # Uniqueness: golden emails unique where present.
    emails = [g.email for g in golden if g.email]
    for email, count in Counter(emails).items():
        if count > 1:
            defects.append(Defect("uniqueness.golden_email", "high", f"{email} appears {count} times"))

    return defects


def reconciliation_summary(records: list[SourceRecord], golden: list[GoldenRecord]) -> dict:
    """Source-to-target reconciliation counts."""
    return {
        "source_record_count": len(records),
        "golden_record_count": len(golden),
        "duplicates_collapsed": len(records) - len(golden),
        "source_systems": sorted({r.source_system for r in records}),
        "all_source_ids_accounted": sorted(
            f"{r.source_system}:{r.source_id}" for r in records
        )
        == sorted(sid for g in golden for sid in g.source_ids),
    }


if __name__ == "__main__":
    golden_records = build_golden_records(SOURCE_RECORDS)
    print(reconciliation_summary(SOURCE_RECORDS, golden_records))
    for g in golden_records:
        print(g)
    for d in run_data_quality_checks(SOURCE_RECORDS, golden_records):
        print(d)

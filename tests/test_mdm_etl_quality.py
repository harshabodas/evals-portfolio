import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src", "mdm"))

from mdm_etl_quality import (  # noqa: E402
    SOURCE_RECORDS,
    build_golden_records,
    normalize_email,
    normalize_phone,
    reconciliation_summary,
    run_data_quality_checks,
)


class TestMdmEtlQuality(unittest.TestCase):
    def setUp(self):
        self.golden = build_golden_records(SOURCE_RECORDS)
        self.defects = run_data_quality_checks(SOURCE_RECORDS, self.golden)

    def test_normalization(self):
        self.assertEqual(normalize_email(" ASHA.RAO@example.com "), "asha.rao@example.com")
        self.assertEqual(normalize_phone("+1 (555) 010-1000"), "5550101000")

    def test_duplicates_collapse_to_golden_records(self):
        # 9 source records -> 5 people (Asha, Ben, Cara, Dev, Eve)
        self.assertEqual(len(self.golden), 5)

    def test_survivorship_most_recent_wins(self):
        asha = next(g for g in self.golden if g.email == "asha.rao@example.com")
        self.assertEqual(asha.city, "Frisco")  # SUPPORT 2026-12-10 is latest
        self.assertEqual(len(asha.source_ids), 3)

    def test_status_survivorship_latest_record(self):
        dev = next(g for g in self.golden if g.email == "dev.patel@example.com")
        self.assertEqual(dev.status, "ACTIVE")  # BILLING 2026-12-05 beats CRM inactive

    def test_reconciliation_accounts_for_every_source_id(self):
        summary = reconciliation_summary(SOURCE_RECORDS, self.golden)
        self.assertTrue(summary["all_source_ids_accounted"])
        self.assertEqual(summary["duplicates_collapsed"], 4)

    def test_defects_flagged(self):
        rules = {d.rule for d in self.defects}
        self.assertIn("completeness.email", rules)       # Eve Kim missing email
        self.assertIn("accuracy.email_format", rules)    # Cara Diaz invalid email
        self.assertIn("consistency.city", rules)         # Asha Frisco vs Plano
        self.assertIn("consistency.status", rules)       # Dev ACTIVE vs INACTIVE

    def test_golden_emails_unique(self):
        emails = [g.email for g in self.golden if g.email]
        self.assertEqual(len(emails), len(set(emails)))


if __name__ == "__main__":
    unittest.main()

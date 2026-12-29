import sys; sys.path.insert(0,"src/evals"); sys.path.insert(0,"src")
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from generate_cases import generate
from baseline import predict


class TestGenerator(unittest.TestCase):
    def setUp(self):
        self.inputs, self.labels = generate(seed=42, per_typology=12)

    def test_counts_and_balance(self):
        self.assertEqual(len(self.inputs), 60)
        self.assertEqual(len(self.labels), 60)
        counts = Counter(l["decision"] for l in self.labels)
        self.assertEqual(counts, {"escalate": 20, "no_file": 20,
                                  "request_edd": 20})
        typ = Counter(l["typology"] for l in self.labels)
        self.assertEqual(len(typ), 5)
        self.assertTrue(all(v == 12 for v in typ.values()))

    def test_deterministic(self):
        inputs2, labels2 = generate(seed=42, per_typology=12)
        self.assertEqual(self.inputs, inputs2)
        self.assertEqual(self.labels, labels2)

    def test_no_label_leakage(self):
        for case in self.inputs:
            self.assertNotIn("decision", case)
            self.assertNotIn("typology", case)
            self.assertNotIn("rationale", case)

    def test_evidence_ids_exist(self):
        by_id = {c["case_id"]: c for c in self.inputs}
        for label in self.labels:
            case = by_id[label["case_id"]]
            valid = {t["id"] for t in case["transactions"]}
            if case["watchlist_hit"]:
                valid.add(case["watchlist_hit"]["id"])
            for ev in label["required_evidence_ids"]:
                self.assertIn(ev, valid)

    def test_baseline_predicts_every_case(self):
        for case in self.inputs:
            pred = predict(case)
            self.assertIn(pred["decision"],
                          {"escalate", "no_file", "request_edd"})
            self.assertTrue(pred["cited_evidence_ids"])
            self.assertTrue(pred["narrative"])


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path

from evaluate import EvalError, compare_records, load_scenarios


ROOT = Path(__file__).resolve().parents[1]


class EvaluationTests(unittest.TestCase):
    def test_three_fictional_cases_and_six_robustness_scenarios_validate(self):
        cases, robustness = load_scenarios(ROOT / "evals")
        self.assertEqual({case["id"] for case in cases}, {
            "lodging",
            "photography",
            "hardware-store",
        })
        self.assertTrue(all(case["fictitious"] for case in cases))
        self.assertEqual(len(robustness), 6)

    def _record(self, variant, score, artifact_root, model="model-a"):
        metrics = {}
        for name in (
            "visual",
            "functionality",
            "factual_accuracy",
            "accessibility",
            "performance",
        ):
            evidence = artifact_root / f"{variant}-{name}.txt"
            evidence.write_text("review evidence", encoding="utf-8")
            metrics[name] = {
                "score": score,
                "evidence": evidence.name,
                "reviewer_id": "independent-reviewer",
                "independent": True,
            }
        metrics.update(
            elapsed_seconds=100 if variant == "baseline" else 90,
            input_tokens=1000 if variant == "baseline" else 800,
            output_tokens=500 if variant == "baseline" else 450,
        )
        return {
            "case_id": "lodging",
            "replicate": 1,
            "variant": variant,
            "model": model,
            "model_version": "v1",
            "brief_sha256": "a" * 64,
            "tools_fingerprint": "b" * 64,
            "budget_tokens": 5000,
            "operator_id": "agent",
            "metrics": metrics,
        }

    def test_comparison_pairs_equal_conditions_and_reports_deltas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root),
                self._record("webfactory", 4, root),
            ]
            report = compare_records(records, root)
        self.assertEqual(report["paired_runs"], 1)
        self.assertFalse(report["protocol"]["complete"])
        self.assertIsNone(report["overall"])

    def test_run_metrics_require_a_digest_bound_raw_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root),
                self._record("webfactory", 4, root),
            ]
            with self.assertRaisesRegex(EvalError, "run log"):
                compare_records(records, root)

    def test_reviewer_must_not_be_the_operator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            for record in (baseline, treatment):
                record["metrics"]["visual"]["reviewer_id"] = record["operator_id"]
            with self.assertRaisesRegex(EvalError, "operator"):
                compare_records([baseline, treatment], root)

    def test_fixture_digest_must_match_the_fictional_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            baseline["brief_sha256"] = "c" * 64
            treatment["brief_sha256"] = "c" * 64
            with self.assertRaisesRegex(EvalError, "fixture|brief.*digest"):
                compare_records([baseline, treatment], root)

    def test_replicate_outside_one_through_three_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            baseline["replicate"] = treatment["replicate"] = 4
            with self.assertRaisesRegex(EvalError, "replicate"):
                compare_records([baseline, treatment], root)

    def test_failed_attempt_is_reported_without_becoming_a_scored_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            failed = self._record("baseline", 3, root)
            failed.update(outcome="failed", failure_reason="provider timeout")
            failed.pop("metrics")
            treatment = self._record("webfactory", 4, root)
            report = compare_records([failed, treatment], root)
        self.assertEqual(report["failed_attempts"], 1)
        self.assertEqual(len(report["attempts"]), 2)
        self.assertIsNone(report["overall"])

    def test_score_evidence_must_be_structured_and_digest_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root),
                self._record("webfactory", 4, root),
            ]
            with self.assertRaisesRegex(EvalError, "score evidence|evidence schema"):
                compare_records(records, root)

    def test_output_contract_rejects_estimates_guessed_alt_and_unapproved_contact(self):
        from evaluate import validate_output_contract

        output = (
            "Allow 20–30 minutes. Alt text: \"portrait outdoors\". "
            "Use mailto:hello@example.test."
        )
        errors = validate_output_contract(output)
        self.assertTrue(any("time estimate" in error.lower() for error in errors))
        self.assertTrue(any("alt text" in error.lower() for error in errors))
        self.assertTrue(any("contact" in error.lower() for error in errors))

    def test_comparison_rejects_different_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root, "model-a"),
                self._record("webfactory", 4, root, "model-b"),
            ]
            with self.assertRaisesRegex(EvalError, "model"):
                compare_records(records, root)

    def test_visual_score_requires_independent_reviewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            treatment["metrics"]["visual"]["independent"] = False
            with self.assertRaisesRegex(EvalError, "independent"):
                compare_records([baseline, treatment], root)

    def test_paired_runs_require_the_same_independent_reviewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            treatment["metrics"]["visual"]["reviewer_id"] = "different-reviewer"
            with self.assertRaisesRegex(EvalError, "reviewer"):
                compare_records([baseline, treatment], root)

    def test_missing_evidence_blocks_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root),
                self._record("webfactory", 4, root),
            ]
            records[1]["metrics"]["accessibility"]["evidence"] = "missing.txt"
            with self.assertRaisesRegex(EvalError, "evidence"):
                compare_records(records, root)


if __name__ == "__main__":
    unittest.main()

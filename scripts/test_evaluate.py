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
        self.assertEqual(report["overall"]["quality_delta"], 1)
        self.assertEqual(report["overall"]["token_delta"], -250)
        self.assertEqual(report["overall"]["time_delta_seconds"], -10)
        self.assertFalse(report["protocol"]["complete"])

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

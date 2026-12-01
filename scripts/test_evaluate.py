import hashlib
import json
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

    def _record(
        self, variant, score, artifact_root, model="model-a",
        case_id="lodging", replicate=1, attempt=1,
    ):
        run_id = "{}-{}-{}-{}".format(case_id, replicate, variant, attempt)
        artifact = artifact_root / (run_id + "-output.txt")
        artifact.write_text("synthetic test artifact", encoding="utf-8")
        artifact_ref = {
            "path": artifact.name,
            "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        }
        elapsed = 100 if variant == "baseline" else 90
        input_tokens = 1000 if variant == "baseline" else 800
        output_tokens = 500 if variant == "baseline" else 450
        metrics = {}
        for name in (
            "visual",
            "functionality",
            "factual_accuracy",
            "accessibility",
            "performance",
        ):
            evidence_id = "score:{}:{}".format(run_id, name)
            evidence = artifact_root / "{}-{}-review.json".format(run_id, name)
            review = {
                "schema_version": 1,
                "evidence_id": evidence_id,
                "run_id": run_id,
                "case_id": case_id,
                "metric": name,
                "reviewer_id": "independent-reviewer",
                "independent": True,
                "blind_reviewed": True,
                "score": score,
                "rationale": "Synthetic unit-test rationale.",
                "artifact": artifact_ref,
            }
            evidence.write_text(json.dumps(review), encoding="utf-8")
            metrics[name] = {
                "score": score,
                "evidence": {
                    "evidence_id": evidence_id,
                    "path": evidence.name,
                    "sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
                },
                "reviewer_id": "independent-reviewer",
                "independent": True,
            }
        metrics.update(
            elapsed_seconds=elapsed,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
        run_log = artifact_root / (run_id + "-run.json")
        log = {
            "schema_version": 1,
            "run_id": run_id,
            "outcome": "completed",
            "elapsed_seconds": elapsed,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
        }
        run_log.write_text(json.dumps(log), encoding="utf-8")
        case_path = ROOT / "evals/cases" / (case_id + ".json")
        case_record = json.loads(case_path.read_text(encoding="utf-8"))
        brief_sha256 = hashlib.sha256(
            json.dumps(
                case_record["brief"],
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()
        return {
            "case_id": case_id,
            "replicate": replicate,
            "attempt": attempt,
            "variant": variant,
            "outcome": "completed",
            "run_id": run_id,
            "agent": "opencode",
            "agent_version": "2.4.3",
            "harness": "opencode",
            "harness_version": "2.4.3",
            "model": model,
            "model_version": "model-a-2026-12-01",
            "brief_sha256": brief_sha256,
            "fixture_sha256": hashlib.sha256(case_path.read_bytes()).hexdigest(),
            "tools_fingerprint": "b" * 64,
            "source_revision": ("c" if variant == "baseline" else "d") * 40,
            "skill_fingerprint": ("e" if variant == "baseline" else "f") * 64,
            "budget_tokens": 5000,
            "operator_id": "operator",
            "run_log": {
                "path": run_log.name,
                "sha256": hashlib.sha256(run_log.read_bytes()).hexdigest(),
            },
            "metrics": metrics,
        }

    def _mark_failed(self, record, artifact_root, reason):
        record["outcome"] = "failed"
        record["failure_reason"] = reason
        record.pop("metrics")
        log_path = artifact_root / record["run_log"]["path"]
        log_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": record["run_id"],
                    "outcome": "failed",
                    "failure_reason": reason,
                }
            ),
            encoding="utf-8",
        )
        record["run_log"]["sha256"] = hashlib.sha256(log_path.read_bytes()).hexdigest()

    def _change_reviewer(self, record, metric, artifact_root, reviewer_id):
        metric_record = record["metrics"][metric]
        evidence_path = artifact_root / metric_record["evidence"]["path"]
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
        evidence["reviewer_id"] = reviewer_id
        evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
        metric_record["reviewer_id"] = reviewer_id
        metric_record["evidence"]["sha256"] = hashlib.sha256(
            evidence_path.read_bytes()
        ).hexdigest()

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
            records[0].pop("run_log")
            with self.assertRaisesRegex(EvalError, "run log"):
                compare_records(records, root)

    def test_run_metrics_cannot_disagree_with_the_hashed_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            baseline["metrics"]["elapsed_seconds"] = 999
            with self.assertRaisesRegex(EvalError, "raw run log"):
                compare_records([baseline, treatment], root)

    def test_only_exact_nine_complete_pairs_emit_benchmark_deltas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases, _ = load_scenarios(ROOT / "evals")
            records = [
                self._record(variant, 3 if variant == "baseline" else 4, root,
                             case_id=case["id"], replicate=replicate)
                for case in cases
                for replicate in (1, 2, 3)
                for variant in ("baseline", "webfactory")
            ]
            report = compare_records(records, root)
        self.assertTrue(report["protocol"]["complete"])
        self.assertEqual(report["paired_runs"], 9)
        self.assertEqual(report["attempt_count"], 18)
        self.assertEqual(report["overall"]["quality_delta"], 1)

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
            with self.assertRaisesRegex(EvalError, "fixture|brief_sha256"):
                compare_records([baseline, treatment], root)

    def test_replicate_outside_one_through_three_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            baseline["replicate"] = treatment["replicate"] = 4
            with self.assertRaisesRegex(EvalError, "replicate"):
                compare_records([baseline, treatment], root)

    def test_unhashable_outcome_is_reported_as_invalid_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = self._record("baseline", 3, root)
            record["outcome"] = []
            with self.assertRaisesRegex(EvalError, "outcome"):
                compare_records([record], root)

    def test_failed_attempt_is_reported_without_becoming_a_scored_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            failed = self._record("baseline", 3, root)
            self._mark_failed(failed, root, "provider timeout")
            treatment = self._record("webfactory", 4, root)
            report = compare_records([failed, treatment], root)
        self.assertEqual(report["failed_attempts"], 1)
        self.assertEqual(len(report["attempts"]), 2)
        self.assertIn("source_revision", report["attempts"][0])
        self.assertIsNone(report["overall"])

    def test_score_evidence_must_be_structured_and_digest_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root),
                self._record("webfactory", 4, root),
            ]
            fake = root / "arbitrary.txt"
            fake.write_text("unstructured evidence", encoding="utf-8")
            records[0]["metrics"]["visual"]["evidence"] = fake.name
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

    def test_output_contract_allows_only_caller_attested_exceptions(self):
        from evaluate import validate_output_contract

        output = (
            "Allow 20 minutes. Alt text: \"portrait outdoors\". "
            "Use mailto:hello@example.test."
        )
        self.assertEqual(
            validate_output_contract(
                output,
                schedule_requested=True,
                inspected_assets=["portfolio-1"],
                approved_destinations=["hello@example.test"],
            ),
            [],
        )

    def test_output_contract_does_not_treat_mention_of_uri_scheme_as_destination(self):
        from evaluate import validate_output_contract

        output = "Do not wire a guessed email, `mailto:`, form action, or link."
        self.assertFalse(
            any(
                "contact destination" in error.lower()
                for error in validate_output_contract(output)
            )
        )

    def test_output_contract_flags_worded_and_hyphenated_time_estimates(self):
        from evaluate import validate_output_contract

        for phrase in (
            "Under two minutes to send.",
            "Expect a few hours for the work.",
            "This is a 15-minute task.",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(
                    any(
                        "time estimate" in error.lower()
                        for error in validate_output_contract(phrase)
                    )
                )

    def test_comparison_rejects_different_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root, "model-a"),
                self._record("webfactory", 4, root, "model-b"),
            ]
            with self.assertRaisesRegex(EvalError, "model"):
                compare_records(records, root)

    def test_comparison_rejects_different_agent_or_harness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = self._record("baseline", 3, root)
            treatment = self._record("webfactory", 4, root)
            treatment["harness_version"] = "other-harness"
            with self.assertRaisesRegex(EvalError, "harness_version"):
                compare_records([baseline, treatment], root)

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
            self._change_reviewer(
                treatment, "visual", root, "different-reviewer"
            )
            with self.assertRaisesRegex(EvalError, "reviewer"):
                compare_records([baseline, treatment], root)

    def test_missing_evidence_blocks_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = [
                self._record("baseline", 3, root),
                self._record("webfactory", 4, root),
            ]
            records[1]["metrics"]["accessibility"]["evidence"] = {
                "evidence_id": "score:missing",
                "path": "missing.txt",
                "sha256": "a" * 64,
            }
            with self.assertRaisesRegex(EvalError, "evidence"):
                compare_records(records, root)


if __name__ == "__main__":
    unittest.main()

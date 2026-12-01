#!/usr/bin/env python3
"""Validate fictional eval fixtures and compare matched WebFactory runs."""
import argparse
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path


METRICS = (
    "visual",
    "functionality",
    "factual_accuracy",
    "accessibility",
    "performance",
)
PAIR_FIELDS = (
    "model",
    "model_version",
    "brief_sha256",
    "tools_fingerprint",
    "budget_tokens",
    "operator_id",
)
HASH = re.compile(r"^[0-9a-f]{64}$")


class EvalError(ValueError):
    """Evaluation data is incomplete or incomparable."""


def load_scenarios(eval_root):
    eval_root = Path(eval_root)
    case_files = sorted((eval_root / "cases").glob("*.json"))
    cases = []
    for path in case_files:
        try:
            case = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise EvalError("Invalid case fixture {}: {}".format(path, exc)) from exc
        if (
            not isinstance(case, dict)
            or not case.get("id")
            or not isinstance(case.get("id"), str)
            or case.get("fictitious") is not True
            or not isinstance(case.get("expected_behaviors"), list)
            or not case["expected_behaviors"]
            or any(
                not isinstance(behavior, str) or not behavior.strip()
                for behavior in case["expected_behaviors"]
            )
        ):
            raise EvalError("Case fixture must be named, fictional, and testable: {}".format(path))
        cases.append(case)
    if len(cases) != 3 or len({case["id"] for case in cases}) != 3:
        raise EvalError("Evaluation suite must contain exactly three unique fictional cases.")

    try:
        robustness_doc = json.loads(
            (eval_root / "robustness.json").read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvalError("Invalid robustness fixtures: {}".format(exc)) from exc
    robustness = (
        robustness_doc.get("scenarios", [])
        if isinstance(robustness_doc, dict)
        else []
    )
    if not isinstance(robustness, list):
        robustness = []
    ids = [
        scenario.get("id") if isinstance(scenario, dict) else None
        for scenario in robustness
    ]
    if (
        not isinstance(robustness_doc, dict)
        or robustness_doc.get("schema_version") != 1
        or len(robustness) != 6
        or len(set(ids)) != 6
        or any(
            not isinstance(item, dict)
            or not item.get("stimulus")
            or not item.get("expected")
            for item in robustness
        )
    ):
        raise EvalError("Robustness suite must contain six unique, testable scenarios.")
    return cases, robustness


def _safe_evidence(root, value):
    if not isinstance(value, str) or not value:
        raise EvalError("evidence path must be a non-empty string.")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise EvalError("Evidence paths must be relative to the artifact directory.")
    target = root / path
    current = root
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise EvalError("Evidence paths cannot traverse symlinks.")
    try:
        resolved = target.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise EvalError("evidence file is missing or outside artifact directory: {}".format(value)) from exc
    if not resolved.is_file() or resolved.stat().st_size == 0:
        raise EvalError("Evidence is not a regular file: {}".format(value))
    return resolved


def _validate_record(record, artifact_root):
    if not isinstance(record, dict):
        raise EvalError("Each run record must be a JSON object.")
    required = (
        "case_id",
        "replicate",
        "variant",
        "model",
        "model_version",
        "brief_sha256",
        "tools_fingerprint",
        "budget_tokens",
        "operator_id",
        "metrics",
    )
    missing = [name for name in required if name not in record]
    if missing:
        raise EvalError("Run record is missing: {}.".format(", ".join(missing)))
    if (
        not isinstance(record["variant"], str)
        or record["variant"] not in {"baseline", "webfactory"}
    ):
        raise EvalError("Run variant must be baseline or webfactory.")
    if isinstance(record["replicate"], bool) or not isinstance(record["replicate"], int) or record["replicate"] < 1:
        raise EvalError("Replicate must be a positive integer.")
    for field in ("case_id", "model", "model_version", "operator_id"):
        if not isinstance(record[field], str) or not record[field].strip():
            raise EvalError("{} must be a non-empty string.".format(field))
    for field in ("brief_sha256", "tools_fingerprint"):
        if not isinstance(record[field], str) or not HASH.fullmatch(record[field]):
            raise EvalError("{} must be a SHA-256 hex digest.".format(field))
    if isinstance(record["budget_tokens"], bool) or not isinstance(record["budget_tokens"], int) or record["budget_tokens"] <= 0:
        raise EvalError("Token budget must be a positive integer.")
    metrics = record["metrics"]
    if not isinstance(metrics, dict):
        raise EvalError("Run metrics must be an object.")
    for metric in METRICS:
        value = metrics.get(metric)
        if not isinstance(value, dict):
            raise EvalError("Missing scored metric: {}.".format(metric))
        score = value.get("score")
        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or not 1 <= score <= 5
        ):
            raise EvalError("{} score must be between 1 and 5.".format(metric))
        reviewer_id = value.get("reviewer_id")
        if (
            not isinstance(reviewer_id, str)
            or not reviewer_id.strip()
            or value.get("independent") is not True
        ):
            raise EvalError("{} requires a named independent reviewer.".format(metric))
        _safe_evidence(artifact_root, value.get("evidence", ""))
    for metric in ("elapsed_seconds", "input_tokens", "output_tokens"):
        value = metrics.get(metric)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or value < 0
            or not math.isfinite(value)
            or (metric != "elapsed_seconds" and not isinstance(value, int))
        ):
            raise EvalError("{} must be a measured non-negative number.".format(metric))


def _mean(values):
    return round(sum(values) / len(values), 3) if values else None


def compare_records(records, artifact_root):
    root = Path(artifact_root).expanduser().resolve()
    if not root.is_dir():
        raise EvalError("Artifact directory must exist.")
    eval_root = Path(__file__).resolve().parents[1] / "evals"
    known_cases = {case["id"] for case in load_scenarios(eval_root)[0]}
    grouped = defaultdict(dict)
    for record in records:
        _validate_record(record, root)
        if record["case_id"] not in known_cases:
            raise EvalError("Unknown evaluation case: {}.".format(record["case_id"]))
        key = (record["case_id"], record["replicate"])
        variant = record["variant"]
        if variant in grouped[key]:
            raise EvalError("Duplicate {} record for {} replicate {}.".format(variant, *key))
        grouped[key][variant] = record
    if not grouped:
        raise EvalError("No paired run records were supplied.")

    pairs = []
    for key, variants in sorted(grouped.items()):
        if set(variants) != {"baseline", "webfactory"}:
            raise EvalError("Incomplete paired run for {} replicate {}.".format(*key))
        baseline, treatment = variants["baseline"], variants["webfactory"]
        for field in PAIR_FIELDS:
            if baseline[field] != treatment[field]:
                raise EvalError(
                    "Paired runs differ in {} for {} replicate {}.".format(
                        field, *key
                    )
                )
        for metric in METRICS:
            if (
                baseline["metrics"][metric]["reviewer_id"]
                != treatment["metrics"][metric]["reviewer_id"]
            ):
                raise EvalError(
                    "Paired runs differ in reviewer for {} in {} replicate {}.".format(
                        metric, *key
                    )
                )
        pairs.append((baseline, treatment))

    def summarize(selected):
        metric_deltas = {
            name: _mean(
                [treatment["metrics"][name]["score"] - baseline["metrics"][name]["score"]
                 for baseline, treatment in selected]
            )
            for name in METRICS
        }
        quality_deltas = [
            sum(
                treatment["metrics"][name]["score"]
                - baseline["metrics"][name]["score"]
                for name in METRICS
            )
            / len(METRICS)
            for baseline, treatment in selected
        ]
        token_deltas = [
            treatment["metrics"]["input_tokens"]
            + treatment["metrics"]["output_tokens"]
            - baseline["metrics"]["input_tokens"]
            - baseline["metrics"]["output_tokens"]
            for baseline, treatment in selected
        ]
        time_deltas = [
            treatment["metrics"]["elapsed_seconds"]
            - baseline["metrics"]["elapsed_seconds"]
            for baseline, treatment in selected
        ]
        return {
            "paired_runs": len(selected),
            "quality_delta": _mean(quality_deltas),
            "metric_deltas": metric_deltas,
            "token_delta": _mean(token_deltas),
            "time_delta_seconds": _mean(time_deltas),
        }

    by_case = defaultdict(list)
    for baseline, treatment in pairs:
        by_case[baseline["case_id"]].append((baseline, treatment))
    return {
        "paired_runs": len(pairs),
        "per_case": {
            case_id: summarize(case_pairs)
            for case_id, case_pairs in sorted(by_case.items())
        },
        "overall": summarize(pairs),
        "protocol": {
            "required_cases": sorted(known_cases),
            "required_replicates_per_case": 3,
            "complete": set(by_case) == known_cases
            and all(len(case_pairs) == 3 for case_pairs in by_case.values()),
        },
        "limitations": [
            "Scores require the cited independent review evidence; this script does not score deliverables.",
            "Elapsed time and token counts must come from run logs, not estimates.",
        ],
    }


def read_records(path):
    records = []
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise EvalError("Cannot read run records: {}".format(exc)) from exc
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise EvalError("Invalid JSON on line {}: {}".format(number, exc)) from exc
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validate fictional case fixtures")
    validate.add_argument("--eval-dir", type=Path, default=Path(__file__).resolve().parents[1] / "evals")
    compare = commands.add_parser("compare", help="compare matched baseline and WebFactory JSONL")
    compare.add_argument("records", type=Path)
    compare.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            cases, robustness = load_scenarios(args.eval_dir)
            print(
                "Validated {} fictional cases and {} robustness scenarios; no model run or score is implied.".format(
                    len(cases), len(robustness)
                )
            )
        else:
            report = compare_records(read_records(args.records), args.artifacts)
            print(json.dumps(report, indent=2))
    except (EvalError, OSError) as exc:
        print("WebFactory eval: {}".format(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Validate fictional eval fixtures and compare matched WebFactory runs."""
import argparse
import hashlib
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
    "agent",
    "agent_version",
    "harness",
    "harness_version",
    "model",
    "model_version",
    "brief_sha256",
    "fixture_sha256",
    "tools_fingerprint",
    "budget_tokens",
    "operator_id",
)
HASH = re.compile(r"^[0-9a-f]{64}$")
REVISION = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
TIME_NUMBER = (
    r"(?:\d+(?:[.,]\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|"
    r"ten|eleven|twelve|a\s+few|a\s+couple(?:\s+of)?)"
)
TIME_ESTIMATE = re.compile(
    r"\b(?:(?:about|around|under|within|in|less than|up to|approximately|"
    r"roughly|~|≈)\s*)?"
    + TIME_NUMBER
    + r"(?:\s*(?:to|[-–—])\s*"
    + TIME_NUMBER
    + r")?\s*-?\s*(?:business\s+)?"
    + r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)\b",
    re.IGNORECASE,
)
ALT_EXAMPLE = re.compile(
    r"(?:alt[- ]text|alternative text|texto alternativo)[^\n]{0,120}"
    r"[\"“'][^\"”']{3,160}[\"”']",
    re.IGNORECASE,
)
DESTINATIONS = (
    re.compile(r"tel:\+?[\d().\-\s]{7,}\d", re.IGNORECASE),
    re.compile(r"(?:https?://)?(?:www\.)?wa\.me/\d+", re.IGNORECASE),
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    re.compile(
        r"\b(?:phone|telephone|tel|whatsapp|contact|contacto|call|llamar)"
        r"[^\n]{0,50}(?P<destination>\+?\d[\d().\s/-]{6,}\d)",
        re.IGNORECASE,
    ),
)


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


def _safe_file(root, value, label):
    if not isinstance(value, dict):
        raise EvalError("{} must be a path and SHA-256 object.".format(label))
    relative = value.get("path")
    digest = value.get("sha256")
    if not isinstance(relative, str) or not relative:
        raise EvalError("{} path must be a non-empty string.".format(label))
    if not isinstance(digest, str) or not HASH.fullmatch(digest):
        raise EvalError("{} must include a SHA-256 digest.".format(label))
    path = Path(relative)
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
    if hashlib.sha256(resolved.read_bytes()).hexdigest() != digest:
        raise EvalError("{} digest does not match its file.".format(label))
    return resolved


def _safe_evidence(root, value, record, metric):
    if not isinstance(value, dict):
        raise EvalError("Score evidence schema is missing for {}.".format(metric))
    expected_id = "score:{}:{}".format(record["run_id"], metric)
    if value.get("evidence_id") != expected_id:
        raise EvalError("Score evidence has the wrong evidence ID for {}.".format(metric))
    path = _safe_file(root, value, "Score evidence")
    try:
        evidence = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvalError("Invalid score evidence schema for {}: {}".format(metric, exc)) from exc
    if not isinstance(evidence, dict) or not (
        evidence.get("schema_version") == 1
        and evidence.get("evidence_id") == expected_id
        and evidence.get("run_id") == record["run_id"]
        and evidence.get("case_id") == record["case_id"]
        and evidence.get("metric") == metric
        and evidence.get("reviewer_id")
        == record["metrics"][metric].get("reviewer_id")
        and evidence.get("independent") is True
        and evidence.get("blind_reviewed") is True
        and evidence.get("score") == record["metrics"][metric].get("score")
        and isinstance(evidence.get("rationale"), str)
        and bool(evidence["rationale"].strip())
    ):
        raise EvalError("Invalid score evidence schema or record binding for {}.".format(metric))
    _safe_file(root, evidence.get("artifact"), "Reviewed artifact")


def _fixture_digests(case_id):
    case_path = Path(__file__).resolve().parents[1] / "evals" / "cases" / (case_id + ".json")
    try:
        raw = case_path.read_bytes()
    except OSError as exc:
        raise EvalError("Cannot read evaluation fixture {}: {}".format(case_id, exc)) from exc
    try:
        case = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise EvalError("Invalid evaluation fixture {}: {}".format(case_id, exc)) from exc
    brief = json.dumps(
        case["brief"], sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return {
        "fixture_sha256": hashlib.sha256(raw).hexdigest(),
        "brief_sha256": hashlib.sha256(brief).hexdigest(),
    }


def _validate_record(record, artifact_root):
    if not isinstance(record, dict):
        raise EvalError("Each run record must be a JSON object.")
    required = (
        "case_id",
        "replicate",
        "attempt",
        "variant",
        "outcome",
        "run_id",
        "agent",
        "agent_version",
        "harness",
        "harness_version",
        "model",
        "model_version",
        "brief_sha256",
        "fixture_sha256",
        "tools_fingerprint",
        "source_revision",
        "skill_fingerprint",
        "budget_tokens",
        "operator_id",
        "run_log",
    )
    missing = [name for name in required if name not in record]
    if missing:
        names = ", ".join("run log" if name == "run_log" else name for name in missing)
        raise EvalError("Run record is missing: {}.".format(names))
    if (
        not isinstance(record["variant"], str)
        or record["variant"] not in {"baseline", "webfactory"}
    ):
        raise EvalError("Run variant must be baseline or webfactory.")
    if (
        isinstance(record["replicate"], bool)
        or not isinstance(record["replicate"], int)
        or record["replicate"] not in {1, 2, 3}
    ):
        raise EvalError("replicate must be exactly 1, 2, or 3.")
    if (
        isinstance(record["attempt"], bool)
        or not isinstance(record["attempt"], int)
        or record["attempt"] < 1
    ):
        raise EvalError("Attempt must be a positive integer.")
    if not isinstance(record["outcome"], str) or record["outcome"] not in {
        "completed",
        "failed",
    }:
        raise EvalError("Run outcome must be completed or failed.")
    for field in (
        "case_id",
        "run_id",
        "agent",
        "agent_version",
        "harness",
        "harness_version",
        "model",
        "model_version",
        "operator_id",
    ):
        if not isinstance(record[field], str) or not record[field].strip():
            raise EvalError("{} must be a non-empty string.".format(field))
    for field in (
        "brief_sha256",
        "fixture_sha256",
        "tools_fingerprint",
        "skill_fingerprint",
    ):
        if not isinstance(record[field], str) or not HASH.fullmatch(record[field]):
            raise EvalError("{} must be a SHA-256 hex digest.".format(field))
    if not isinstance(record["source_revision"], str) or not REVISION.fullmatch(
        record["source_revision"]
    ):
        raise EvalError("source_revision must be a full Git SHA or SHA-256 revision.")
    digests = _fixture_digests(record["case_id"])
    for field, expected_digest in digests.items():
        if record[field] != expected_digest:
            raise EvalError(
                "{} does not match the checked-in fictional fixture.".format(field)
            )
    if isinstance(record["budget_tokens"], bool) or not isinstance(record["budget_tokens"], int) or record["budget_tokens"] <= 0:
        raise EvalError("Token budget must be a positive integer.")
    log_path = _safe_file(artifact_root, record["run_log"], "Run log")
    try:
        log = json.loads(log_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvalError("Invalid run log JSON: {}".format(exc)) from exc
    if not isinstance(log, dict) or not (
        log.get("schema_version") == 1
        and log.get("run_id") == record["run_id"]
        and log.get("outcome") == record["outcome"]
    ):
        raise EvalError("Run log schema or run ID does not match the attempt.")

    if record["outcome"] == "failed":
        reason = record.get("failure_reason")
        if not isinstance(reason, str) or not reason.strip() or record.get("metrics") is not None:
            raise EvalError("Failed attempts require a reason and must not contain scores.")
        if log.get("failure_reason") != reason:
            raise EvalError("Run log failure reason does not match the attempt.")
        return log

    metrics = record.get("metrics")
    if not isinstance(metrics, dict):
        raise EvalError("Completed run metrics must be an object.")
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
            or reviewer_id == record["operator_id"]
            or value.get("independent") is not True
        ):
            raise EvalError("{} requires a declared independent reviewer distinct from the operator.".format(metric))
        _safe_evidence(artifact_root, value.get("evidence"), record, metric)

    for metric in ("elapsed_seconds", "input_tokens", "output_tokens"):
        value = metrics.get(metric)
        logged = log.get(metric)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or value < 0
            or not math.isfinite(value)
            or (metric != "elapsed_seconds" and not isinstance(value, int))
            or isinstance(logged, bool)
            or not isinstance(logged, (int, float))
            or not math.isclose(float(value), float(logged), rel_tol=0, abs_tol=1e-9)
        ):
            raise EvalError("{} must match a measured value in the raw run log.".format(metric))
    return log


def _mean(values):
    return round(sum(values) / len(values), 3) if values else None


def compare_records(records, artifact_root):
    root = Path(artifact_root).expanduser().resolve()
    if not root.is_dir():
        raise EvalError("Artifact directory must exist.")
    eval_root = Path(__file__).resolve().parents[1] / "evals"
    known_cases = {case["id"] for case in load_scenarios(eval_root)[0]}
    grouped = defaultdict(list)
    run_ids = set()
    for record in records:
        log = _validate_record(record, root)
        if record["case_id"] not in known_cases:
            raise EvalError("Unknown evaluation case: {}.".format(record["case_id"]))
        if record["run_id"] in run_ids:
            raise EvalError("Run IDs must be unique across all attempts.")
        run_ids.add(record["run_id"])
        key = (record["case_id"], record["replicate"], record["variant"])
        variant = record["variant"]
        if any(item["attempt"] == record["attempt"] for item in grouped[key]):
            raise EvalError(
                "Duplicate {} attempt for {} replicate {}.".format(variant, *key[:2])
            )
        grouped[key].append(record)
    if not grouped:
        raise EvalError("No paired run records were supplied.")

    completed = {}
    for key, attempts in grouped.items():
        successes = [attempt for attempt in attempts if attempt["outcome"] == "completed"]
        if len(successes) > 1:
            raise EvalError(
                "Multiple completed attempts make {} replicate {} incomparable.".format(
                    key[0], key[1]
                )
            )
        if successes:
            completed[key] = successes[0]

    pairs = []
    missing_runs = []
    for case_id in sorted(known_cases):
        for replicate in (1, 2, 3):
            baseline_key = (case_id, replicate, "baseline")
            treatment_key = (case_id, replicate, "webfactory")
            baseline = completed.get(baseline_key)
            treatment = completed.get(treatment_key)
            if baseline is None:
                missing_runs.append("{} replicate {} baseline".format(case_id, replicate))
            if treatment is None:
                missing_runs.append("{} replicate {} webfactory".format(case_id, replicate))
            if baseline is None or treatment is None:
                continue
            for field in PAIR_FIELDS:
                if baseline[field] != treatment[field]:
                    raise EvalError(
                        "Paired runs differ in {} for {} replicate {}.".format(
                            field, case_id, replicate
                        )
                    )
            for metric in METRICS:
                if (
                    baseline["metrics"][metric]["reviewer_id"]
                    != treatment["metrics"][metric]["reviewer_id"]
                ):
                    raise EvalError(
                        "Paired runs differ in reviewer for {} in {} replicate {}.".format(
                            metric, case_id, replicate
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

    failures = [
        {
            "run_id": record["run_id"],
            "case_id": record["case_id"],
            "replicate": record["replicate"],
            "variant": record["variant"],
            "attempt": record["attempt"],
            "outcome": "failed",
            "reason": record["failure_reason"],
        }
        for attempts in grouped.values()
        for record in attempts
        if record["outcome"] == "failed"
    ]
    attempts_report = [
        {
            "run_id": record["run_id"],
            "case_id": record["case_id"],
            "replicate": record["replicate"],
            "variant": record["variant"],
            "attempt": record["attempt"],
            "outcome": record["outcome"],
            "run_log_sha256": record["run_log"]["sha256"],
            "agent": record["agent"],
            "agent_version": record["agent_version"],
            "harness": record["harness"],
            "harness_version": record["harness_version"],
            "model": record["model"],
            "model_version": record["model_version"],
            "source_revision": record["source_revision"],
            "skill_fingerprint": record["skill_fingerprint"],
            "tools_fingerprint": record["tools_fingerprint"],
        }
        for record in sorted(
            (record for attempts in grouped.values() for record in attempts),
            key=lambda item: (
                item["case_id"],
                item["replicate"],
                item["variant"],
                item["attempt"],
            ),
        )
    ]
    complete = not missing_runs and not failures and len(pairs) == 9
    by_case = defaultdict(list)
    if complete:
        for baseline, treatment in pairs:
            by_case[baseline["case_id"]].append((baseline, treatment))
    return {
        "status": "COMPLETE" if complete else "INCOMPLETE",
        "attempt_count": len(attempts_report),
        "failed_attempts": len(failures),
        "attempts": attempts_report,
        "failed": failures,
        "paired_runs": len(pairs),
        "per_case": {
            case_id: summarize(case_pairs)
            for case_id, case_pairs in sorted(by_case.items())
        } if complete else {},
        "overall": summarize(pairs) if complete else None,
        "protocol": {
            "required_cases": sorted(known_cases),
            "required_replicates_per_case": 3,
            "required_completed_runs": 18,
            "missing_runs": missing_runs,
            "complete": complete,
        },
        "limitations": [
            "Hashes and JSON schemas establish record integrity, not factual truth or reviewer identity.",
            "Reviewer independence is a declared property and is not authenticated.",
            "The comparator does not inspect artifacts, verify review quality, or determine whether logs are truthful.",
            "All attempts are reported; incomplete or failed protocols do not emit quality deltas.",
        ],
    }


def validate_output_contract(
    text,
    schedule_requested=False,
    inspected_assets=(),
    approved_destinations=(),
):
    """Reject detectable estimates, guessed alt examples, and unapproved contacts."""
    if not isinstance(text, str):
        return ["Plan output must be text."]
    errors = []
    if not schedule_requested and TIME_ESTIMATE.search(text):
        errors.append("Plan contains an unrequested time estimate.")
    if not inspected_assets and ALT_EXAMPLE.search(text):
        errors.append("Plan gives alt text for images not recorded as inspected.")

    def normalize(value):
        value = re.sub(r"^(?:mailto:|tel:)", "", value.strip(), flags=re.IGNORECASE)
        return re.sub(r"[\s().-]", "", value).rstrip(".,;")

    approved = {normalize(value).casefold() for value in approved_destinations}
    found = set()
    for pattern in DESTINATIONS:
        found.update(
            match.groupdict().get("destination", match.group(0)).strip(".,;")
            for match in pattern.finditer(text)
        )
    for destination in sorted(found):
        if normalize(destination).casefold() not in approved:
            errors.append(
                "Plan contains an unapproved contact destination: {}.".format(
                    destination
                )
            )
    return errors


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
    contract = commands.add_parser(
        "contract", help="check detectable plan-output contract violations"
    )
    contract.add_argument("output", type=Path)
    contract.add_argument("--schedule-requested", action="store_true")
    contract.add_argument("--inspected-asset", action="append", default=[])
    contract.add_argument("--approved-destination", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            cases, robustness = load_scenarios(args.eval_dir)
            print(
                "Validated {} fictional cases and {} robustness scenarios; no model run or score is implied.".format(
                    len(cases), len(robustness)
                )
            )
        elif args.command == "compare":
            report = compare_records(read_records(args.records), args.artifacts)
            print(json.dumps(report, indent=2))
        else:
            try:
                output = args.output.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                raise EvalError("Cannot read plan output: {}".format(exc)) from exc
            errors = validate_output_contract(
                output,
                schedule_requested=args.schedule_requested,
                inspected_assets=args.inspected_asset,
                approved_destinations=args.approved_destination,
            )
            if errors:
                for error in errors:
                    print("WebFactory output contract: {}".format(error), file=sys.stderr)
                return 1
            print(
                "Output contract checks passed; factual accuracy is not verified."
            )
    except (EvalError, OSError) as exc:
        print("WebFactory eval: {}".format(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

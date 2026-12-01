#!/usr/bin/env python3
"""Track WebFactory phase evidence and guard production handoff."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


STATE_PATH = ".webfactory/STATE.json"
PHASES = {
    "brief": ["brief"],
    "research": ["client", "sources"],
    "benchmark": ["benchmark"],
    "strategy": ["product", "seo"],
    "design": ["design"],
    "build": ["implementation", "build_check", "release_manifest"],
    "refine": ["independent_review"],
    "qa": ["qa_report"],
    "deliver": ["handoff"],
}
QA_REQUIRED = {
    "build": "Build y dependencias",
    "cta_contact": "CTA y contacto",
    "navigation_forms": "Navegación, enlaces, formularios",
    "responsive": "Responsive 360/390/768/1024/1440",
    "keyboard_focus": "Teclado y foco",
    "accessibility": "Accesibilidad automática y manual",
    "seo": "SEO técnico y status codes",
    "claims_assets": "Claims, permisos de assets y datos",
    "privacy_security": "Privacidad, seguridad y secretos",
}
QA_OTHER_CHECKS = (
    ("impeccable", "Impeccable"),
    ("lighthouse_mobile", "Lighthouse móvil"),
)
QA_CHECKS = dict(QA_REQUIRED)
QA_CHECKS.update(QA_OTHER_CHECKS)
QA_STATUSES = {"PASS", "FAIL", "BLOCKED", "NOT RUN", "N/A"}
HASH = re.compile(r"^[0-9a-f]{64}$")
GENERIC_EVIDENCE = {"schema_version", "evidence_id", "recorded_at", "method", "summary"}


class GateError(ValueError):
    """A phase cannot pass its evidence gate."""


def default_state():
    return {
        "schema_version": 2,
        "phases": {
            name: {"status": "NOT RUN", "evidence": {}}
            for name in PHASES
        },
    }


def _root(path):
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise GateError("Project root must be an existing directory.")
    return root


def _reject_symlink_path(root, path):
    try:
        relative = path.relative_to(root)
    except ValueError:
        raise GateError("Evidence must be inside the project root.")
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise GateError("symlink paths are not accepted for state or evidence.")


def _project_file(root, relative):
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise GateError("Evidence must be inside the project root and use a relative path.")
    target = root / path
    _reject_symlink_path(root, target)
    try:
        resolved = target.resolve(strict=True)
    except OSError as exc:
        raise GateError("Evidence file is missing: {}".format(relative)) from exc
    _reject_symlink_path(root, resolved)
    if not resolved.is_file():
        raise GateError("Evidence is not a regular file: {}".format(relative))
    return resolved


def _file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_json(path, label):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError("Cannot read {} JSON: {}".format(label, exc)) from exc
    if not isinstance(value, dict):
        raise GateError("{} evidence must be a JSON object.".format(label))
    return value


def _valid_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).utcoffset() is not None
    except ValueError:
        return False


def _release_manifest_errors(root, manifest_path):
    try:
        manifest = _read_json(manifest_path, "release_manifest")
    except GateError as exc:
        return [str(exc)]
    if manifest.get("schema_version") != 1 or manifest.get("evidence_id") != "release_manifest":
        return ["Release manifest has an invalid schema or evidence ID."]
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        return ["Release manifest must list at least one release artifact."]
    seen = set()
    errors = []
    for item in files:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("path"), str)
            or not isinstance(item.get("sha256"), str)
            or not HASH.fullmatch(item["sha256"])
        ):
            errors.append("Release manifest entries require a relative path and SHA-256.")
            continue
        relative = item["path"]
        if relative in seen:
            errors.append("Release manifest contains duplicate path: {}.".format(relative))
            continue
        seen.add(relative)
        try:
            artifact = _project_file(root, relative)
            if artifact.stat().st_size == 0 or _file_digest(artifact) != item["sha256"]:
                errors.append("Release artifact is stale: {}.".format(relative))
        except (GateError, OSError) as exc:
            errors.append("Release artifact error: {}".format(exc))
    return errors


def _release_revision(root, evidence):
    item = evidence.get("release_manifest")
    if not isinstance(item, dict) or not isinstance(item.get("path"), str):
        raise GateError("Build requires a release manifest.")
    path = _project_file(root, item["path"])
    errors = _release_manifest_errors(root, path)
    if errors:
        raise GateError("; ".join(errors))
    return _file_digest(path)


def _evidence_content_errors(root, kind, path, release_revision=None):
    if kind == "qa_report":
        try:
            errors = validate_qa_report(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as exc:
            return ["Cannot read QA report: {}".format(exc)]
        if release_revision and _qa_report_revision(
            path.read_text(encoding="utf-8")
        ) != release_revision:
            errors.append("QA report is bound to a different release revision.")
        return errors
    if kind == "release_manifest":
        return _release_manifest_errors(root, path)
    try:
        record = _read_json(path, kind)
    except GateError as exc:
        return [str(exc)]

    if kind == "approval":
        required = (
            record.get("schema_version") == 1
            and record.get("evidence_id") == "approval"
            and record.get("decision") == "APPROVE"
            and record.get("scope") == "publish_release"
            and record.get("target") == "production"
            and record.get("revision") == release_revision
            and isinstance(record.get("approver"), str)
            and bool(record["approver"].strip())
            and _valid_timestamp(record.get("approved_at"))
        )
        return [] if required else [
            "Production approval must be an affirmative, dated, scoped record for the current release revision."
        ]

    if not (
        record.get("schema_version") == 1
        and record.get("evidence_id") == kind
        and _valid_timestamp(record.get("recorded_at"))
        and isinstance(record.get("method"), str)
        and bool(record["method"].strip())
        and isinstance(record.get("summary"), str)
        and bool(record["summary"].strip())
    ):
        return ["{} evidence has an invalid schema or evidence ID.".format(kind)]
    if kind in {"build_check", "independent_review", "handoff"}:
        if record.get("release_revision") != release_revision:
            return ["{} evidence is not bound to the current release revision.".format(kind)]
    return []


def _state_file(root):
    path = root / STATE_PATH
    _reject_symlink_path(root, path)
    if not path.is_file():
        raise GateError(
            "State file is missing; seed the project or run quality_gate.py init."
        )
    return path


def _load_state(root):
    try:
        state = json.loads(_state_file(root).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError("Cannot read .webfactory/STATE.json: {}".format(exc)) from exc
    if (
        not isinstance(state, dict)
        or state.get("schema_version") != 2
        or not isinstance(state.get("phases"), dict)
        or set(state["phases"]) != set(PHASES)
    ):
        raise GateError("Unsupported or invalid WebFactory state schema.")
    for phase in PHASES:
        if phase not in state["phases"]:
            raise GateError("State is missing phase: {}".format(phase))
        record = state["phases"][phase]
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("status"), str)
            or record.get("status") not in {"PASS", "NOT RUN", "RECORDED"}
            or not isinstance(record.get("evidence"), dict)
            or (record.get("status") == "RECORDED" and phase != "qa")
        ):
            raise GateError("Invalid state record for phase: {}".format(phase))
    return state


def init_state(project_root):
    root = Path(project_root).expanduser().resolve()
    if not root.is_dir():
        raise GateError("Project root must be an existing directory.")
    directory = root / ".webfactory"
    if directory.is_symlink():
        raise GateError("Refusing to initialize state through a symlink.")
    directory.mkdir(exist_ok=True)
    target = directory / "STATE.json"
    if target.exists() or target.is_symlink():
        raise GateError("Refusing to overwrite existing .webfactory/STATE.json.")
    with target.open("x", encoding="utf-8") as state_file:
        json.dump(default_state(), state_file, indent=2)
        state_file.write("\n")
    return target


def _evidence_errors(root, phase, record, release_revision=None):
    errors = []
    evidence = record.get("evidence")
    if not isinstance(evidence, dict):
        return ["{} has no evidence map.".format(phase)]
    required = set(PHASES[phase])
    allowed = required | ({"approval"} if phase == "deliver" else set())
    for kind in required - set(evidence):
        errors.append("{} is missing required evidence: {}.".format(phase, kind))
    for kind in set(evidence) - allowed:
        errors.append("{} has unknown evidence ID: {}.".format(phase, kind))

    expected_revision = release_revision or record.get("release_revision")
    if phase == "build" and "release_manifest" in evidence:
        try:
            expected_revision = _release_revision(root, evidence)
            if record.get("release_revision") != expected_revision:
                errors.append("Build release revision does not match its manifest.")
        except GateError as exc:
            errors.append(str(exc))

    for kind, item in evidence.items():
        if (
            not isinstance(kind, str)
            or not isinstance(item, dict)
            or not isinstance(item.get("path"), str)
            or not item.get("path")
            or not isinstance(item.get("sha256"), str)
            or not HASH.fullmatch(item.get("sha256", ""))
        ):
            errors.append("{} has invalid evidence record: {}.".format(phase, kind))
            continue
        try:
            path = _project_file(root, item["path"])
            if path.stat().st_size == 0 or _file_digest(path) != item["sha256"]:
                errors.append(
                    "{} evidence is stale: {}.".format(phase, item["path"])
                )
                continue
            errors.extend(
                _evidence_content_errors(root, kind, path, expected_revision)
            )
        except (GateError, OSError) as exc:
            errors.append("{} evidence error: {}".format(phase, exc))
    if phase == "qa" and record.get("status") == "PASS":
        item = evidence.get("qa_report")
        if isinstance(item, dict) and isinstance(item.get("path"), str):
            try:
                report_path = _project_file(root, item["path"])
                statuses = qa_statuses(report_path.read_text(encoding="utf-8"))
                for check_id in QA_REQUIRED:
                    if statuses.get(check_id, {}).get("status") != "PASS":
                        errors.append(
                            "QA phase is PASS without required check {} passing.".format(
                                check_id
                            )
                        )
            except (GateError, OSError, UnicodeError) as exc:
                errors.append("Cannot validate QA readiness: {}".format(exc))
    return errors


def _state_consistency_errors(state):
    errors = []
    incomplete = False
    phases = state["phases"]
    build_revision = phases["build"].get("release_revision")
    for phase in PHASES:
        record = phases[phase]
        status = record["status"]
        if status == "NOT RUN":
            incomplete = True
            if record["evidence"]:
                errors.append("{} is NOT RUN but contains evidence.".format(phase))
        elif status == "RECORDED":
            incomplete = True
            if phase != "qa":
                errors.append("Only QA may have RECORDED status.")
        elif incomplete:
            errors.append(
                "{} is PASS despite an incomplete prerequisite.".format(phase)
            )

        if phase in {"refine", "qa", "deliver"} and status != "NOT RUN":
            if not HASH.fullmatch(str(build_revision or "")):
                errors.append("{} has no completed build release revision.".format(phase))
            elif record.get("release_revision") != build_revision:
                errors.append("{} is bound to a different release revision.".format(phase))

    delivery = phases["deliver"]
    if delivery["status"] == "PASS":
        target = delivery.get("deployment_target")
        if not isinstance(target, str) or target not in {
            "local",
            "staging",
            "production",
        }:
            errors.append("Completed delivery has an invalid target.")
        if target == "production" and "approval" not in delivery["evidence"]:
            errors.append("Production delivery has no recorded approval evidence.")
        if target != "production" and "approval" in delivery["evidence"]:
            errors.append("Production approval evidence cannot authorize another target.")
    return errors


def validate_project(project_root):
    root = _root(project_root)
    state = _load_state(root)
    errors = _state_consistency_errors(state)
    for phase in PHASES:
        record = state["phases"][phase]
        if record.get("status") not in {"PASS", "RECORDED"}:
            continue
        errors.extend(
            _evidence_errors(
                root,
                phase,
                record,
                state["phases"]["build"].get("release_revision"),
            )
        )
    return errors


def next_phase(project_root):
    root = _root(project_root)
    state = _load_state(root)
    consistency_errors = _state_consistency_errors(state)
    if consistency_errors:
        return {
            "phase": next(
                (phase for phase in PHASES if state["phases"][phase]["status"] != "PASS"),
                "brief",
            ),
            "stale": False,
            "reason": consistency_errors[0],
        }
    for phase, required in PHASES.items():
        record = state["phases"][phase]
        if record.get("status") != "PASS":
            if record.get("status") == "RECORDED":
                return {
                    "phase": phase,
                    "stale": False,
                    "reason": "report recorded; release checks have not passed",
                }
            return {
                "phase": phase,
                "stale": False,
                "reason": "phase is not complete",
            }
        errors = _evidence_errors(
            root,
            phase,
            record,
            state["phases"]["build"].get("release_revision"),
        )
        if errors:
            return {"phase": phase, "stale": True, "reason": errors[0]}
    return {"phase": None, "stale": False, "reason": "all phases are complete"}


def _qa_report_revision(report):
    if not isinstance(report, str):
        return None
    match = re.search(r"(?m)^Release revision:\s*([0-9a-f]{64})\s*$", report)
    return match.group(1) if match else None


def _qa_table(report):
    if not isinstance(report, str):
        return {}, ["QA report must be text."]
    table_lines = [line for line in report.splitlines() if line.strip().startswith("|")]
    header_index = next(
        (
            index for index, line in enumerate(table_lines)
            if [cell.strip().casefold() for cell in line.strip().strip("|").split("|")][:1]
            == ["id"]
        ),
        None,
    )
    if header_index is None:
        return {}, ["QA report has no check table with stable IDs."]
    headers = [
        cell.strip().casefold()
        for cell in table_lines[header_index].strip().strip("|").split("|")
    ]
    aliases = {
        "id": ("id", "check id"),
        "label": ("check", "label"),
        "status": ("estado", "status"),
        "date_environment": ("fecha / entorno", "date / environment"),
        "method": ("método / comando", "metodo / comando", "method / command"),
        "evidence": ("evidencia / resultado", "evidence / result"),
        "action": ("bloqueante / acción", "bloqueante / accion", "blocker / action"),
    }
    indexes = {}
    errors = []
    for field, names in aliases.items():
        matches = [index for index, header in enumerate(headers) if header in names]
        if len(matches) != 1:
            errors.append("QA report requires one {} column.".format(field))
        else:
            indexes[field] = matches[0]
    statuses = {}
    if errors:
        return statuses, errors
    for line in table_lines[header_index + 1:]:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or all(set(cell) <= {"-", ":"} for cell in cells):
            continue
        if len(cells) != len(headers):
            errors.append("QA row has the wrong number of columns.")
            continue
        check_id = cells[indexes["id"]].casefold()
        if check_id in statuses:
            errors.append("Duplicate QA check ID: {}.".format(check_id))
            continue
        if check_id not in QA_CHECKS:
            errors.append("Unknown QA check ID: {}.".format(check_id))
            continue
        label = cells[indexes["label"]]
        if label.casefold() != QA_CHECKS[check_id].casefold():
            errors.append("QA check label does not match stable ID: {}.".format(check_id))
        statuses[check_id] = {
            "id": check_id,
            "label": label,
            "status": cells[indexes["status"]].upper(),
            "date_environment": cells[indexes["date_environment"]],
            "method": cells[indexes["method"]],
            "evidence": cells[indexes["evidence"]],
            "action": cells[indexes["action"]],
        }
    return statuses, errors


def qa_statuses(report):
    return _qa_table(report)[0]


def validate_qa_report(report):
    statuses, errors = _qa_table(report)
    if not isinstance(report, str):
        return errors
    if not _qa_report_revision(report):
        errors.append("QA report must name the 64-character release revision.")
    for check_id in QA_CHECKS:
        if check_id not in statuses:
            errors.append("QA report is missing check ID: {}.".format(check_id))
    for check_id, row in statuses.items():
        if row["status"] not in QA_STATUSES:
            errors.append("QA check has an invalid status: {}.".format(check_id))
        elif row["status"] == "PASS":
            if not row["date_environment"] or not row["method"] or not row["evidence"]:
                errors.append(
                    "PASS requires date/environment, method, and evidence: {}.".format(
                        check_id
                    )
                )
        elif not row["evidence"] or not row["action"]:
            errors.append(
                "{} requires a recorded reason and action: {}.".format(
                    row["status"], check_id
                )
            )
    return errors


def _production_qa_errors(root, state):
    qa_record = state["phases"]["qa"]
    if qa_record["status"] != "PASS":
        return ["Production requires QA release checks to pass."]
    errors = _evidence_errors(
        root,
        "qa",
        qa_record,
        state["phases"]["build"].get("release_revision"),
    )
    if errors:
        return errors
    report_path = _project_file(root, qa_record["evidence"]["qa_report"]["path"])
    try:
        report = report_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return ["Cannot read QA report: {}".format(exc)]
    statuses = qa_statuses(report)
    for check_id in QA_REQUIRED:
        row = statuses.get(check_id)
        if not row or row["status"] != "PASS":
            errors.append(
                "Production blocked by required QA check {}: {}.".format(
                    check_id, row["status"] if row else "missing"
                )
            )
    return errors


def _parse_evidence(root, evidence, phase, target=None):
    if not isinstance(evidence, dict):
        raise GateError("Evidence must be a map of evidence kind to project-relative path.")
    if any(not isinstance(kind, str) or not kind for kind in evidence):
        raise GateError("Evidence IDs must be non-empty strings.")
    required = set(PHASES[phase])
    allowed = required | (
        {"approval"} if phase == "deliver" and target == "production" else set()
    )
    unexpected = set(evidence) - allowed
    if unexpected:
        raise GateError(
            "{} has unexpected evidence IDs: {}.".format(
                phase, ", ".join(sorted(unexpected))
            )
        )
    result = {}
    for kind, relative in evidence.items():
        if not isinstance(kind, str) or not kind or not isinstance(relative, str):
            raise GateError("Evidence kinds and paths must be non-empty strings.")
        path = _project_file(root, relative)
        if path.stat().st_size == 0:
            raise GateError("Evidence file is empty: {}".format(relative))
        result[kind] = {
            "path": Path(relative).as_posix(),
            "sha256": _file_digest(path),
        }
    return result


def _write_state(root, state):
    directory = root / ".webfactory"
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(directory),
            prefix=".STATE.",
            delete=False,
        ) as output:
            temporary = Path(output.name)
            json.dump(state, output, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(str(temporary), str(_state_file(root)))
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def complete_phase(project_root, phase, evidence, deployment_target=None):
    root = _root(project_root)
    if not isinstance(phase, str) or phase not in PHASES:
        raise GateError("Unknown phase: {}".format(phase))
    if phase != "deliver" and deployment_target is not None:
        raise GateError("A deployment target only applies to the deliver phase.")
    state = _load_state(root)
    consistency_errors = _state_consistency_errors(state)
    if consistency_errors:
        raise GateError("; ".join(consistency_errors))
    phase_names = list(PHASES)
    current_index = phase_names.index(phase)
    for dependency in phase_names[:current_index]:
        record = state["phases"][dependency]
        errors = (
            ["{} is not complete.".format(dependency)]
            if record.get("status") != "PASS"
            else _evidence_errors(
                root,
                dependency,
                record,
                state["phases"]["build"].get("release_revision"),
            )
        )
        if errors:
            raise GateError(
                "Cannot complete {}: prerequisite {} is incomplete or stale.".format(
                    phase, dependency
                )
            )

    target = deployment_target or "staging" if phase == "deliver" else None
    if phase == "deliver" and target not in {"local", "staging", "production"}:
        raise GateError("Delivery target must be local, staging, or production.")
    parsed = _parse_evidence(root, evidence, phase, target)
    missing = set(PHASES[phase]) - set(parsed)
    if missing:
        raise GateError(
            "{} requires evidence: {}.".format(phase, ", ".join(sorted(missing)))
        )
    if phase == "deliver" and target == "production" and "approval" not in parsed:
        raise GateError("Production requires structured approval evidence.")

    release_revision = (
        _release_revision(root, parsed)
        if phase == "build"
        else state["phases"]["build"].get("release_revision")
    )
    if phase == "deliver" and target != "production" and "approval" in parsed:
        raise GateError("Production approval evidence cannot be used for another target.")

    phase_status = "PASS"
    if phase == "qa":
        report_path = _project_file(root, parsed["qa_report"]["path"])
        report = report_path.read_text(encoding="utf-8")
        statuses = qa_statuses(report)
        if any(
            statuses.get(check_id, {}).get("status") != "PASS"
            for check_id in QA_REQUIRED
        ):
            phase_status = "RECORDED"

    result = {
        "status": phase_status,
        "evidence": parsed,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if phase == "build":
        result["release_revision"] = release_revision
    elif phase in {"refine", "qa", "deliver"}:
        result["release_revision"] = release_revision

    evidence_errors = _evidence_errors(root, phase, result, release_revision)
    if evidence_errors:
        raise GateError("; ".join(evidence_errors))

    if phase == "deliver" and target == "production":
        qa_errors = _production_qa_errors(root, state)
        if qa_errors:
            raise GateError("; ".join(qa_errors))
    state["phases"][phase] = result
    if phase == "deliver":
        result["deployment_target"] = target
    for downstream in phase_names[current_index + 1 :]:
        state["phases"][downstream] = {"status": "NOT RUN", "evidence": {}}
    _write_state(root, state)
    return state["phases"][phase]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create state without overwriting existing files")
    commands.add_parser("status", help="show phase state and resume point")
    commands.add_parser("next", help="show the earliest incomplete or stale phase")
    commands.add_parser("validate", help="validate recorded evidence digests")
    complete = commands.add_parser("complete", help="record evidence for a phase")
    complete.add_argument("phase", choices=PHASES)
    complete.add_argument(
        "--evidence",
        action="append",
        default=[],
        metavar="KIND=PATH",
        help="project-relative evidence path; repeat for each required item",
    )
    complete.add_argument(
        "--target", choices=("local", "staging", "production")
    )
    args = parser.parse_args(argv)
    try:
        root = Path(args.project_root).expanduser().resolve()
        if args.command == "init":
            print("Created {}".format(init_state(root)))
        elif args.command == "status":
            state = _load_state(_root(root))
            next_item = next_phase(root)
            for phase, record in state["phases"].items():
                status = record.get("status", "INVALID")
                if next_item["phase"] == phase and next_item["stale"]:
                    status = "STALE"
                print("{}: {}".format(phase, status))
            print("Next: {}".format(next_item["phase"] or "complete"))
        elif args.command == "next":
            result = next_phase(root)
            print("{} — {}".format(result["phase"] or "complete", result["reason"]))
        elif args.command == "validate":
            errors = validate_project(root)
            if errors:
                for error in errors:
                    print(error, file=sys.stderr)
                return 1
            print(
                "Recorded evidence schemas and digests are internally consistent; "
                "factual claims are not verified."
            )
        else:
            evidence = {}
            for item in args.evidence:
                if "=" not in item:
                    raise GateError("Evidence must use KIND=PATH.")
                kind, path = item.split("=", 1)
                if not kind or kind in evidence:
                    raise GateError("Evidence kinds must be non-empty and unique.")
                evidence[kind] = path
            result = complete_phase(root, args.phase, evidence, args.target)
            print(
                "{}: {}. No deployment was performed.".format(
                    args.phase, result["status"]
                )
            )
    except (GateError, OSError, ValueError) as exc:
        print("WebFactory gate: {}".format(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

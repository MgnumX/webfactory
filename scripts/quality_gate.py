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
    "build": ["implementation", "build_check"],
    "refine": ["independent_review"],
    "qa": ["qa_report"],
    "deliver": ["handoff"],
}
QA_REQUIRED = (
    "Build y dependencias",
    "CTA y contacto",
    "Navegación, enlaces, formularios",
    "Responsive 360/390/768/1024/1440",
    "Teclado y foco",
    "Accesibilidad automática y manual",
    "SEO técnico y status codes",
    "Claims, permisos de assets y datos",
    "Privacidad, seguridad y secretos",
)
QA_OTHER_CHECKS = (
    "Impeccable",
    "Lighthouse móvil",
    "Aprobación del cliente",
    "Verificación producción",
)
QA_CHECKS = QA_REQUIRED + QA_OTHER_CHECKS
QA_STATUSES = {"PASS", "FAIL", "BLOCKED", "NOT RUN", "N/A"}
PRODUCTION_ONLY = {"aprobación del cliente", "verificación producción"}


class GateError(ValueError):
    """A phase cannot pass its evidence gate."""


def default_state():
    return {
        "schema_version": 1,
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
        or state.get("schema_version") != 1
        or not isinstance(state.get("phases"), dict)
    ):
        raise GateError("Unsupported or invalid WebFactory state schema.")
    for phase in PHASES:
        if phase not in state["phases"]:
            raise GateError("State is missing phase: {}".format(phase))
        record = state["phases"][phase]
        if (
            not isinstance(record, dict)
            or record.get("status") not in {"PASS", "NOT RUN"}
            or not isinstance(record.get("evidence"), dict)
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


def _evidence_errors(root, phase, record):
    errors = []
    evidence = record.get("evidence")
    if not isinstance(evidence, dict):
        return ["{} has no evidence map.".format(phase)]
    for kind in PHASES[phase]:
        item = evidence.get(kind)
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("path"), str)
            or not item.get("path")
            or not isinstance(item.get("sha256"), str)
        ):
            errors.append("{} is missing required evidence: {}.".format(phase, kind))
            continue
        try:
            path = _project_file(root, item["path"])
            if path.stat().st_size == 0 or _file_digest(path) != item["sha256"]:
                errors.append(
                    "{} evidence is stale: {}.".format(phase, item["path"])
                )
        except (GateError, OSError) as exc:
            errors.append("{} evidence error: {}".format(phase, exc))
    return errors


def validate_project(project_root):
    root = _root(project_root)
    state = _load_state(root)
    errors = []
    for phase in PHASES:
        record = state["phases"][phase]
        if record.get("status") != "PASS":
            continue
        errors.extend(_evidence_errors(root, phase, record))
        if errors:
            break
    return errors


def next_phase(project_root):
    root = _root(project_root)
    state = _load_state(root)
    for phase, required in PHASES.items():
        record = state["phases"][phase]
        if record.get("status") != "PASS":
            return {
                "phase": phase,
                "stale": False,
                "reason": "phase is not complete",
            }
        errors = _evidence_errors(root, phase, record)
        if errors:
            return {"phase": phase, "stale": True, "reason": errors[0]}
    return {"phase": None, "stale": False, "reason": "all phases are complete"}


def qa_statuses(report):
    if not isinstance(report, str):
        return {}
    headers = []
    for line in report.splitlines():
        if line.strip().startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells and cells[0].casefold() == "check":
                headers = [cell.casefold() for cell in cells]
                break
    if not headers:
        return {}
    statuses = {}
    for line in report.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and cells[0].casefold() == "check":
            continue
        if not cells or set(cells[0]) <= {"-", ":"}:
            continue
        if len(cells) < 5:
            continue

        def column(names, fallback):
            if headers:
                for index, header in enumerate(headers):
                    if any(
                        header == name or header.startswith(name + " ")
                        for name in names
                    ):
                        return cells[index] if index < len(cells) else ""
                return ""
            return cells[fallback] if fallback < len(cells) else ""

        statuses[cells[0].casefold()] = {
            "label": cells[0],
            "status": column(("estado", "status"), 1).upper(),
            "date_environment": column(
                ("fecha", "date", "entorno", "environment"), -1
            ),
            "method": column(("método", "metodo", "method"), 2),
            "evidence": column(
                ("evidencia", "evidence", "resultado", "result"), 3
            ),
            "blocker": column(
                ("bloqueante", "blocker", "acción", "accion"), 4
            ).casefold(),
        }
    return statuses


def validate_qa_report(report):
    if not isinstance(report, str):
        return ["QA report must be text."]
    statuses = qa_statuses(report)
    errors = []
    if not statuses:
        return ["QA report has no check table."]
    headers = []
    for line in report.splitlines():
        if line.strip().startswith("|"):
            cells = [cell.strip().casefold() for cell in line.strip().strip("|").split("|")]
            if cells and cells[0] == "check":
                headers = cells
                break
    required_columns = {
        "Estado": ("estado", "status"),
        "Fecha / entorno": ("fecha", "date", "environment"),
        "Método / comando": ("método", "metodo", "method"),
        "Evidencia / resultado": ("evidencia", "evidence", "resultado"),
        "Bloqueante / acción": ("bloqueante", "blocker", "acción", "accion"),
    }
    for label, aliases in required_columns.items():
        if not any(
            header == alias or header.startswith(alias + " ")
            for header in headers
            for alias in aliases
        ):
            errors.append("QA report is missing column: {}.".format(label))
    for label in QA_CHECKS:
        if label.casefold() not in statuses:
            errors.append("QA report is missing check: {}.".format(label))
    for label, row in statuses.items():
        if not row["blocker"]:
            errors.append("QA check is missing blocker/action: {}.".format(row["label"]))
        if row["status"] not in QA_STATUSES:
            errors.append("QA check has an invalid status: {}.".format(row["label"]))
        elif row["status"] == "PASS":
            if not row["date_environment"] or not row["method"] or not row["evidence"]:
                errors.append(
                    "PASS requires date/environment, method, and evidence: {}.".format(
                        row["label"]
                    )
                )
        elif row["status"] == "N/A":
            if not row["evidence"]:
                errors.append("N/A requires a reason: {}.".format(row["label"]))
        elif not row["method"] and not row["evidence"]:
            errors.append(
                "{} requires a reason or evidence: {}.".format(
                    row["status"], row["label"]
                )
            )
    return errors


def _production_qa_errors(root, state):
    errors = []
    qa_record = state["phases"]["qa"]
    errors.extend(_evidence_errors(root, "qa", qa_record))
    if errors:
        return errors
    report_path = _project_file(root, qa_record["evidence"]["qa_report"]["path"])
    try:
        report = report_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return ["Cannot read QA report: {}".format(exc)]
    errors.extend(validate_qa_report(report))
    statuses = qa_statuses(report)
    for label, row in statuses.items():
        is_blocking = row["blocker"].startswith(("sí", "si", "yes", "true"))
        if (
            is_blocking
            and label not in PRODUCTION_ONLY
            and row["status"] != "PASS"
        ):
            errors.append(
                "Production blocked by {}: {}.".format(row["label"], row["status"])
            )
    approval = statuses.get("aprobación del cliente")
    if not approval or approval["status"] != "PASS":
        errors.append("Production requires a PASS client-approval QA check.")
    return errors


def _parse_evidence(root, evidence):
    if not isinstance(evidence, dict):
        raise GateError("Evidence must be a map of evidence kind to project-relative path.")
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
    phase_names = list(PHASES)
    current_index = phase_names.index(phase)
    for dependency in phase_names[:current_index]:
        record = state["phases"][dependency]
        errors = (
            ["{} is not complete.".format(dependency)]
            if record.get("status") != "PASS"
            else _evidence_errors(root, dependency, record)
        )
        if errors:
            raise GateError(
                "Cannot complete {}: prerequisite {} is incomplete or stale.".format(
                    phase, dependency
                )
            )

    parsed = _parse_evidence(root, evidence)
    missing = set(PHASES[phase]) - set(parsed)
    if missing:
        raise GateError(
            "{} requires evidence: {}.".format(phase, ", ".join(sorted(missing)))
        )

    if phase == "qa":
        report_path = _project_file(root, parsed["qa_report"]["path"])
        try:
            report = report_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise GateError("Cannot read QA report: {}".format(exc)) from exc
        qa_errors = validate_qa_report(report)
        if qa_errors:
            raise GateError("Invalid QA report: {}".format("; ".join(qa_errors)))

    if phase == "deliver":
        target = deployment_target or "staging"
        if target not in {"local", "staging", "production"}:
            raise GateError("Delivery target must be local, staging, or production.")
        if target == "production":
            if "approval" not in parsed:
                raise GateError("Production delivery requires approval evidence.")
            approval_path = _project_file(root, parsed["approval"]["path"])
            try:
                approval_text = approval_path.read_text(encoding="utf-8").casefold()
            except (OSError, UnicodeError) as exc:
                raise GateError("Cannot read approval evidence: {}".format(exc)) from exc
            if not re.search(r"approved|aprobado", approval_text) or not re.search(
                r"production|producci[oó]n", approval_text
            ):
                raise GateError(
                    "Approval evidence must explicitly record production approval."
                )
            qa_errors = _production_qa_errors(root, state)
            if qa_errors:
                raise GateError("; ".join(qa_errors))

    state["phases"][phase] = {
        "status": "PASS",
        "evidence": parsed,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if phase == "deliver":
        state["phases"][phase]["deployment_target"] = target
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
            print("Recorded evidence digests are valid.")
        else:
            evidence = {}
            for item in args.evidence:
                if "=" not in item:
                    raise GateError("Evidence must use KIND=PATH.")
                kind, path = item.split("=", 1)
                if not kind or kind in evidence:
                    raise GateError("Evidence kinds must be non-empty and unique.")
                evidence[kind] = path
            complete_phase(root, args.phase, evidence, args.target)
            print(
                "Recorded {} evidence. No deployment was performed.".format(
                    args.phase
                )
            )
    except (GateError, OSError, ValueError) as exc:
        print("WebFactory gate: {}".format(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

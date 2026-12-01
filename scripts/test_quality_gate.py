import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from quality_gate import (
    GateError,
    complete_phase,
    default_state,
    next_phase,
    validate_project,
    validate_qa_report,
)


def make_project(testcase):
    temporary = tempfile.TemporaryDirectory()
    testcase.addCleanup(temporary.cleanup)
    root = Path(temporary.name)
    (root / ".webfactory").mkdir()
    (root / ".webfactory/STATE.json").write_text(
        json.dumps(default_state(), indent=2), encoding="utf-8"
    )
    return root


QA_ROWS = (
    ("build", "Build y dependencias"),
    ("cta_contact", "CTA y contacto"),
    ("navigation_forms", "Navegación, enlaces, formularios"),
    ("responsive", "Responsive 360/390/768/1024/1440"),
    ("keyboard_focus", "Teclado y foco"),
    ("accessibility", "Accesibilidad automática y manual"),
    ("seo", "SEO técnico y status codes"),
    ("claims_assets", "Claims, permisos de assets y datos"),
    ("privacy_security", "Privacidad, seguridad y secretos"),
    ("impeccable", "Impeccable"),
    ("lighthouse_mobile", "Lighthouse móvil"),
)
DEFAULT_REVISION = "a" * 64


def write_evidence(root, phase, kind, contents=None, release_revision=None):
    suffix = ".md" if kind == "qa_report" else ".json"
    path = root / ".webfactory/evidence" / f"{phase}-{kind}{suffix}"
    path.parent.mkdir(parents=True, exist_ok=True)
    if contents is None:
        contents = {
            "schema_version": 1,
            "evidence_id": kind,
            "recorded_at": "2026-12-01T12:00:00+00:00",
            "method": "synthetic unit-test record",
            "summary": "synthetic evidence record; not a factual verification",
        }
        if kind in {"build_check", "independent_review", "handoff"}:
            if release_revision is None:
                manifest_path = root / ".webfactory/evidence/build-release_manifest.json"
                release_revision = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
            contents["release_revision"] = release_revision
        contents = json.dumps(contents, indent=2)
    elif isinstance(contents, dict):
        contents = json.dumps(contents, indent=2)
    path.write_text(contents, encoding="utf-8")
    return path.relative_to(root).as_posix()


def release_revision(root):
    manifest = root / ".webfactory/evidence/build-release_manifest.json"
    return hashlib.sha256(manifest.read_bytes()).hexdigest()


def valid_qa_report(revision=DEFAULT_REVISION):
    rows = "\n".join(
        f"| {check_id} | {label} | PASS | date/env | run | evidence.md | No |"
        for check_id, label in QA_ROWS
    )
    return (
        "# Informe QA\n\n"
        f"Release revision: {revision}\n\n"
        "| ID | Check | Estado | Fecha / entorno | Método / comando | Evidencia / resultado | Bloqueante / acción |\n"
        "|---|---|---|---|---|---|---|\n"
        f"{rows}\n"
    )


def approval_record(root, **overrides):
    record = {
        "schema_version": 1,
        "evidence_id": "approval",
        "decision": "APPROVE",
        "scope": "publish_release",
        "target": "production",
        "revision": release_revision(root),
        "approved_at": "2026-12-01T13:00:00+00:00",
        "approver": "declared-test-approver",
    }
    record.update(overrides)
    return record


def complete_to_qa(root):
    requirements = {
        "brief": ["brief"],
        "research": ["client", "sources"],
        "benchmark": ["benchmark"],
        "strategy": ["product", "seo"],
        "design": ["design"],
        "build": ["implementation", "build_check", "release_manifest"],
        "refine": ["independent_review"],
        "qa": ["qa_report"],
    }
    release_artifact = root / "dist/index.html"
    release_artifact.parent.mkdir(parents=True, exist_ok=True)
    release_artifact.write_text("synthetic build output", encoding="utf-8")
    manifest_record = {
        "schema_version": 1,
        "evidence_id": "release_manifest",
        "files": [
            {
                "path": "dist/index.html",
                "sha256": hashlib.sha256(release_artifact.read_bytes()).hexdigest(),
            }
        ],
    }
    manifest_path = write_evidence(
        root, "build", "release_manifest", manifest_record
    )
    current_revision = release_revision(root)
    for phase, kinds in requirements.items():
        evidence = {}
        for kind in kinds:
            if kind == "release_manifest":
                evidence[kind] = manifest_path
            else:
                content = (
                    valid_qa_report(current_revision) if kind == "qa_report" else None
                )
                evidence[kind] = write_evidence(
                    root,
                    phase,
                    kind,
                    content,
                    release_revision=current_revision,
                )
        complete_phase(root, phase, evidence)


class QualityGateTests(unittest.TestCase):
    def test_fresh_project_is_valid_and_resumes_at_brief(self):
        root = make_project(self)
        self.assertEqual(validate_project(root), [])
        self.assertEqual(next_phase(root)["phase"], "brief")

    def test_phase_cannot_pass_without_required_evidence(self):
        root = make_project(self)
        with self.assertRaisesRegex(GateError, "brief"):
            complete_phase(root, "brief", {})

    def test_empty_file_is_not_evidence(self):
        root = make_project(self)
        evidence = root / ".webfactory/evidence/empty.md"
        evidence.parent.mkdir(parents=True)
        evidence.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(GateError, "empty"):
            complete_phase(
                root, "brief", {"brief": ".webfactory/evidence/empty.md"}
            )

    def test_pass_records_hashes_and_changed_evidence_becomes_stale(self):
        root = make_project(self)
        evidence = write_evidence(root, "brief", "brief")
        complete_phase(root, "brief", {"brief": evidence})
        self.assertEqual(validate_project(root), [])

        (root / evidence).write_text("changed after completion", encoding="utf-8")
        self.assertTrue(any("stale" in error.lower() for error in validate_project(root)))
        self.assertEqual(next_phase(root)["phase"], "brief")

    def test_downstream_phase_cannot_pass_before_dependencies(self):
        root = make_project(self)
        client = write_evidence(root, "research", "client")
        sources = write_evidence(root, "research", "sources")
        with self.assertRaisesRegex(GateError, "brief"):
            complete_phase(root, "research", {"client": client, "sources": sources})

    def test_evidence_cannot_escape_project_root(self):
        root = make_project(self)
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / "proof.md"
            external.write_text("evidence", encoding="utf-8")
            with self.assertRaisesRegex(GateError, "inside"):
                complete_phase(root, "brief", {"brief": str(external)})

    def test_symlink_evidence_is_rejected(self):
        root = make_project(self)
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / "proof.md"
            external.write_text("evidence", encoding="utf-8")
            link = root / ".webfactory/evidence.md"
            link.symlink_to(external)
            with self.assertRaisesRegex(GateError, "symlink"):
                complete_phase(
                    root, "brief", {"brief": ".webfactory/evidence.md"}
                )

    def test_production_delivery_requires_approval_evidence(self):
        root = make_project(self)
        complete_to_qa(root)
        handoff = write_evidence(root, "deliver", "handoff")
        with self.assertRaisesRegex(GateError, "approval"):
            complete_phase(
                root,
                "deliver",
                {"handoff": handoff},
                deployment_target="production",
            )

    def test_production_delivery_passes_with_scoped_approval_evidence(self):
        root = make_project(self)
        complete_to_qa(root)
        handoff = write_evidence(root, "deliver", "handoff")
        approval = write_evidence(
            root, "deliver", "approval", approval_record(root)
        )
        complete_phase(
            root,
            "deliver",
            {"handoff": handoff, "approval": approval},
            deployment_target="production",
        )
        self.assertEqual(validate_project(root), [])

    def test_production_is_blocked_when_a_release_check_was_not_run(self):
        root = make_project(self)
        complete_to_qa(root)
        report_path = root / ".webfactory/evidence/qa-qa_report.md"
        report = valid_qa_report(release_revision(root)).replace(
            "| cta_contact | CTA y contacto | PASS | date/env | run | evidence.md | No |",
            "| cta_contact | CTA y contacto | NOT RUN | date/env | run | browser unavailable | No |",
        )
        report_path.write_text(report, encoding="utf-8")
        complete_phase(
            root,
            "qa",
            {"qa_report": ".webfactory/evidence/qa-qa_report.md"},
        )
        handoff = write_evidence(root, "deliver", "handoff")
        approval = write_evidence(root, "deliver", "approval", approval_record(root))
        with self.assertRaisesRegex(GateError, "prerequisite qa"):
            complete_phase(
                root,
                "deliver",
                {"handoff": handoff, "approval": approval},
                deployment_target="production",
            )

    def test_required_qa_status_cannot_be_downgraded_by_blocker_cell(self):
        for status in ("FAIL", "BLOCKED", "NOT RUN", "N/A"):
            with self.subTest(status=status):
                root = make_project(self)
                complete_to_qa(root)
                report_path = root / ".webfactory/evidence/qa-qa_report.md"
                report_path.write_text(
                    valid_qa_report(release_revision(root)).replace(
                        "| cta_contact | CTA y contacto | PASS | date/env | run | evidence.md | No |",
                        "| cta_contact | CTA y contacto | {} | date/env | run | blocked CTA | No |".format(status),
                    ),
                    encoding="utf-8",
                )
                result = complete_phase(
                    root,
                    "qa",
                    {"qa_report": ".webfactory/evidence/qa-qa_report.md"},
                )
                self.assertEqual(result["status"], "RECORDED")
                self.assertEqual(next_phase(root)["phase"], "qa")

    def test_all_not_run_qa_is_recorded_not_passed(self):
        root = make_project(self)
        complete_to_qa(root)
        report_path = root / ".webfactory/evidence/qa-qa_report.md"
        report_path.write_text(
            valid_qa_report(release_revision(root)).replace(" | PASS |", " | NOT RUN |"),
            encoding="utf-8",
        )
        result = complete_phase(
            root, "qa", {"qa_report": ".webfactory/evidence/qa-qa_report.md"}
        )
        self.assertEqual(result["status"], "RECORDED")
        self.assertEqual(next_phase(root)["phase"], "qa")

    def test_negative_approval_is_not_accepted_by_positive_keywords(self):
        root = make_project(self)
        complete_to_qa(root)
        handoff = write_evidence(root, "deliver", "handoff")
        approval = write_evidence(
            root,
            "deliver",
            "approval",
            approval_record(root, decision="DENY"),
        )
        with self.assertRaisesRegex(GateError, "approval|authorization|revision"):
            complete_phase(
                root,
                "deliver",
                {"handoff": handoff, "approval": approval},
                deployment_target="production",
            )

    def test_changed_optional_approval_evidence_is_stale(self):
        root = make_project(self)
        complete_to_qa(root)
        handoff = write_evidence(root, "deliver", "handoff")
        approval = write_evidence(
            root, "deliver", "approval", approval_record(root)
        )
        complete_phase(
            root,
            "deliver",
            {"handoff": handoff, "approval": approval},
            deployment_target="production",
        )
        (root / approval).write_text("Approval withdrawn.", encoding="utf-8")
        self.assertTrue(any("stale" in error.lower() for error in validate_project(root)))

    def test_changed_release_artifact_invalidates_build_and_qa_binding(self):
        root = make_project(self)
        complete_to_qa(root)
        (root / "dist/index.html").write_text("changed release output", encoding="utf-8")
        errors = validate_project(root)
        self.assertTrue(any("release artifact is stale" in error.lower() for error in errors))

    def test_removed_approval_evidence_is_detected_after_delivery_recorded(self):
        root = make_project(self)
        complete_to_qa(root)
        handoff = write_evidence(root, "deliver", "handoff")
        approval = write_evidence(root, "deliver", "approval", approval_record(root))
        complete_phase(
            root,
            "deliver",
            {"handoff": handoff, "approval": approval},
            deployment_target="production",
        )
        (root / approval).unlink()
        self.assertTrue(any("missing" in error.lower() for error in validate_project(root)))

    def test_arbitrary_nonempty_file_is_not_named_phase_evidence(self):
        root = make_project(self)
        evidence = write_evidence(root, "brief", "brief", "random unrelated content")
        with self.assertRaisesRegex(GateError, "schema|evidence|brief"):
            complete_phase(root, "brief", {"brief": evidence})

    def test_state_rejects_passed_phase_with_incomplete_prerequisite(self):
        root = make_project(self)
        evidence = {
            "client": write_evidence(root, "research", "client"),
            "sources": write_evidence(root, "research", "sources"),
        }
        state_path = root / ".webfactory/STATE.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["phases"]["research"] = {
            "status": "PASS",
            "evidence": {
                kind: {"path": path, "sha256": hashlib.sha256(
                    (root / path).read_bytes()
                ).hexdigest()}
                for kind, path in evidence.items()
            },
        }
        state["phases"] = dict(reversed(list(state["phases"].items())))
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.assertTrue(any("prerequisite" in error.lower() for error in validate_project(root)))

    def test_wrong_evidence_id_is_rejected_even_with_valid_json(self):
        root = make_project(self)
        wrong = {
            "schema_version": 1,
            "evidence_id": "sources",
            "recorded_at": "2026-12-01T12:00:00+00:00",
            "method": "test",
            "summary": "looks structurally complete",
        }
        evidence = write_evidence(root, "brief", "brief", wrong)
        with self.assertRaisesRegex(GateError, "schema|evidence ID"):
            complete_phase(root, "brief", {"brief": evidence})

    def test_state_cannot_claim_qa_pass_when_recorded_report_says_not_run(self):
        root = make_project(self)
        complete_to_qa(root)
        report_path = root / ".webfactory/evidence/qa-qa_report.md"
        report_path.write_text(
            valid_qa_report(release_revision(root)).replace(
                "| cta_contact | CTA y contacto | PASS | date/env | run | evidence.md | No |",
                "| cta_contact | CTA y contacto | NOT RUN | date/env | run | unavailable | No |",
            ),
            encoding="utf-8",
        )
        state_path = root / ".webfactory/STATE.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["phases"]["qa"]["evidence"]["qa_report"]["sha256"] = hashlib.sha256(
            report_path.read_bytes()
        ).hexdigest()
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.assertTrue(
            any(
                "without required check cta_contact passing" in error.lower()
                for error in validate_project(root)
            )
        )

    def test_malformed_state_status_is_rejected_without_traceback(self):
        root = make_project(self)
        state_path = root / ".webfactory/STATE.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["phases"]["brief"]["status"] = []
        state_path.write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaisesRegex(GateError, "Invalid state record"):
            validate_project(root)

    def test_qa_pass_requires_date_method_and_recorded_evidence(self):
        report = valid_qa_report().replace(
            "| build | Build y dependencias | PASS | date/env | run | evidence.md | No |",
            "| build | Build y dependencias | PASS | | run | | No |",
        )
        errors = validate_qa_report(report)
        self.assertTrue(any("PASS requires" in error for error in errors))

    def test_duplicate_qa_check_id_is_rejected(self):
        report = valid_qa_report()
        duplicate = "| cta_contact | CTA y contacto | PASS | date/env | run | evidence.md | No |"
        report = report.replace(duplicate, duplicate + "\n" + duplicate)
        self.assertTrue(any("duplicate" in error.lower() for error in validate_qa_report(report)))

    def test_approval_must_match_production_scope_and_release_revision(self):
        for override in (
            {"target": "staging"},
            {"revision": "f" * 64},
            {"scope": "ambiguous"},
        ):
            with self.subTest(override=override):
                root = make_project(self)
                complete_to_qa(root)
                handoff = write_evidence(root, "deliver", "handoff")
                approval = write_evidence(
                    root, "deliver", "approval", approval_record(root, **override)
                )
                with self.assertRaisesRegex(GateError, "approval|revision"):
                    complete_phase(
                        root,
                        "deliver",
                        {"handoff": handoff, "approval": approval},
                        deployment_target="production",
                    )

    def test_resume_skips_completed_phase_and_finds_next_incomplete(self):
        root = make_project(self)
        evidence = write_evidence(root, "brief", "brief")
        complete_phase(root, "brief", {"brief": evidence})
        self.assertEqual(next_phase(root)["phase"], "research")


if __name__ == "__main__":
    unittest.main()

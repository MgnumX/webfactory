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


def write_evidence(root, phase, kind, contents="verified evidence"):
    path = root / ".webfactory/evidence" / f"{phase}-{kind}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents, encoding="utf-8")
    return path.relative_to(root).as_posix()


def valid_qa_report():
    checks = [
        "Build y dependencias",
        "CTA y contacto",
        "Navegación, enlaces, formularios",
        "Responsive 360/390/768/1024/1440",
        "Teclado y foco",
        "Accesibilidad automática y manual",
        "Impeccable",
        "Lighthouse móvil",
        "SEO técnico y status codes",
        "Claims, permisos de assets y datos",
        "Privacidad, seguridad y secretos",
        "Aprobación del cliente",
        "Verificación producción",
    ]
    blocking = {
        "Build y dependencias",
        "CTA y contacto",
        "Navegación, enlaces, formularios",
        "Responsive 360/390/768/1024/1440",
        "Teclado y foco",
        "Accesibilidad automática y manual",
        "SEO técnico y status codes",
        "Claims, permisos de assets y datos",
        "Privacidad, seguridad y secretos",
    }
    rows = "\n".join(
        f"| {check} | PASS | date/env | run | evidence.md | "
        f"{'Sí' if check in blocking else 'Según hallazgo'} |"
        for check in checks
    )
    return (
        "# Informe QA\n\n"
        "| Check | Estado | Fecha / entorno | Método / comando | Evidencia / resultado | Bloqueante / acción |\n"
        "|---|---|---|---|---|---|\n"
        f"{rows}\n"
    )


def complete_to_qa(root):
    requirements = {
        "brief": ["brief"],
        "research": ["client", "sources"],
        "benchmark": ["benchmark"],
        "strategy": ["product", "seo"],
        "design": ["design"],
        "build": ["implementation", "build_check"],
        "refine": ["independent_review"],
        "qa": ["qa_report"],
    }
    for phase, kinds in requirements.items():
        evidence = {}
        for kind in kinds:
            content = valid_qa_report() if kind == "qa_report" else "verified " + kind
            evidence[kind] = write_evidence(root, phase, kind, content)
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
            root, "deliver", "approval", "Approved by owner for staging-to-production."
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
        report = valid_qa_report().replace(
            "| CTA y contacto | PASS | date/env | run | evidence.md | Sí |",
            "| CTA y contacto | NOT RUN | date/env | run | browser unavailable | Sí |",
        )
        report_path.write_text(report, encoding="utf-8")
        complete_phase(
            root,
            "qa",
            {"qa_report": ".webfactory/evidence/qa-qa_report.md"},
        )
        handoff = write_evidence(root, "deliver", "handoff")
        approval = write_evidence(
            root, "deliver", "approval", "Approved by owner for production."
        )
        with self.assertRaisesRegex(GateError, "Production blocked"):
            complete_phase(
                root,
                "deliver",
                {"handoff": handoff, "approval": approval},
                deployment_target="production",
            )

    def test_required_qa_failure_cannot_be_downgraded_by_editing_blocker_cell(self):
        root = make_project(self)
        complete_to_qa(root)
        report_path = root / ".webfactory/evidence/qa-qa_report.md"
        report_path.write_text(
            valid_qa_report().replace(
                "| CTA y contacto | PASS | date/env | run | evidence.md | Sí |",
                "| CTA y contacto | FAIL | date/env | run | broken CTA | No |",
            ),
            encoding="utf-8",
        )
        complete_phase(
            root, "qa", {"qa_report": ".webfactory/evidence/qa-qa_report.md"}
        )
        handoff = write_evidence(root, "deliver", "handoff")
        approval = write_evidence(
            root, "deliver", "approval", "Approved by owner for production."
        )
        with self.assertRaisesRegex(GateError, "CTA|qa|QA"):
            complete_phase(
                root,
                "deliver",
                {"handoff": handoff, "approval": approval},
                deployment_target="production",
            )

    def test_all_not_run_qa_is_recorded_not_passed(self):
        root = make_project(self)
        complete_to_qa(root)
        report_path = root / ".webfactory/evidence/qa-qa_report.md"
        report_path.write_text(
            valid_qa_report().replace(" | PASS |", " | NOT RUN |"),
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
            "Not approved for production. Decision: DENY.",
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
            root, "deliver", "approval", "Approved by owner for production."
        )
        complete_phase(
            root,
            "deliver",
            {"handoff": handoff, "approval": approval},
            deployment_target="production",
        )
        (root / approval).write_text("Approval withdrawn.", encoding="utf-8")
        self.assertTrue(any("stale" in error.lower() for error in validate_project(root)))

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
                kind: {"path": path, "sha256": __import__("hashlib").sha256(
                    (root / path).read_bytes()
                ).hexdigest()}
                for kind, path in evidence.items()
            },
        }
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.assertTrue(any("prerequisite" in error.lower() for error in validate_project(root)))

    def test_qa_pass_requires_date_method_and_recorded_evidence(self):
        report = valid_qa_report().replace(
            "| Build y dependencias | PASS | date/env | run | evidence.md |",
            "| Build y dependencias | PASS | | run | |",
        )
        errors = validate_qa_report(report)
        self.assertTrue(any("PASS requires" in error for error in errors))

    def test_resume_skips_completed_phase_and_finds_next_incomplete(self):
        root = make_project(self)
        evidence = write_evidence(root, "brief", "brief")
        complete_phase(root, "brief", {"brief": evidence})
        self.assertEqual(next_phase(root)["phase"], "research")


if __name__ == "__main__":
    unittest.main()

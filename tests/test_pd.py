#!/usr/bin/env python3
"""Comprehensive tests for PD CLI — all commands including new features."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

# Add scripts directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from pd import (
    _BASH_COMPLETION,
    _FISH_COMPLETION,
    _ZSH_COMPLETION,
    PD,
    PDState,
)


@pytest.fixture
def temp_dir():
    """Create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        os.chdir(tmpdir)
        yield Path(tmpdir)
        os.chdir(original_cwd)


@pytest.fixture
def pd_cli():
    """Create a PD CLI instance."""
    return PD()


def extract_json(captured_out):
    """Extract the first JSON block from captured output.
    
    pytest capsys captures ALL stdout, so init messages appear
    before the actual command output. This extracts the FIRST
    valid JSON block found.
    """
    lines = captured_out.strip().split("\n")
    # Find the FIRST line that starts with { or [
    json_start = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith(("{", "[")):
            json_start = i
            break
    if json_start is not None:
        json_text = "\n".join(lines[json_start:])
        try:
            return json.loads(json_text)
        except json.JSONDecodeError:
            pass
    return None


# ============================================================
# ORIGINAL TESTS (backward compatibility)
# ============================================================


class TestPDInit:
    def test_init_creates_directory(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        assert (temp_dir / ".spec" / "test-feature").exists()

    def test_init_creates_required_files(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        fd = temp_dir / ".spec" / "test-feature"
        assert (fd / "SPEC.md").exists()
        assert (fd / "PLAN.md").exists()
        assert (fd / "CONTEXT.md").exists()
        assert (fd / "STATE.md").exists()

    def test_init_creates_subdirectories(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        fd = temp_dir / ".spec" / "test-feature"
        assert (fd / "backend").is_dir()
        assert (fd / "frontend").is_dir()
        assert (fd / "tests").is_dir()

    def test_init_fails_if_exists(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        with pytest.raises(SystemExit):
            pd_cli.run(["init", "test-feature"])

    def test_init_custom_templates_render_feature(self, temp_dir, pd_cli):
        templates = temp_dir / "templates"
        templates.mkdir()
        (templates / "SPEC.md").write_text(
            "# Custom SPEC - {{feature}}\n\n## Requirements\n- [ ] Custom\n",
            encoding="utf-8",
        )
        pd_cli.run(["init", "custom-feature", "--template-dir", str(templates)])
        feature_dir = temp_dir / ".spec" / "custom-feature"
        assert (feature_dir / "SPEC.md").read_text(encoding="utf-8") == (
            "# Custom SPEC - custom-feature\n\n## Requirements\n- [ ] Custom\n"
        )
        assert "# PLAN.md - custom-feature" in (feature_dir / "PLAN.md").read_text(encoding="utf-8")

    def test_init_custom_templates_reject_empty_directory(self, temp_dir, pd_cli):
        templates = temp_dir / "templates"
        templates.mkdir()
        (templates / "README.md").write_text("not a template\n", encoding="utf-8")
        with pytest.raises(SystemExit):
            pd_cli.run(["init", "custom-feature", "--template-dir", str(templates)])
        assert not (temp_dir / ".spec" / "custom-feature").exists()

    def test_init_rejects_missing_template_directory(self, temp_dir, pd_cli):
        with pytest.raises(SystemExit):
            pd_cli.run(["init", "custom-feature", "--template-dir", str(temp_dir / "missing")])

    def test_init_rejects_symlinked_template(self, temp_dir, pd_cli):
        templates = temp_dir / "templates"
        templates.mkdir()
        target = temp_dir / "target.md"
        target.write_text("# target\n", encoding="utf-8")
        try:
            os.symlink(target, templates / "SPEC.md")
        except OSError:
            pytest.skip("symlinks are unavailable on this platform")
        with pytest.raises(SystemExit):
            pd_cli.run(["init", "custom-feature", "--template-dir", str(templates)])


class TestPDStatus:
    def test_status_shows_feature(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["status"])
        assert "test-feature" in capsys.readouterr().out

    def test_status_shows_phase(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["status"])
        assert "Phase" in capsys.readouterr().out


class TestPDValidate:
    def test_validate_shows_files(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["validate"])
        out = capsys.readouterr().out
        assert "SPEC.md" in out and "PLAN.md" in out and "CONTEXT.md" in out


class TestPDAdvance:
    def test_advance_increments_phase(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance"])
        state = PDState(temp_dir / ".spec" / "test-feature")
        assert state.state["phase"] == 1

    def test_advance_multiple_times(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        for _ in range(3):
            pd_cli.run(["advance"])
        state = PDState(temp_dir / ".spec" / "test-feature")
        assert state.state["phase"] == 3


class TestPDCheckpoint:
    def test_checkpoint_creates_file(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["checkpoint", "--note", "Test cp"])
        assert len(list((temp_dir / ".spec" / "test-feature").glob("CHECKPOINT-*.md"))) > 0


class TestPDCompleteTask:
    def test_complete_task_adds_to_state(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["complete-task", "Implemented model"])
        state = PDState(temp_dir / ".spec" / "test-feature")
        assert "Implemented model" in state.state["tasks"]


class TestPDVerify:
    def test_verify_checks_files(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["verify"])
        out = capsys.readouterr().out
        assert "SPEC.md" in out or "requirements" in out.lower()


class TestPDHooks:
    def _write_hooks(self, temp_dir, hooks):
        lines = ["hooks:"]
        for name, command in hooks.items():
            lines.extend([f"  {name}:", f"    - '{command}'"])
        (temp_dir / "pd.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_advance_runs_before_and_after_hooks(self, temp_dir, pd_cli):
        self._write_hooks(temp_dir, {
            "before_advance": "printf before > before.txt",
            "after_advance": "printf after > after.txt",
        })
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance"])
        feature_dir = temp_dir / ".spec" / "test-feature"
        assert (feature_dir / "before.txt").read_text(encoding="utf-8") == "before"
        assert (feature_dir / "after.txt").read_text(encoding="utf-8") == "after"

    def test_checkpoint_runs_before_and_after_hooks(self, temp_dir, pd_cli):
        self._write_hooks(temp_dir, {
            "before_checkpoint": "printf before > before-cp.txt",
            "after_checkpoint": "printf after > after-cp.txt",
        })
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["checkpoint", "--note", "hook test"])
        feature_dir = temp_dir / ".spec" / "test-feature"
        assert (feature_dir / "before-cp.txt").exists()
        assert (feature_dir / "after-cp.txt").exists()

    def test_verify_runs_before_and_after_hooks(self, temp_dir, pd_cli):
        self._write_hooks(temp_dir, {
            "before_verify": "printf before > before-verify.txt",
            "after_verify": "printf after > after-verify.txt",
        })
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["verify"])
        feature_dir = temp_dir / ".spec" / "test-feature"
        assert (feature_dir / "before-verify.txt").exists()
        assert (feature_dir / "after-verify.txt").exists()

    def test_hook_failure_warns_but_does_not_block_advance(self, temp_dir, pd_cli, capsys):
        self._write_hooks(temp_dir, {"before_advance": "exit 3"})
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance"])
        out = capsys.readouterr().out
        assert "Hook failed" in out
        state = PDState(temp_dir / ".spec" / "test-feature")
        assert state.state["phase"] == 1


class TestPDState:
    def test_state_default(self, temp_dir):
        fd = temp_dir / ".spec" / "test-feature"
        fd.mkdir(parents=True)
        state = PDState(fd)
        assert state.state["phase"] == 0
        assert state.state["status"] == "initialized"

    def test_state_save_load(self, temp_dir):
        fd = temp_dir / ".spec" / "test-feature"
        fd.mkdir(parents=True)
        s1 = PDState(fd)
        s1.add_task("Test task")
        s1.save()
        s2 = PDState(fd)
        assert "Test task" in s2.state["tasks"]


# ============================================================
# NEW FEATURE TESTS
# ============================================================


class TestPDList:
    def test_list_shows_features(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "feature-a"])
        pd_cli.run(["init", "feature-b"])
        pd_cli.run(["list"])
        out = capsys.readouterr().out
        assert "feature-a" in out and "feature-b" in out

    def test_list_empty_when_no_features(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["list"])
        out = capsys.readouterr().out.lower()
        assert "no features" in out or "found" in out

    def test_list_json_output(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "feature-a"])
        pd_cli.run(["list", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None, "No JSON found"
        assert "features" in data
        assert any(f["name"] == "feature-a" for f in data["features"])


class TestPDListWithFeatureFlag:
    def test_feature_flag_targets_specific(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "feature-a"])
        pd_cli.run(["init", "feature-b"])
        pd_cli.run(["advance", "-f", "feature-a"])
        pd_cli.run(["status", "-f", "feature-a"])
        assert "feature-a" in capsys.readouterr().out

    def test_feature_flag_not_found(self, temp_dir, pd_cli):
        with pytest.raises(SystemExit):
            pd_cli.run(["status", "-f", "nonexistent"])


class TestPDValidateDeep:
    def test_deep_validate_on_fresh_feature(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["validate", "--deep"])
        out = capsys.readouterr().out.lower()
        assert "check" in out or "pass" in out or "score" in out

    def test_deep_validate_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["validate", "--deep", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None, "No JSON found"
        assert "checks" in data or "score" in data

    @staticmethod
    def _manifest(status: str) -> str:
        return (
            'schema_version: "1"\n'
            "agents: []\n"
            "waves:\n"
            "  - id: wave-0\n"
            "    tasks: [T-1]\n"
            "    status: pending\n"
            "tasks:\n"
            "  - id: T-1\n"
            "    wave: 0\n"
            "    role: coder\n"
            "    objective: x\n"
            f"    status: {status}\n"
            "gates: []\n"
        )

    def test_deep_validate_rejects_manifest_status_drift(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        fd = temp_dir / ".spec" / "test-feature"
        (fd / "plan.yaml").write_text(self._manifest("done"))
        pd_cli.run(["validate", "--deep", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None
        check = next(c for c in data["checks"] if c["name"] == "plan.yaml manifest")
        assert check["passed"] is False
        assert "status" in check["detail"]

    def test_deep_validate_accepts_canonical_manifest(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        fd = temp_dir / ".spec" / "test-feature"
        (fd / "plan.yaml").write_text(self._manifest("completed"))
        pd_cli.run(["validate", "--deep", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None
        check = next(c for c in data["checks"] if c["name"] == "plan.yaml manifest")
        assert check["passed"] is True

    def test_deep_validate_flags_task_pointing_at_missing_wave(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        fd = temp_dir / ".spec" / "test-feature"
        (fd / "plan.yaml").write_text(self._manifest("pending").replace("wave: 0", "wave: 9"))
        pd_cli.run(["validate", "--deep", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None
        check = next(c for c in data["checks"] if c["name"] == "plan.yaml manifest")
        assert check["passed"] is False
        assert "wave" in check["detail"]


class TestPDFleetRunGates:
    """`pd fleet-run` must be able to carry a human gate — otherwise a review gate can never pass."""

    @staticmethod
    def _manifest() -> str:
        return (
            'schema_version: "1"\n'
            "agents:\n"
            "  - id: orchestrator-isis\n"
            "    role: orchestrator\n"
            "    capabilities: [planning]\n"
            "    status: available\n"
            "waves:\n"
            "  - id: wave-1\n"
            "    tasks: [T-001]\n"
            "    status: pending\n"
            "    gates: [G1]\n"
            "tasks:\n"
            "  - id: T-001\n"
            "    wave: 1\n"
            "    role: orchestrator\n"
            "    objective: noop\n"
            "    depends_on: []\n"
            "    inputs: []\n"
            "    outputs:\n"
            "      - name: noop\n"
            "        description: nothing\n"
            "        required: true\n"
            '    acceptance_criteria: ["noop"]\n'
            "    validation_commands:\n"
            "      - /usr/bin/true\n"
            "    blocked_when: []\n"
            "    status: pending\n"
            "gates:\n"
            "  - id: G1\n"
            "    kind: review\n"
            "    scope: plan\n"
            "    owner: vitor\n"
            "    status: approved\n"
            "    required_evidence: [spec]\n"
        )

    def _prep(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "feat-g"])
        fd = temp_dir / ".spec" / "feat-g"
        (fd / "plan.yaml").write_text(self._manifest())
        capsys.readouterr()
        return fd

    def test_review_gate_blocks_without_human_gate(self, temp_dir, pd_cli, capsys):
        self._prep(temp_dir, pd_cli, capsys)
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--run-id", "run-1"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None
        assert data["blocked"] == ["T-001"]
        assert data["gate_templates"]["G1"]["run"] == "run-1"
        assert "hint" in data

    def test_human_gate_unblocks_the_wave(self, temp_dir, pd_cli, capsys):
        fd = self._prep(temp_dir, pd_cli, capsys)
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--run-id", "run-1"])
        first = extract_json(capsys.readouterr().out)
        assert first is not None
        gates = first["gate_templates"]
        gates["G1"]["owner"] = "vitor"
        gates["G1"]["identity"] = "vitor@local"
        # placeholder zero e recusado: o gate assina o sha256 do que foi revisado
        digest = hashlib.sha256((fd / "SPEC.md").read_bytes()).hexdigest()
        gates["G1"]["evidence_digest"] = digest
        gates["G1"]["artifact_digest"] = digest
        gate_file = fd / "gate.json"
        gate_file.write_text(json.dumps(gates))
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--run-id", "run-1",
                    "--human-gate", str(gate_file)])
        second = extract_json(capsys.readouterr().out)
        assert second is not None
        assert second["blocked"] == []
        assert second["statuses"] == {"T-001": "pending"}

    def test_human_gate_for_another_run_is_refused(self, temp_dir, pd_cli, capsys):
        fd = self._prep(temp_dir, pd_cli, capsys)
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--run-id", "run-1"])
        first = extract_json(capsys.readouterr().out)
        assert first is not None
        gate_file = fd / "gate.json"
        signed = first["gate_templates"]
        digest = hashlib.sha256((fd / "SPEC.md").read_bytes()).hexdigest()
        signed["G1"]["evidence_digest"] = digest
        signed["G1"]["artifact_digest"] = digest
        gate_file.write_text(json.dumps(signed))
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--run-id", "run-2",
                    "--human-gate", str(gate_file)])
        second = extract_json(capsys.readouterr().out)
        assert second is not None
        assert second["blocked"] == ["T-001"]

    def test_human_gate_for_unknown_gate_id_is_an_error(self, temp_dir, pd_cli, capsys):
        fd = self._prep(temp_dir, pd_cli, capsys)
        gate_file = fd / "gate.json"
        gate_file.write_text(json.dumps({"G-OTHER": {"owner": "x"}}))
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--human-gate", str(gate_file)])
        data = extract_json(capsys.readouterr().out)
        assert data is not None
        assert data["status"] == "invalid"
        assert "G-OTHER" in data["error"]


    def test_placeholder_digest_does_not_authorize_the_wave(self, temp_dir, pd_cli, capsys):
        """D6: o template vem com digest zero; aprovar sem trocar o hash nao prova nada."""
        fd = self._prep(temp_dir, pd_cli, capsys)
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--run-id", "run-1"])
        first = extract_json(capsys.readouterr().out)
        assert first is not None
        gate_file = fd / "gate.json"
        gate_file.write_text(json.dumps(first["gate_templates"]))
        pd_cli.run(["fleet-run", "-f", "feat-g", "--dry-run", "--json", "--run-id", "run-1",
                    "--human-gate", str(gate_file)])
        second = extract_json(capsys.readouterr().out)
        assert second is not None
        assert second["status"] == "invalid"
        assert "placeholder" in second["error"]


class TestPDStateIntegrity:
    def test_out_of_range_phase_is_accepted_by_status_but_flagged_by_validate(self, temp_dir, pd_cli, capsys):
        """D4: STATE.json corrompido nao pode render 'All checks passed'."""
        pd_cli.run(["init", "feat-p"])
        capsys.readouterr()
        state_file = temp_dir / ".spec" / "feat-p" / "STATE.json"
        data = json.loads(state_file.read_text())
        data["phase"] = 99
        state_file.write_text(json.dumps(data))

        pd_cli.run(["status", "-f", "feat-p"])
        assert "Unexpected error" not in capsys.readouterr().out

        pd_cli.run(["validate", "--deep", "-f", "feat-p", "--json"])
        report = extract_json(capsys.readouterr().out)
        assert report is not None
        check = next(c for c in report["checks"] if c["name"] == "STATE.json loads")
        assert check["passed"] is False
        assert "fora de faixa" in check["detail"]


class TestPDStateConcurrency:
    def test_parallel_complete_task_keeps_every_update(self, temp_dir, pd_cli, capsys):
        """D1: sem lock entre processos, 8 `complete-task` em paralelo perdiam 2-4 tasks.

        O repro do review de codigo rodava exatamente este cenario e metade dos updates
        desaparecia com rc=0 em todos os processos. Agora o save faz lock + merge.
        """
        import subprocess
        import sys

        pd_cli.run(["init", "race"])
        capsys.readouterr()
        fd = temp_dir / ".spec" / "race"
        script = Path(__file__).parents[1] / "scripts" / "pd.py"
        procs = [
            subprocess.Popen(
                [sys.executable, str(script), "complete-task", "-f", "race", f"task-{index}"],
                cwd=str(temp_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            for index in range(8)
        ]
        codes = [proc.wait(timeout=120) for proc in procs]
        assert codes == [0] * 8
        state = json.loads((fd / "STATE.json").read_text())
        recorded = [task for task in state["tasks"] if str(task).startswith("task-")]
        assert len(recorded) == 8, state["tasks"]


class TestPDJsonOutput:
    def test_status_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["status", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None and data["feature"] == "test-feature"

    def test_validate_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["validate", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None and isinstance(data, dict)

    def test_checkpoint_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["checkpoint", "--note", "Test", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None and ("checkpoint" in data or "note" in data)


class TestPDDelete:
    def test_delete_removes_feature(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["delete", "test-feature", "--force"])
        assert not (temp_dir / ".spec" / "test-feature").exists()

    def test_delete_with_archive(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["delete", "test-feature", "--archive", "--force"])
        assert not (temp_dir / ".spec" / "test-feature").exists()
        assert (temp_dir / ".spec" / "archive").exists()

    def test_delete_nonexistent_fails(self, temp_dir, pd_cli):
        with pytest.raises(SystemExit):
            pd_cli.run(["delete", "nonexistent", "--force"])


class TestPDHistory:
    def test_history_after_checkpoints(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["checkpoint", "--note", "First cp"])
        pd_cli.run(["advance"])
        pd_cli.run(["checkpoint", "--note", "Second cp"])
        pd_cli.run(["history"])
        out = capsys.readouterr().out
        assert "First cp" in out or "checkpoint" in out.lower()

    def test_history_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["checkpoint", "--note", "Test"])
        pd_cli.run(["history", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None and isinstance(data, dict)


class TestPDReport:
    def test_report_shows_progress(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["complete-task", "Task 1"])
        pd_cli.run(["report"])
        assert "test-feature" in capsys.readouterr().out

    def test_report_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["report", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None and "feature" in data


class TestPDDryRun:
    def test_dry_run_advance_does_not_change(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance", "--dry-run"])
        state = PDState(temp_dir / ".spec" / "test-feature")
        assert state.state["phase"] == 0

    def test_dry_run_shows_output(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance", "--dry-run"])
        assert len(capsys.readouterr().out) > 0


class TestPDForce:
    def test_force_advance(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance", "--force"])
        state = PDState(temp_dir / ".spec" / "test-feature")
        assert state.state["phase"] == 1


class TestPDDiff:
    def test_diff_after_tasks(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["checkpoint", "--note", "Baseline"])
        pd_cli.run(["complete-task", "New task"])
        pd_cli.run(["diff"])
        assert len(capsys.readouterr().out) > 0

    def test_diff_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["checkpoint", "--note", "Baseline"])
        pd_cli.run(["diff", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None and isinstance(data, dict)


class TestPDConfig:
    def test_config_shows_phases(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["config"])
        out = capsys.readouterr().out.lower()
        assert "phase" in out

    def test_config_json(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["config", "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None and isinstance(data, dict)


class TestPDCompletion:
    def test_every_parser_subcommand_is_in_every_completion(self, pd_cli):
        subcommands = next(
            action.choices
            for action in pd_cli.parser._actions
            if isinstance(action, argparse._SubParsersAction)
        )

        for shell, completion in {
            "bash": _BASH_COMPLETION,
            "zsh": _ZSH_COMPLETION,
            "fish": _FISH_COMPLETION,
        }.items():
            missing = {
                command
                for command in subcommands
                if re.search(rf"(?<![\w-]){re.escape(command)}(?![\w-])", completion) is None
            }
            assert not missing, f"{shell} completion is missing: {sorted(missing)}"

    def test_completion_bash(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["completion", "bash"])
        out = capsys.readouterr().out.lower()
        assert "complete" in out or "pd" in out

    def test_completion_zsh(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["completion", "zsh"])
        assert len(capsys.readouterr().out) > 0

    def test_completion_fish(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["completion", "fish"])
        assert len(capsys.readouterr().out) > 0


class TestPDStateJSON:
    def test_state_json_created_on_init(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        assert (temp_dir / ".spec" / "test-feature" / "STATE.json").exists()

    def test_state_json_valid_json(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        with open(temp_dir / ".spec" / "test-feature" / "STATE.json") as f:
            data = json.load(f)
        assert "phase" in data and "status" in data

    def test_state_json_updated_on_advance(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance"])
        with open(temp_dir / ".spec" / "test-feature" / "STATE.json") as f:
            data = json.load(f)
        assert data["phase"] == 1

    def test_state_md_still_generated(self, temp_dir, pd_cli):
        pd_cli.run(["init", "test-feature"])
        pd_cli.run(["advance"])
        assert (temp_dir / ".spec" / "test-feature" / "STATE.md").exists()


class TestPDErrorHandling:
    def test_no_command_shows_help(self, temp_dir, pd_cli, capsys):
        pd_cli.run([])
        out = capsys.readouterr().out.lower()
        assert "usage" in out or "pd" in out

    def test_invalid_command(self, temp_dir, pd_cli):
        with pytest.raises(SystemExit):
            pd_cli.run(["invalid-command"])


class TestMultipleFeatures:
    def test_multiple_features_coexist(self, temp_dir, pd_cli):
        pd_cli.run(["init", "feature-a"])
        pd_cli.run(["init", "feature-b"])
        pd_cli.run(["advance", "-f", "feature-a"])
        pd_cli.run(["advance", "-f", "feature-a"])
        pd_cli.run(["advance", "-f", "feature-b"])
        sa = PDState(temp_dir / ".spec" / "feature-a")
        sb = PDState(temp_dir / ".spec" / "feature-b")
        assert sa.state["phase"] == 2 and sb.state["phase"] == 1

    def test_list_shows_all_features(self, temp_dir, pd_cli, capsys):
        pd_cli.run(["init", "alpha"])
        pd_cli.run(["init", "beta"])
        pd_cli.run(["init", "gamma"])
        pd_cli.run(["list"])
        out = capsys.readouterr().out
        assert "alpha" in out and "beta" in out and "gamma" in out


class TestPDDeclaredTestFiles:
    """Q2: explicit STATE.json.test_files presence guard and legacy feature-local fallback."""

    VALIDATE_CHECK = "Test files"
    VERIFY_CHECK = "Test files exist"
    PRESENCE_NOTE = "presence only; execution not verified"

    @staticmethod
    def _init(temp_dir, pd_cli, feature="test-feature"):
        pd_cli.run(["init", feature])
        return temp_dir / ".spec" / feature

    @staticmethod
    def _write(path, content="# test\n"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    @staticmethod
    def _declare(fd, value):
        path = fd / "STATE.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["test_files"] = value
        path.write_text(json.dumps(data), encoding="utf-8")

    def _add_legacy_test(self, fd, name="test_local.py", content="# legacy test\n"):
        return self._write(fd / "tests" / name, content)

    @staticmethod
    def _report(pd_cli, capsys, command, feature="test-feature"):
        capsys.readouterr()
        if command == "validate":
            pd_cli.run(["validate", "--deep", "-f", feature, "--json"])
        else:
            pd_cli.run(["verify", "-f", feature, "--json"])
        data = extract_json(capsys.readouterr().out)
        assert data is not None, f"no JSON output from {command}"
        return data

    @staticmethod
    def _check(report, name):
        return next(c for c in report["checks"] if c["name"] == name)

    def _assert_presence(self, pd_cli, capsys, expected, feature="test-feature", markers=()):
        vdata = self._report(pd_cli, capsys, "validate", feature)
        vcheck = self._check(vdata, self.VALIDATE_CHECK)
        assert vcheck["passed"] is expected, vcheck
        assert self.PRESENCE_NOTE in vcheck["detail"], vcheck["detail"]
        for marker in markers:
            assert marker in vcheck["detail"], vcheck["detail"]
        ydata = self._report(pd_cli, capsys, "verify", feature)
        ycheck = self._check(ydata, self.VERIFY_CHECK)
        assert ycheck["passed"] is expected, ycheck
        assert self.PRESENCE_NOTE in ycheck["detail"], ycheck["detail"]
        for marker in markers:
            assert marker in ycheck["detail"], ycheck["detail"]
        return vdata, ydata

    def test_declared_root_test_passes_both_with_presence_only_detail(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        # Presence only: the declared file does not need to be valid or executable Python.
        self._write(temp_dir / "tests" / "test_real.py", "this is not valid python (\n")
        self._declare(fd, ["tests/test_real.py"])
        vdata, ydata = self._assert_presence(pd_cli, capsys, True, markers=("declared",))
        assert set(vdata) == {"checks", "score", "all_passed"}
        assert set(ydata) == {"checks", "all_passed", "failed_count"}
        vcheck = self._check(vdata, self.VALIDATE_CHECK)
        assert set(vcheck) == {"name", "passed", "detail"}
        ycheck = self._check(ydata, self.VERIFY_CHECK)
        assert ycheck["name"] == "Test files exist"
        assert "detail" in ycheck

    def test_declared_multiple_nested_repository_relative_paths_pass(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(temp_dir / "tests" / "test_real.py")
        self._write(temp_dir / "tests" / "unit" / "test_api.py")
        self._declare(fd, ["tests/test_real.py", "tests/unit/test_api.py"])
        self._assert_presence(pd_cli, capsys, True, markers=("2 declared",))

    def test_declared_feature_local_path_is_repo_relative(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(fd / "tests" / "test_local.py")
        self._declare(fd, [".spec/test-feature/tests/test_local.py"])
        self._assert_presence(pd_cli, capsys, True, markers=("1 declared",))

    def test_legacy_feature_local_nonempty_py_passes_both(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._assert_presence(pd_cli, capsys, True, markers=("1 non-empty test file(s)",))

    def test_legacy_ignores_empty_sibling_when_regular_test_exists(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd, name="test_ok.py")
        self._write(fd / "tests" / "__init__.py", "")
        self._assert_presence(pd_cli, capsys, True, markers=("1 non-empty test file(s)",))

    def test_legacy_preserves_immediate_directory_semantics(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(fd / "tests" / "sub" / "test_nested.py")
        self._assert_presence(pd_cli, capsys, False, markers=("no regular non-empty .py",))

    def test_declared_empty_list_fails_closed_even_with_feature_local_tests(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._declare(fd, [])
        self._assert_presence(pd_cli, capsys, False, markers=("STATE.json.test_files", "empty"))

    def test_declared_null_fails_closed_even_with_feature_local_tests(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._declare(fd, None)
        self._assert_presence(pd_cli, capsys, False, markers=("STATE.json.test_files", "NoneType"))

    @pytest.mark.parametrize("invalid_value", [
        "tests/test_real.py",
        {"path": "tests/test_real.py"},
        3,
        True,
    ])
    def test_declared_invalid_list_type_fails_closed(self, temp_dir, pd_cli, capsys, invalid_value):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, invalid_value)
        self._assert_presence(pd_cli, capsys, False, markers=("STATE.json.test_files", "list"))

    @pytest.mark.parametrize("entries", [
        [""],
        ["tests/test_real.py", 7],
        [None],
        [["tests/test_real.py"]],
    ])
    def test_declared_invalid_list_entry_fails_closed(self, temp_dir, pd_cli, capsys, entries):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, entries)
        self._assert_presence(pd_cli, capsys, False, markers=("STATE.json.test_files[",))

    @pytest.mark.parametrize("bad_path, marker", [
        ("/tests/test_real.py", "absolute"),
        ("C:/tests/test_real.py", "drive"),
        ("D:test_real.py", "drive"),
        ("\\\\server\\share\\test_real.py", "backslash"),
        ("tests\\test_real.py", "backslash"),
        ("tests/../tests/test_real.py", "traversal"),
        ("./tests/test_real.py", "traversal"),
        ("tests/./test_real.py", "traversal"),
        ("../outside.py", "traversal"),
        ("tests//test_real.py", "empty path component"),
        ("tests/test_real.py/", "empty path component"),
        ("tests/test_*.py", "glob"),
        ("tests/test_?.py", "glob"),
        ("tests/[t]est_real.py", "glob"),
        ("tests/test_real.txt", ".py"),
        ("tests/test\nreal.py", "control character"),
    ])
    def test_declared_unsafe_and_malformed_paths_fail_closed(
        self, temp_dir, pd_cli, capsys, bad_path, marker
    ):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, [bad_path])
        self._assert_presence(pd_cli, capsys, False, markers=("STATE.json.test_files[0]", marker))

    def test_declared_absolute_existing_path_rejected(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        absolute = self._write(temp_dir / "tests" / "test_real.py").resolve()
        self._declare(fd, [str(absolute)])
        self._assert_presence(pd_cli, capsys, False, markers=("absolute",))

    def test_declared_glob_does_not_expand_matching_file(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, ["tests/test_*.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("glob pattern",))

    def test_declared_nonexistent_path_rejected(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_other.py")
        self._declare(fd, ["tests/missing.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("does not exist", "tests/missing.py"))

    @pytest.mark.parametrize("kind", ["directory", "fifo"])
    def test_declared_nonregular_file_rejected(self, temp_dir, pd_cli, capsys, kind):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        tests = temp_dir / "tests"
        tests.mkdir()
        if kind == "directory":
            (tests / "test_entry.py").mkdir()
        else:
            if not hasattr(os, "mkfifo"):
                pytest.skip("mkfifo is unavailable on this platform")
            os.mkfifo(tests / "test_entry.py")
        self._declare(fd, ["tests/test_entry.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("not a regular file",))

    def test_declared_zero_size_file_fails_closed(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_empty.py", "")
        self._declare(fd, ["tests/test_empty.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("file is empty",))

    def test_declared_duplicate_entries_fail_closed(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, ["tests/test_real.py", "tests/test_real.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("duplicate",))

    def test_declared_symlink_file_fails_closed(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        target = self._write(temp_dir / "tests" / "test_real.py")
        link = temp_dir / "tests" / "test_link.py"
        try:
            os.symlink(target, link)
        except OSError:
            pytest.skip("symlinks are unavailable on this platform")
        self._declare(fd, ["tests/test_link.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("symlink file",))

    def test_declared_symlink_parent_component_fails_closed(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        real_tests = temp_dir / "real_tests"
        self._write(real_tests / "test_real.py")
        try:
            os.symlink(real_tests, temp_dir / "tests", target_is_directory=True)
        except OSError:
            pytest.skip("symlinks are unavailable on this platform")
        self._declare(fd, ["tests/test_real.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("symlink parent component",))

    def test_declared_symlink_intermediate_component_fails_closed(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        real_dir = temp_dir / "tests" / "real_dir"
        self._write(real_dir / "test_real.py")
        try:
            os.symlink(real_dir, temp_dir / "tests" / "linked_dir", target_is_directory=True)
        except OSError:
            pytest.skip("symlinks are unavailable on this platform")
        self._declare(fd, ["tests/linked_dir/test_real.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("symlink parent component",))

    def test_declared_list_size_is_bounded(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        names = []
        for index in range(64):
            name = f"test_case_{index:02d}.py"
            self._write(temp_dir / "tests" / name)
            names.append(f"tests/{name}")
        self._declare(fd, names)
        self._assert_presence(pd_cli, capsys, True, markers=("64 declared",))
        self._write(temp_dir / "tests" / "test_case_64.py")
        self._declare(fd, names + ["tests/test_case_64.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("limit 64", "65 entries"))

    def test_declared_valid_takes_precedence_over_invalid_legacy_files(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(fd / "tests" / "test_empty.py", "")
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, ["tests/test_real.py"])
        self._assert_presence(pd_cli, capsys, True, markers=("declared",))

    def test_legacy_empty_tests_directory_fails_both(self, temp_dir, pd_cli, capsys):
        self._init(temp_dir, pd_cli)
        self._assert_presence(pd_cli, capsys, False, markers=("no regular non-empty .py",))

    def test_legacy_zero_size_py_fails_both(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(fd / "tests" / "test_empty.py", "")
        self._assert_presence(pd_cli, capsys, False, markers=("no regular non-empty .py",))

    def test_legacy_directory_named_py_fails_both(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        (fd / "tests" / "test_dir.py").mkdir()
        self._assert_presence(pd_cli, capsys, False, markers=("no regular non-empty .py",))

    def test_legacy_symlink_tests_directory_fails_closed(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        (fd / "tests").rmdir()
        real_tests = temp_dir / "legacy_real_tests"
        self._write(real_tests / "test_real.py")
        try:
            os.symlink(real_tests, fd / "tests", target_is_directory=True)
        except OSError:
            pytest.skip("symlinks are unavailable on this platform")
        self._assert_presence(pd_cli, capsys, False, markers=("symlink component",))

    def test_legacy_symlink_file_only_fails_closed(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        target = self._write(temp_dir / "outside_target.py")
        try:
            os.symlink(target, fd / "tests" / "test_link.py")
        except OSError:
            pytest.skip("symlinks are unavailable on this platform")
        self._assert_presence(pd_cli, capsys, False, markers=("symlink test entry",))

    def test_unrelated_root_tests_without_declaration_fail_with_clear_diagnostic(
        self, temp_dir, pd_cli, capsys
    ):
        self._init(temp_dir, pd_cli)
        self._write(temp_dir / "tests" / "test_unrelated.py")
        self._assert_presence(
            pd_cli, capsys, False, markers=("STATE.json.test_files", "root tests/")
        )

    def test_state_md_prose_is_not_parsed_as_declaration(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(temp_dir / "tests" / "test_real.py")
        self._write(fd / "STATE.md", (fd / "STATE.md").read_text(encoding="utf-8")
                    + "\n## test_files\ntests/test_real.py\n")
        self._assert_presence(
            pd_cli, capsys, False, markers=("STATE.json.test_files", "root tests/")
        )

    def test_declared_paths_ignore_global_directories_tests_config(self, temp_dir, pd_cli, capsys):
        (temp_dir / "pd.yaml").write_text("directories:\n  tests: custom_tests\n", encoding="utf-8")
        fd = self._init(temp_dir, pd_cli)
        self._write(temp_dir / "custom_tests" / "test_x.py")
        self._declare(fd, ["tests/test_x.py"])
        self._assert_presence(pd_cli, capsys, False, markers=("does not exist",))
        self._declare(fd, ["custom_tests/test_x.py"])
        self._assert_presence(pd_cli, capsys, True, markers=("1 declared",))

    def test_require_tests_false_skips_verify_only_not_validate_deep(
        self, temp_dir, pd_cli, capsys
    ):
        (temp_dir / "pd.yaml").write_text("validation:\n  require_tests: false\n", encoding="utf-8")
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._declare(fd, [])
        vdata = self._report(pd_cli, capsys, "validate")
        vcheck = self._check(vdata, self.VALIDATE_CHECK)
        assert vcheck["passed"] is False
        assert self.PRESENCE_NOTE in vcheck["detail"]
        ydata = self._report(pd_cli, capsys, "verify")
        names = [c["name"] for c in ydata["checks"]]
        assert self.VERIFY_CHECK not in names
        assert "All requirements addressed" in names
        assert "VERIFICATION.md created" in names

    def test_require_tests_false_validate_deep_still_fails_without_tests(
        self, temp_dir, pd_cli, capsys
    ):
        (temp_dir / "pd.yaml").write_text("validation:\n  require_tests: false\n", encoding="utf-8")
        self._init(temp_dir, pd_cli)
        self._write(temp_dir / "tests" / "test_unrelated.py")
        vdata = self._report(pd_cli, capsys, "validate")
        vcheck = self._check(vdata, self.VALIDATE_CHECK)
        assert vcheck["passed"] is False
        ydata = self._report(pd_cli, capsys, "verify")
        assert self.VERIFY_CHECK not in [c["name"] for c in ydata["checks"]]

    def test_no_other_spec_auto_green(self, temp_dir, pd_cli, capsys):
        fd_a = self._init(temp_dir, pd_cli, "feat-a")
        self._init(temp_dir, pd_cli, "feat-b")
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd_a, ["tests/test_real.py"])
        self._assert_presence(pd_cli, capsys, True, feature="feat-a")
        self._assert_presence(pd_cli, capsys, False, feature="feat-b",
                              markers=("STATE.json.test_files",))

    def test_declared_filesystem_error_fails_closed(self, temp_dir, pd_cli, capsys, monkeypatch):
        fd = self._init(temp_dir, pd_cli)
        self._add_legacy_test(fd)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, ["tests/test_real.py"])
        original = __import__("pd")._lstat_path

        def raise_on_target(path):
            if str(path).endswith("tests/test_real.py"):
                raise PermissionError("simulated permission failure")
            return original(path)

        monkeypatch.setattr("pd._lstat_path", raise_on_target)
        self._assert_presence(pd_cli, capsys, False, markers=("filesystem error",))

    def test_validate_and_verify_do_not_write_state(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, ["tests/test_real.py"])

        def snapshot():
            entries = {}
            for path in sorted(temp_dir.rglob("*")):
                rel = str(path.relative_to(temp_dir))
                if path.is_symlink():
                    entries[rel] = ("link", os.readlink(path))
                elif path.is_dir():
                    entries[rel] = ("dir",)
                else:
                    entries[rel] = ("file", path.read_bytes(), path.stat().st_mtime_ns)
            return entries

        before = snapshot()
        self._report(pd_cli, capsys, "validate")
        self._report(pd_cli, capsys, "verify")
        assert snapshot() == before

    def test_declared_test_files_persist_across_state_save_load(self, temp_dir, pd_cli, capsys):
        fd = self._init(temp_dir, pd_cli)
        self._write(temp_dir / "tests" / "test_real.py")
        self._declare(fd, ["tests/test_real.py"])
        loaded = PDState(fd)
        assert loaded.state["test_files"] == ["tests/test_real.py"]
        loaded.add_task("task after declaration")
        reloaded = PDState(fd)
        assert reloaded.state["test_files"] == ["tests/test_real.py"]
        assert "task after declaration" in reloaded.state["tasks"]
        raw = json.loads((fd / "STATE.json").read_text(encoding="utf-8"))
        assert raw["test_files"] == ["tests/test_real.py"]
        self._assert_presence(pd_cli, capsys, True, markers=("declared",))

    def test_default_state_does_not_add_test_files_key(self, temp_dir, pd_cli):
        fd = self._init(temp_dir, pd_cli)
        raw = json.loads((fd / "STATE.json").read_text(encoding="utf-8"))
        assert "test_files" not in raw
        state = PDState(fd)
        state.add_task("task without declaration")
        raw_after = json.loads((fd / "STATE.json").read_text(encoding="utf-8"))
        assert "test_files" not in raw_after


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

"""Security hardening tests for SkillAdapter confinement and ReDoS fixes."""
from __future__ import annotations

import importlib.util
import pathlib
import sys
import time

from harnessbench.adapters.skill import SkillAdapter


def _load_sbd_duration_re():
    """Load sbd/grader.py directly so tests work without optional sql_benchmarks installed."""
    grader_path = pathlib.Path(__file__).resolve().parents[1] / "adapters" / "sbd" / "grader.py"
    spec = importlib.util.spec_from_file_location("sbd_grader_standalone", grader_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.DURATION_RE


class _DummyInner:
    name = "dummy"

    def healthcheck(self) -> None:
        pass

    def execute_tool(self, name: str, args: dict) -> str:
        return f"inner:{name}"

    def roles(self) -> dict:
        return {}

    def terminal_policy(self):
        return None

    def grader(self):
        return None

    def markers(self) -> dict:
        return {}


def test_skill_adapter_read_file_confines_to_skill_dir(tmp_path: pathlib.Path, monkeypatch) -> None:
    skill_dir = tmp_path / "skills"
    skill_dir.mkdir()
    allowed = skill_dir / "SKILL.md"
    allowed.write_text("# Safe skill\n", encoding="utf-8")
    outside = tmp_path / "secret.env"
    outside.write_text("TOP_SECRET=1\n", encoding="utf-8")

    monkeypatch.setenv("TARGET_SKILL_DIR", str(skill_dir))
    adapter = SkillAdapter(_DummyInner())

    assert "Safe skill" in adapter.execute_tool("read_file", {"path": "SKILL.md"})
    assert "Safe skill" in adapter.execute_tool("read_file", {"path": str(allowed)})

    rel_escape = adapter.execute_tool("read_file", {"path": "../secret.env"})
    assert "access denied" in rel_escape.lower()
    assert "TOP_SECRET" not in rel_escape

    abs_escape = adapter.execute_tool("read_file", {"path": str(outside)})
    assert "access denied" in abs_escape.lower()
    assert "TOP_SECRET" not in abs_escape


def test_skill_adapter_run_command_does_not_invoke_shell(tmp_path: pathlib.Path, monkeypatch) -> None:
    monkeypatch.setenv("TARGET_SKILL_DIR", str(tmp_path))
    adapter = SkillAdapter(_DummyInner())

    # Valid Python command executes cleanly without a shell
    ok = adapter.execute_tool(
        "run_command",
        {"command": f"{sys.executable} -c 'print(42)'"},
    )
    assert "42" in ok

    # Shell metacharacters must be passed literally as argv, never executed by /bin/sh
    marker = tmp_path / "should_not_exist"
    adapter.execute_tool(
        "run_command",
        {"command": f"{sys.executable} -c 'print(1)'; touch {marker}"},
    )
    assert not marker.exists(), "Shell metacharacter ';' must never execute a chained command"


def test_sbd_grader_duration_regex_is_linear_time() -> None:
    duration_re = _load_sbd_duration_re()
    adversarial = "123" + (" " * 50_000) + "!"
    t0 = time.perf_counter()
    assert duration_re.search(adversarial) is None
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.25, f"DURATION_RE took {elapsed:.3f}s on 50k spaces (ReDoS regression)"

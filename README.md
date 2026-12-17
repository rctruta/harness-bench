# harness-bench — the work before the work, generalized

[![CI](https://github.com/rctruta/harness-bench/actions/workflows/test.yaml/badge.svg)](https://github.com/rctruta/harness-bench/actions/workflows/test.yaml)
[![Security Posture](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/rctruta/harness-bench/badges/sec-posture.json&cacheSeconds=300)](https://github.com/rctruta/harness-bench/actions/workflows/test.yaml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**Mission.** Before an organization deploys LLM agents over MCP servers / tool
APIs, harness-bench measures what that deployment will actually cost and where
it will actually fail: token cost per architecture, which guidance layers pay
for themselves, which model tier suffices, what states and gates the harness is
missing. It loads an adapter surface (MCP, skills, or target API), probes with
contract-driven studies, traces everything, grades what can be graded, and
reports.

Everyone ships SKILLS and MCP servers; nobody measures them. This is the
instrument.

**Provenance.** Generalized from a working, verified implementation:
`sql-benchmarks-dagster` (sqlbenchdag), where this exact loop ran end-to-end —
16 content-addressed studies, 7 models, 110+ graded runs, findings 1–21.

## Measured priors (design constraints, not opinions)

1. Harness architecture dominates model choice: 20.7× cost reduction at equal
   answer quality; specialist decomposition equalized 5 models / 2 vendors into
   one 18–35K token band.
2. Prompt guidance is the weakest lever (AGENTS.md ≈ +50K tokens/run, zero
   behavioral delta); tool schema + role prompts carry frontier models.
3. Words don't bind; gates do. Every prompt instruction was eventually ignored
   by some model; every mechanical gate held (template-first precondition,
   memory caps, tool preconditions).
4. States are DISCOVERED by probing, not designed: refusal, suspend/resume,
   librarian, needs_experiment, resource caps all emerged from cheap probe runs.
5. Uniform cross-model failure = harness defect, not model defect. The model
   ladder inside one contract makes this signature self-identifying.
6. Grade the answers deterministically or you have anecdotes; and verify the
   verifier (first grader run had a false FAIL from LaTeX notation).
7. Replication discipline: n≥3 only when estimating distributions; n=1 for
   gate verification.

## Implemented Architecture

| Component | Job |
|---|---|
| `harnessbench/adapters/` | Pluggable `TargetAdapter` surfaces: generic MCP (`mcp:stdio:...`, `mcp:http:...`), skill wrappers (`skill:<target>`), `sbd`, and `bauplan` (real, mock, and MCP mirror), loaded dynamically via `registry.py` |
| `harnessbench/contracts.py` | Content-addressed YAML study contracts: goals × models × cells × reps; `study_id = sha256(bytes)[:8]` with `expect_mode` pre-flight validation |
| `harnessbench/runner/` | Agent drivers (`monolith.py`, `specialist.py`, `orchestrator.py`, `bauplan_orchestrator.py`) with per-run isolation and `hooks.py` mechanical preconditions |
| `harnessbench/trace.py`, `trace_utils.py` | Per-turn JSONL traces (`run_start`, `model_response` + usage/served-model capture, `tool_call`/`result`, `nudge`, `delegate`, `run_end`, prompt SHA-256 provenance) |
| `harnessbench/markers.py`, `states.py` | Trace-derived behavioral markers (first tool, error loops, gate refusals, tokens/turns) and missing-state signatures |
| `harnessbench/graders/` | Deterministic answer grading (`base.py` + target ground-truth graders, PASS/PARTIAL/FAIL invariants) |
| `harnessbench/report.py`, `metrics.py` | Reproducible Markdown study reports (refuses to silently render mock traces via `MockTraceError` unless `--allow-mock` is explicit) and derived project metrics (`harness-bench metrics`) |
| `harnessbench/cli.py`, `api.py` | CLI (`check`, `run`, `grade`, `report`, `metrics`) and programmatic Python API |

## CLI Usage

```bash
# Pre-flight check API keys, adapter health, and contract expect_mode
uv run python -m harnessbench.cli check contracts/head_to_head_study.yaml --target sbd

# Dry-run or execute a study matrix (auto-grades traces unless --no-grade)
uv run python -m harnessbench.cli run contracts/head_to_head_study.yaml --target sbd --dry-run

# Grade a completed study directory and generate a report (refuses mock traces by default)
uv run python -m harnessbench.cli grade runs/<study_dir> --target sbd
uv run python -m harnessbench.cli report runs/<study_dir> --target sbd

# Print derived project metrics (machine-readable)
uv run python -m harnessbench.cli metrics
```

## Cost model (from measured data)

Probe runs cost 5–60K tokens each depending on architecture/guidance
(monolith rich-guidance worst, specialist best). A Phase-0 engagement
(2 models × 3 goals × 2 conditions, n=1) ≈ 12 runs ≈ 150–500K tokens ≈
single-digit dollars on current pricing. The report pays for itself the
first time it prevents one wrong-model or wrong-architecture default.

## Non-goals

- Not an agent framework. It measures agents; it ships only the minimal
  drivers needed to probe.
- Not a benchmark leaderboard. Results are per-target-harness, sealed and
  reproducible, not universal scores.
- No history rewriting of the reference lab: sqlbenchdag stays the citable
  origin.

---

## Installation & Quickstart

### Prerequisites
- Python 3.11+
- [`uv`](https://github.com/astral-sh/uv)

```bash
# Clone repository
git clone https://github.com/rctruta/harness-bench.git
cd harness-bench

# Sync dependencies and virtual environment
uv sync

# Activate git hooks & gates
git config core.hooksPath .githooks
```

### Running Tests & Checks

```bash
# Run deterministic unit tests (offline, fast, and free)
uv run pytest

# Optional: Run tests requiring live model provider calls
uv run pytest --run-paid

# Run all pre-commit security & lint hooks
pre-commit run --all-files
```

## Repository scaffolding

This repository's hooks and CI checks were scaffolded with [ai-agent-utils](https://github.com/rctruta/ai-agent-utils). None of them is needed to run studies; they enforce hygiene and reproducibility across human and agent contributions.

| Path | What it does |
| --- | --- |
| `.pre-commit-config.yaml`, `.gitleaks.toml`, `ruff.toml` | SHA-pinned commit checks: syntax/AST, Ruff (`E9/F/B/S`), secret detection (`gitleaks`), and [`ai-sec-gate`](https://github.com/rctruta/ai-sec-gate). |
| `.githooks/` | `pre-commit` runs the checks above; `pre-push` refuses a dirty tree or a failing test suite. Activated via `git config core.hooksPath .githooks`. |
| `.github/workflows/` | Runs the deterministic test suite, Level-4 `ai-sec-gate` + wheel hygiene, and CodeQL on pushes and pull requests to `main`. |
| `AGENTS.md` | Documents repository guardrails and boundaries for coding agents. |

## License

Licensed under the [Apache License 2.0](LICENSE).

---

<sub>Workspace bootstrapped and hardened with <a href="https://github.com/rctruta/ai-agent-utils"><code>ai-agent-utils</code></a> (<a href="https://pypi.org/project/ai-agent-utils/">PyPI</a>).</sub>

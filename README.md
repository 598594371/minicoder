# MiniCoder

A minimal repository-level coding agent built from first principles — tool loop, workspace edits, command execution, and a controlled Dev / Held-out evaluation protocol.

**Sealed held-out Pass@1 (V5):** 5/5 (100%) · DeepSeek V4 Flash · max 40 steps  
Agent freeze: `945baa433b0e5fd27ea0f6e8b8a41984376683c2`  
Full write-up: [`eval/FINAL_REPORT.md`](eval/FINAL_REPORT.md)

---

## What it does

MiniCoder takes a programming task and a local repo workspace, then iteratively:

1. Inspects and searches the codebase  
2. Edits files (`write_file` / `apply_patch`)  
3. Runs shell commands for validation  
4. Stops when the task is done (or hits step / truncation limits)

It is intentionally small: stdlib HTTP client for the model API, no agent framework dependency.

### Tools

| Tool | Role |
|------|------|
| `list_files` / `read_file` / `write_file` | Workspace I/O |
| `search_code` | Locate definitions / references |
| `apply_patch` | Precise multi-hunk edits |
| `run_command` | Local commands (tests, CLIs) |

### Layout

```
src/minicoder/          Agent, tools, model client, eval runners
scripts/                Suite / benchmark CLIs
eval/                   Controlled tasks, acceptance tests, protocol
tests/                  Unit tests for the agent itself
```

---

## Setup

Requires **Python 3.9+**.

```powershell
cd minicoder
py -3.9 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Create a `.env` in the project root (gitignored):

```env
DEEPSEEK_API_KEY=sk-...
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

`OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL` are also accepted and mapped to the DeepSeek settings by the suite scripts.

---

## Run unit tests

```powershell
$env:PYTHONPATH='src'
py -3.9 -m pytest
```

---

## Controlled evaluation

Dev and held-out follow **different** rules — see [`eval/PROTOCOL.md`](eval/PROTOCOL.md).  
Entry commands: [`eval/ENTRY.md`](eval/ENTRY.md).

Canonical suite: `eval/suites/controlled_v1.json`

| Split | Tasks | Purpose |
|-------|------:|---------|
| Dev | 4 | Iterate on the agent |
| Held-out | 5 | Sealed Pass@1 after freezing the agent |

**Categories covered:** bug · feature · refactor · construction · robustness

Always set `PYTHONPATH=src` (or use the editable install).

### Interactive CLI

```powershell
pip install -e .
# One-shot fix on a workspace:
minicoder fix ./path/to/repo "Add X and run tests"
# Built-in demo repo:
minicoder fix --demo --model deepseek-v4-flash --max-steps 20
# Multi-round variance + cost table from a sealed version dir:
minicoder report results/heldout/controlled-v1/v5
# Dev-only ablation (harness modules):
minicoder ablation eval/suites/controlled_v1.json --variant all --task-limit 1
```

### Dev

```powershell
$env:PYTHONPATH='src'
py -3.9 scripts/run_suite.py eval/suites/controlled_v1.json `
  --model deepseek-v4-flash --split dev --repeats 1 --max-steps 40
```

### Held-out Pass@1 (freeze the agent first)

```powershell
$env:PYTHONPATH='src'
py -3.9 scripts/run_suite.py eval/suites/controlled_v1.json `
  --model deepseek-v4-flash --split heldout --repeats 1 --max-steps 40
```

### Variance (optional; does not overwrite the seal)

```powershell
$env:PYTHONPATH='src'
py -3.9 scripts/run_suite.py eval/suites/controlled_v1.json `
  --model deepseek-v4-flash --split heldout --mode variance --repeats 1 --max-steps 40
```

New Pass@1 claims require bumping `version` in the suite manifest and recording a frozen agent commit.

---

## Results snapshot

| Version | Held-out Pass@1 | Notes |
|---------|----------------:|-------|
| V1 | — | Invalid (API 402) |
| V2 | 4/5 | Truncation on formatter-registry |
| V3 | 4/5 | Truncation recovery; still failed formatter |
| V4 | 3/5 | Acceptance relaxed; stochastic regression |
| **V5** | **5/5** | Sealed primary result |
| V5 variance | 4/5 | Same agent; formatter-registry unstable |

Do not present V5 as “never failed.” Earlier versions and the variance round are part of the record.

---

## License

Personal / academic project. Use and cite at your own discretion unless a license file is added later.

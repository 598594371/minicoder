# MiniCoder Controlled Evaluation — Entry Point

Canonical suite: `eval/suites/controlled_v1.json`  
(same content as `eval/benchmarks/controlled_v1.json`)

Protocol: `eval/PROTOCOL.md`  
Final report: `eval/FINAL_REPORT.md`

## Commands

Always set `PYTHONPATH=src` (or install the package editable: `pip install -e .`).

Preferred entry: `minicoder` / `py -3.9 -m minicoder.cli`.

### Interactive fix

```powershell
$env:PYTHONPATH='src'
py -3.9 -m minicoder.cli fix --demo --model deepseek-v4-flash --max-steps 20
py -3.9 -m minicoder.cli fix ./my-repo "Fix the failing tests"
```

### Multi-round report + cost table

```powershell
$env:PYTHONPATH='src'
py -3.9 -m minicoder.cli report results/heldout/controlled-v1/v5
```

### Dev ablation (harness modules; never against sealed held-out)

```powershell
$env:PYTHONPATH='src'
py -3.9 -m minicoder.cli ablation eval/suites/controlled_v1.json `
  --variant all --task-limit 1 --model deepseek-v4-flash --max-steps 40
```

### Dev (iteration OK, ≤3 repeats)

```powershell
$env:PYTHONPATH='src'
py -3.9 scripts/run_suite.py eval/suites/controlled_v1.json `
  --model deepseek-v4-flash --split dev --repeats 1 --max-steps 40
```

### Held-out Pass@1 (freeze agent first; seals under results/)

```powershell
$env:PYTHONPATH='src'
py -3.9 scripts/run_suite.py eval/suites/controlled_v1.json `
  --model deepseek-v4-flash --split heldout --repeats 1 --max-steps 40
```

### Held-out variance (does not overwrite sealed Pass@1)

```powershell
$env:PYTHONPATH='src'
py -3.9 scripts/run_suite.py eval/suites/controlled_v1.json `
  --model deepseek-v4-flash --split heldout --mode variance --repeats 1 --max-steps 40
```

`scripts/run_benchmark.py` is equivalent; prefer `run_suite.py` or `minicoder suite` for the commands above.

## Task layout

| Split | Specs |
|-------|--------|
| Dev (4) | `eval/tasks/dev/*.json` |
| Held-out (5) | `eval/tasks/heldout/*.json` |

Acceptance tests live under `eval/acceptance/{dev,heldout}/` and are **not** copied into the agent workspace until scoring.

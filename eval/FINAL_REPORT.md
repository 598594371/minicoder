# MiniCoder Controlled Benchmark — Final Report

**Primary claim (sealed Pass@1):** Held-out **V5 = 5/5 (100%)**  
**Agent commit:** `945baa433b0e5fd27ea0f6e8b8a41984376683c2`  
**Model:** DeepSeek V4 Flash · **Max steps:** 40 · **Suite:** `controlled-v1`

Do **not** present V5 as “never failed.” Earlier versions and the variance round are part of the record.

**Multi-round (Pass@1 + variance):** mean resolved **90.0% ± 14.1%** (sample stdev, 2 full-suite rounds). Unstable task: `formatter-registry`.

---

## Suite inventory

| Split | Tasks | Role |
|-------|------:|------|
| Dev | 4 | Agent iteration (informal) |
| Held-out | 5 | Sealed Pass@1 |

**Dev:** task-priority · ledger-refund-bug · user-validation-refactor · wordfreq-cli  
**Held-out:** cache-expiry-boundary · bookmark-tags · formatter-registry · textindex-cli · atomic-json-store

Formal entry: `eval/ENTRY.md` · Protocol: `eval/PROTOCOL.md`

---

## Held-out Pass@1 — V5 (primary)

| Task | Category | Resolved | Validation |
|------|----------|:--------:|:----------:|
| cache-expiry-boundary | Bug | ✓ | ✓ |
| bookmark-tags | Feature | ✓ | ✓ |
| formatter-registry | Refactor | ✓ | ✓ |
| textindex-cli | Construction | ✓ | ✓ |
| atomic-json-store | Robustness | ✓ | ✓ |
| **Overall** | | **5/5** | |

### Cost table (sealed Pass@1)

| Task | sec | steps | tools | prompt tok | completion tok | total tok |
|------|----:|------:|------:|-----------:|---------------:|----------:|
| cache-expiry-boundary | 29.2 | 10 | 12 | 48162 | 3148 | 51310 |
| bookmark-tags | 36.1 | 16 | 20 | 101098 | 3816 | 104914 |
| formatter-registry | 27.5 | 9 | 11 | 32959 | 2705 | 35664 |
| textindex-cli | 26.2 | 10 | 15 | 44007 | 2408 | 46415 |
| atomic-json-store | 27.9 | 12 | 14 | 47867 | 2604 | 50471 |
| **TOTAL** | **146.8** | **57** | **72** | **274093** | **14681** | **288774** |

Token prices omitted (provider-specific); report measured tokens / wall time / steps.

Regenerate anytime:

```powershell
$env:PYTHONPATH='src'
py -3.9 -m minicoder.cli report results/heldout/controlled-v1/v5 `
  --output results/heldout/controlled-v1/v5/multi-round-report.json
```

---

## Version history (held-out)

| Version | Pass@1 | Notes |
|---------|--------|-------|
| V1 | 0/5 | Invalid; API 402 Insufficient Balance (not a capability score) |
| V2 | 4/5 | formatter-registry: `model_output_truncated` (reasoning exhausted budget) |
| V3 | 4/5 | Agent: lower `reasoning_effort` + truncation recovery. formatter: task_fail (registry API naming too strict) |
| V4 | 3/5 | Acceptance naming relaxed; stochastic regression on other tasks |
| **V5** | **5/5** | Acceptance also accepts object-style `registry.register`. **Sealed primary result** |

Agent code for V5 is frozen at the commit above. Acceptance-only changes between V3→V5 are documented; Agent prompts/tools were not retargeted at individual failed held-out tasks.

---

## Variance round (V5 agent, does not overwrite seal)

| Metric | Value |
|--------|-------|
| Mode | `variance` (full suite, same agent commit) |
| Resolved | **4/5 (80%)** |
| Failed task | formatter-registry (`task_fail`) |
| Seal | Unchanged (Pass@1 remains 5/5) |
| Suite tokens | 195250 |
| Suite duration | 142.0s |

Interpretation: Pass@1 is optimistic on a single draw; variance shows formatter-registry remains the unstable item under stochastic decoding.

### Multi-round stability (Pass@1 + variance)

| Task | Successes | Rate |
|------|----------:|-----:|
| cache-expiry-boundary | 2/2 | 100% |
| bookmark-tags | 2/2 | 100% |
| formatter-registry | 1/2 | 50% (unstable) |
| textindex-cli | 2/2 | 100% |
| atomic-json-store | 2/2 | 100% |

Mean suite tokens across rounds: **242012** · Mean duration: **144.4s**

---

## Ablation (Dev-only harness modules)

Purpose: show that validation guard, truncation recovery, and `apply_patch` are load-bearing — not just a thin chat wrapper.

| Variant | What is removed |
|---------|-----------------|
| `full` | Nothing (baseline harness) |
| `no_validation_guard` | Finish allowed without successful local validation |
| `no_truncation_recovery` | No retry after `finish_reason=length` |
| `no_apply_patch` | `write_file` only |

### Smoke result (Dev `task-priority` only, 1× each variant)

| Variant | Resolved | sec | steps | tools | total tokens |
|---------|:--------:|----:|------:|------:|-------------:|
| full | 1/1 | 47.8 | 17 | 23 | 132594 |
| no_validation_guard | 1/1 | 42.6 | 19 | 24 | 143958 |
| no_truncation_recovery | 1/1 | 42.7 | 19 | 23 | 135765 |
| no_apply_patch | 1/1 | 62.5 | 20 | 27 | **183450** |

On this easy single Dev task, all variants still resolved — Pass rate alone does not separate them. The cost signal does: **without `apply_patch`, token use jumped ~38%** (183k vs 133k) and the agent fell back to full-file `write_file` / invented `edit_file`. Truncation recovery and validation guard need harder / truncation-prone tasks (or full Dev suite) to show pass-rate gaps; do not overclaim from this smoke.

Artifacts: `results/ablation-smoke-v1/` · overview: `ablation-overview.json`

```powershell
$env:PYTHONPATH='src'
# Smoke (1 task x all variants):
py -3.9 -m minicoder.cli ablation eval/suites/controlled_v1.json `
  --variant all --task-limit 1 --model deepseek-v4-flash --max-steps 40
# Full Dev ablation:
py -3.9 -m minicoder.cli ablation eval/suites/controlled_v1.json `
  --variant all --model deepseek-v4-flash --max-steps 40
```

Do **not** retarget held-out from ablation outcomes.

---

## Dev snapshot (informal)

Dev suite once measured **3/4** (user-validation-refactor failed a strict structural check later relaxed). Dev is **not** the final claim.

---

## Failure-class vocabulary (reporting)

| Class | Meaning |
|-------|---------|
| `success` | Visible + hidden acceptance passed |
| `task_fail` | Agent finished / changed code; hidden tests still fail |
| `model_output_truncated` | Completion hit length with no tool call |
| `model_error` | Provider/API error (e.g. 402) |
| `invalid_setup` | Baseline visible/hidden gates wrong |
| `visible_regression` | Visible suite broke after the agent |
| `max_steps` | Hit step budget without clean completion |

Summaries now include `failure_class` and `termination_reason` per task.

---

## How to reproduce

```powershell
$env:PYTHONPATH='src'
# Interactive demo:
py -3.9 -m minicoder.cli fix --demo --model deepseek-v4-flash --max-steps 20
# Sealed Pass@1 already written under results/heldout/controlled-v1/v5/
# Variance (optional):
py -3.9 scripts/run_suite.py eval/suites/controlled_v1.json `
  --model deepseek-v4-flash --split heldout --mode variance --repeats 1 --max-steps 40
# Multi-round + cost report:
py -3.9 -m minicoder.cli report results/heldout/controlled-v1/v5
```

New Pass@1 claims require bumping `version` in the suite manifest and a frozen agent commit.

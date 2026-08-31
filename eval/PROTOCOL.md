# Controlled Benchmark Protocol: Dev vs Held-out

Dev and held-out obey **different** rules. Mixing them invalidates the story.

## Dev tasks

Purpose: develop and debug the agent.

Allowed:

- Inspect traces
- Read hidden acceptance
- Rerun freely
- Modify prompt / tools / agent loop
- Optimize the agent from failures

Dev scores are **not** the final claim. They are a workshop.

### Repetition (dev)

Because the model is stochastic, a single trajectory is not enough.

- Analyze **at most 2–3** repeat runs **per** dev task.
- Use repeats to understand variance / failure modes while iterating.
- Default CLI: `--repeats 1`. Cap: `--repeats 3`.

## Held-out tasks

Purpose: one frozen measurement of a frozen agent.

Pipeline (must not be reordered):

```
baseline + task + acceptance frozen
        ↓
Agent implementation frozen
        ↓
Record Git commit
        ↓
Run (Pass@1) — 1 run / task
        ↓
Whatever the score: do not retarget the agent at these tasks
        ↓
Report Pass@1 / resolved rate
```

### Repetition (held-out)

**Primary sealed result: Pass@1**

- Exactly **1 run / task** for the first official result.
- That score is sealed under the experiment `version`.

**Optional variance round (budget permitting)**

- After Pass@1 is sealed, you may run a **second full** held-out suite (all tasks again).
- Agent must stay **unmodified** (same frozen commit).
- Purpose: estimate variance across full-suite repeats.
- Variance outputs must **not** overwrite the sealed Pass@1 / `experiment-record.json`.

**Forbidden (cherry-picking)**

```
fail → rerun that task → keep only the success
```

Selective failure reruns that replace or suppress the original outcome invalidate the claim. Report every scheduled run; do not curate successes.

### What is forbidden

After a held-out run finishes at e.g. **7/10**:

- Do **not** fix the three failures and republish as **10/10** under the same version.
- Do **not** edit prompts / tools / loop “just for those tasks” and keep the old version label.
- Do **not** cherry-pick successful reruns of failed tasks into the sealed score.

### What is required

Keep the sealed score:

```
V1: 7/10
```

If the agent is upgraded later, bump the experiment version and re-run the **entire** held-out suite as a new experiment:

```
V2: <new Pass@1 / resolved rate>
```

V1 remains on the record forever.

## Reporting

| Split    | Primary metric           | Repeats                         | Notes                                      |
|----------|--------------------------|---------------------------------|--------------------------------------------|
| Dev      | resolved rate (informal) | ≤ 3 / task                      | Debugging only                             |
| Held-out | Pass@1 / resolved rate   | 1 / task (sealed)               | Tied to `version` + `agent_commit`         |
| Held-out | variance (optional)      | 2nd full suite, agent unchanged | Separate from sealed Pass@1; no cherry-pick|

## Commands

Dev (iteration OK; ≤3 repeats per task):

```bash
# Prefer this entry (see eval/ENTRY.md)
python scripts/run_suite.py eval/suites/controlled_v1.json --split dev
python scripts/run_suite.py eval/suites/controlled_v1.json --split dev --repeats 3
```

Held-out Pass@1 (frozen; dirty agent tree is rejected):

```bash
python scripts/run_suite.py eval/suites/controlled_v1.json --split heldout
```

Held-out variance round (after Pass@1 is sealed; does not overwrite the seal):

```bash
python scripts/run_suite.py eval/suites/controlled_v1.json --split heldout --mode variance
```

Equivalent: `scripts/run_benchmark.py` with the same arguments (manifest path may be `eval/benchmarks/controlled_v1.json`).

Held-out Pass@1 results land under versioned paths and write a sealed `experiment-record.json`. A second Pass@1 for the same manifest `version` is refused unless you bump `version` for a new experiment.

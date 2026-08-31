from pathlib import Path

import copy
import json

from typing import (
    Any,
    Dict,
    List,
)

from minicoder.config import (
    AgentConfig,
)

from minicoder.evaluation import (
    EvalSpec,
    EvaluationResult,
    EvaluationRunner,
    changed_file_names,
    make_repository_diff,
    save_evaluation_summary,
    snapshot_repository,
)

from minicoder.model.client import (
    ModelClient,
)

from minicoder.model.types import (
    ModelResponse,
    ToolCall,
)


class ScriptedModel(
    ModelClient
):

    def __init__(
        self,
        responses: List[
            ModelResponse
        ],
    ) -> None:

        self.responses = list(
            responses
        )

    def complete(
        self,
        messages,
        tool_definitions,
    ) -> ModelResponse:

        if not self.responses:
            raise AssertionError(
                "No response remains."
            )

        return self.responses.pop(
            0
        )


def tool_response(
    call_id: str,
    name: str,
    arguments: Dict[str, Any],
) -> ModelResponse:

    raw_arguments = json.dumps(
        arguments
    )

    return ModelResponse(
        content="",
        tool_calls=[
            ToolCall(
                id=call_id,
                name=name,
                arguments=arguments,
                raw_arguments=(
                    raw_arguments
                ),
            )
        ],
        finish_reason="tool_calls",
        assistant_message={
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": call_id,
                    "type": "function",
                    "function": {
                        "name": name,
                        "arguments": (
                            raw_arguments
                        ),
                    },
                }
            ],
        },
    )


def final_response():
    return ModelResponse(
        content=(
            "Implemented and validated."
        ),
        tool_calls=[],
        finish_reason="stop",
        assistant_message={
            "role": "assistant",
            "content": (
                "Implemented and validated."
            ),
        },
    )


def test_snapshot_detects_changed_file(
    tmp_path: Path,
) -> None:

    file_path = (
        tmp_path / "app.py"
    )

    file_path.write_text(
        "value = 1\n",
        encoding="utf-8",
    )

    before = snapshot_repository(
        tmp_path
    )

    file_path.write_text(
        "value = 2\n",
        encoding="utf-8",
    )

    after = snapshot_repository(
        tmp_path
    )

    assert (
        changed_file_names(
            before,
            after,
        )
        == [
            "app.py"
        ]
    )


def test_snapshot_detects_added_file(
    tmp_path: Path,
) -> None:

    before = snapshot_repository(
        tmp_path
    )

    (
        tmp_path / "new.py"
    ).write_text(
        "hello = True\n",
        encoding="utf-8",
    )

    after = snapshot_repository(
        tmp_path
    )

    assert (
        changed_file_names(
            before,
            after,
        )
        == [
            "new.py"
        ]
    )


def test_repository_diff_contains_change(
    tmp_path: Path,
) -> None:

    file_path = (
        tmp_path / "app.py"
    )

    file_path.write_text(
        "value = 1\n",
        encoding="utf-8",
    )

    before = snapshot_repository(
        tmp_path
    )

    file_path.write_text(
        "value = 2\n",
        encoding="utf-8",
    )

    after = snapshot_repository(
        tmp_path
    )

    diff = make_repository_diff(
        before,
        after,
    )

    assert (
        "-value = 1"
        in diff
    )

    assert (
        "+value = 2"
        in diff
    )


def test_snapshot_ignores_pytest_cache(
    tmp_path: Path,
) -> None:

    cache = (
        tmp_path
        / ".pytest_cache"
    )

    cache.mkdir()

    (
        cache / "data"
    ).write_text(
        "temporary",
        encoding="utf-8",
    )

    snapshot = snapshot_repository(
        tmp_path
    )

    assert (
        snapshot.hashes
        == {}
    )


def test_evaluation_uses_temporary_copy(
    tmp_path: Path,
) -> None:

    # Infrastructure-only fixture:
    # baseline visible tests fail until the agent edits the
    # temp copy. Formal benchmarks must keep baselines green.
    baseline = (
        tmp_path / "baseline"
    )

    baseline.mkdir()

    (
        baseline / "value.py"
    ).write_text(
        "VALUE = 1\n",
        encoding="utf-8",
    )

    (
        baseline
        / "test_value.py"
    ).write_text(
        (
            "from value import VALUE\n\n"
            "def test_value():\n"
            "    assert VALUE == 2\n"
        ),
        encoding="utf-8",
    )

    acceptance = (
        tmp_path
        / "acceptance.py"
    )

    acceptance.write_text(
        (
            "from value import VALUE\n\n"
            "def test_hidden_value():\n"
            "    assert VALUE == 2\n"
        ),
        encoding="utf-8",
    )

    model = ScriptedModel(
        [
            tool_response(
                "write_1",
                "write_file",
                {
                    "path": "value.py",
                    "content": (
                        "VALUE = 2\n"
                    ),
                },
            ),
            tool_response(
                "validate_1",
                "run_command",
                {
                    "command": [
                        "{python}",
                        "-m",
                        "pytest",
                        "-q",
                    ],
                },
            ),
            final_response(),
        ]
    )

    spec = EvalSpec(
        name="temporary-copy",
        category="feature",
        split="dev",
        workspace=baseline,
        task="Change VALUE to 2.",
        visible_command=[
            "{python}",
            "-m",
            "pytest",
            "-q",
        ],
        acceptance_file=(
            acceptance
        ),
        acceptance_target=(
            ".minicoder_eval/"
            "test_acceptance.py"
        ),
        acceptance_command=[
            "{python}",
            "-m",
            "pytest",
            "-q",
            (
                ".minicoder_eval/"
                "test_acceptance.py"
            ),
        ],
    )

    output_dir = (
        tmp_path / "results"
    )

    runner = EvaluationRunner(
        model=model,
        agent_config=AgentConfig(
            max_steps=10
        ),
    )

    result = runner.run(
        spec,
        output_dir,
    )

    assert (
        result.visible_passed
        is True
    )

    assert (
        result.acceptance_passed
        is True
    )

    assert (
        result.resolved
        is True
    )

    assert (
        result.clean_completion
        is True
    )

    assert (
        result.actual_repo_changed
        is True
    )

    assert (
        result.changed_files
        == [
            "value.py"
        ]
    )

    # Critical assertion:
    # original benchmark baseline was untouched.
    assert (
        baseline
        / "value.py"
    ).read_text(
        encoding="utf-8"
    ) == "VALUE = 1\n"

    assert (
        ".minicoder_eval"
        not in result.changed_files
    )

    summary_path = (
        output_dir
        / "summary.json"
    )

    assert summary_path.is_file()

    summary = json.loads(
        summary_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        summary["resolved"]
        is True
    )

    assert (
        summary["clean_completion"]
        is True
    )

    assert (
        output_dir
        / "patch.diff"
    ).is_file()


def test_resolved_vs_clean_completion_metrics(
    tmp_path: Path,
) -> None:
    # Hit max_steps but code is correct:
    # resolved for benchmark, not clean_completion.
    hit_max_steps = EvaluationResult(
        name="demo",
        agent_completed=False,
        termination_reason="max_steps",
        model_steps=30,
        tool_calls=10,
        tool_failures=0,
        agent_repo_changed=True,
        validation_attempted=True,
        validation_passed=True,
        actual_repo_changed=True,
        changed_files=["a.py"],
        baseline_visible_passed=True,
        baseline_acceptance_passed=False,
        visible_passed=True,
        visible_exit_code=0,
        acceptance_passed=True,
        acceptance_exit_code=0,
        duration_sec=1.0,
        usage={},
    )

    assert hit_max_steps.resolved is True
    assert hit_max_steps.clean_completion is False

    # Clean finish without validation still fails clean_completion.
    no_validation = EvaluationResult(
        name="demo",
        agent_completed=True,
        termination_reason="completed",
        model_steps=5,
        tool_calls=3,
        tool_failures=0,
        agent_repo_changed=True,
        validation_attempted=False,
        validation_passed=False,
        actual_repo_changed=True,
        changed_files=["a.py"],
        baseline_visible_passed=True,
        baseline_acceptance_passed=False,
        visible_passed=True,
        visible_exit_code=0,
        acceptance_passed=True,
        acceptance_exit_code=0,
        duration_sec=1.0,
        usage={},
    )

    assert no_validation.resolved is True
    assert no_validation.clean_completion is False

    truncated = EvaluationResult(
        name="trunc",
        agent_completed=False,
        termination_reason="model_output_truncated",
        model_steps=3,
        tool_calls=5,
        tool_failures=0,
        agent_repo_changed=False,
        validation_attempted=False,
        validation_passed=False,
        actual_repo_changed=False,
        changed_files=[],
        baseline_visible_passed=True,
        baseline_acceptance_passed=False,
        visible_passed=True,
        visible_exit_code=0,
        acceptance_passed=False,
        acceptance_exit_code=1,
        duration_sec=1.0,
        usage={},
    )

    assert truncated.failure_class == "model_output_truncated"
    assert hit_max_steps.failure_class == "success"

    task_fail = EvaluationResult(
        name="task",
        agent_completed=True,
        termination_reason="completed",
        model_steps=10,
        tool_calls=12,
        tool_failures=0,
        agent_repo_changed=True,
        validation_attempted=True,
        validation_passed=True,
        actual_repo_changed=True,
        changed_files=["a.py"],
        baseline_visible_passed=True,
        baseline_acceptance_passed=False,
        visible_passed=True,
        visible_exit_code=0,
        acceptance_passed=False,
        acceptance_exit_code=1,
        duration_sec=1.0,
        usage={},
    )

    assert task_fail.failure_class == "task_fail"

    summary_path = tmp_path / "summary.json"
    save_evaluation_summary(
        hit_max_steps,
        summary_path,
    )

    summary = json.loads(
        summary_path.read_text(
            encoding="utf-8"
        )
    )

    assert summary["resolved"] is True
    assert summary["clean_completion"] is False
    assert summary["failure_class"] == "success"

from __future__ import annotations

import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Set,
)

from minicoder.agent import (
    AgentRunResult,
    MiniCoderAgent,
)

from minicoder.config import (
    AgentConfig,
)

from minicoder.model.client import (
    ModelClient,
)

from minicoder.tools.base import (
    Workspace,
)

from minicoder.tools.registry import (
    create_default_registry,
)


_IGNORE_NAMES = {
    ".git",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
}


_SECRET_MARKERS = (
    "API_KEY",
    "TOKEN",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "CREDENTIAL",
    "PRIVATE_KEY",
)


@dataclass
class EvalSpec:
    name: str

    category: str

    split: str

    workspace: Path

    task: str

    visible_command: List[str]

    acceptance_file: Path

    acceptance_target: str

    acceptance_command: List[str]


@dataclass
class EvaluatorCommandResult:
    ok: bool

    exit_code: Optional[int]

    timed_out: bool

    duration_sec: float

    output: str


@dataclass
class EvaluationResult:
    name: str

    agent_completed: bool

    termination_reason: str

    model_steps: int

    tool_calls: int

    tool_failures: int

    agent_repo_changed: bool

    validation_attempted: bool

    validation_passed: bool

    actual_repo_changed: bool

    changed_files: List[str]

    baseline_visible_passed: bool

    baseline_acceptance_passed: bool

    visible_passed: bool

    visible_exit_code: Optional[int]

    acceptance_passed: bool

    acceptance_exit_code: Optional[int]

    duration_sec: float

    usage: Dict[str, int]

    @property
    def valid_benchmark_setup(
        self,
    ) -> bool:
        # Visible suite already green; hidden
        # acceptance must fail before the agent.
        return (
            self.baseline_visible_passed
            and not self.baseline_acceptance_passed
        )

    @property
    def resolved(
        self,
    ) -> bool:
        # Code correctness only (ignores agent exit reason).
        return (
            self.visible_passed
            and self.acceptance_passed
        )

    @property
    def clean_completion(
        self,
    ) -> bool:
        # Agent control-flow quality + acceptance.
        return (
            self.agent_completed
            and self.validation_passed
            and self.acceptance_passed
        )

    @property
    def failure_class(
        self,
    ) -> str:
        """
        Coarse outcome label for reporting.

        Distinguishes infrastructure / model-limit failures
        from genuine task failures after the agent ran.
        """

        if self.resolved:
            return "success"

        if not self.valid_benchmark_setup:
            return "invalid_setup"

        reason = self.termination_reason

        if reason in {
            "model_error",
            "model_output_truncated",
            "empty_final_response",
        }:
            return reason

        if not self.acceptance_passed:
            if self.visible_passed:
                return "task_fail"
            return "visible_regression"

        if reason == "max_steps":
            return "max_steps"

        return reason or "unknown"


@dataclass
class RepositorySnapshot:
    hashes: Dict[str, str]

    texts: Dict[str, str]


def load_eval_spec(
    path: Path,
    project_root: Path,
) -> EvalSpec:

    path = Path(path)

    project_root = Path(
        project_root
    ).resolve()

    data = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    required = {
        "name",
        "category",
        "split",
        "workspace",
        "task",
        "visible_command",
        "acceptance_file",
        "acceptance_target",
        "acceptance_command",
    }

    missing = (
        required - set(data)
    )

    if missing:
        raise ValueError(
            "Evaluation spec is missing fields: {}".format(
                ", ".join(
                    sorted(missing)
                )
            )
        )

    allowed_categories = {
        "bug",
        "feature",
        "refactor",
        "construction",
        "robustness",
    }

    category = str(
        data["category"]
    )

    if (
        category
        not in allowed_categories
    ):
        raise ValueError(
            "Unknown evaluation category: {}".format(
                category
            )
        )

    split = str(
        data["split"]
    )

    if split not in {
        "dev",
        "heldout",
    }:
        raise ValueError(
            "split must be 'dev' or 'heldout'."
        )

    return EvalSpec(
        name=str(
            data["name"]
        ),
        category=category,
        split=split,
        workspace=(
            project_root
            / str(
                data["workspace"]
            )
        ).resolve(),
        task=str(
            data["task"]
        ),
        visible_command=[
            str(item)
            for item
            in data[
                "visible_command"
            ]
        ],
        acceptance_file=(
            project_root
            / str(
                data["acceptance_file"]
            )
        ).resolve(),
        acceptance_target=str(
            data["acceptance_target"]
        ),
        acceptance_command=[
            str(item)
            for item
            in data[
                "acceptance_command"
            ]
        ],
    )


class EvaluationRunner:
    """
    Run one coding task in an isolated temporary copy.

    Acceptance tests are injected only after the agent has
    completely finished.
    """

    def __init__(
        self,
        model: ModelClient,
        agent_config: Optional[
            AgentConfig
        ] = None,
        evaluator_timeout_sec: float = 120.0,
        on_event: Optional[
            Callable[[str], None]
        ] = None,
        include_apply_patch: bool = True,
    ) -> None:

        if agent_config is None:
            agent_config = (
                AgentConfig()
            )

        self.model = model

        self.agent_config = (
            agent_config
        )

        self.evaluator_timeout_sec = (
            evaluator_timeout_sec
        )

        self.on_event = on_event

        self.include_apply_patch = (
            include_apply_patch
        )

    def run(
        self,
        spec: EvalSpec,
        output_dir: Path,
    ) -> EvaluationResult:

        started = (
            time.monotonic()
        )

        output_dir = Path(
            output_dir
        )

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        if not spec.workspace.is_dir():
            raise ValueError(
                "Baseline workspace does not exist: {}".format(
                    spec.workspace
                )
            )

        if not spec.acceptance_file.is_file():
            raise ValueError(
                "Acceptance file does not exist: {}".format(
                    spec.acceptance_file
                )
            )

        console_lines: List[
            str
        ] = []

        def emit(
            message: str,
        ) -> None:

            console_lines.append(
                message
            )

            if self.on_event is not None:
                self.on_event(
                    message
                )

        with tempfile.TemporaryDirectory(
            prefix="minicoder-eval-"
        ) as temporary_root:

            temporary_root_path = Path(
                temporary_root
            )

            workspace_path = (
                temporary_root_path
                / "workspace"
            )

            self._copy_baseline(
                spec.workspace,
                workspace_path,
            )

            before = (
                snapshot_repository(
                    workspace_path
                )
            )

            baseline_visible_result = (
                self._run_evaluator_command(
                    command=(
                        spec.visible_command
                    ),
                    cwd=workspace_path,
                )
            )

            (
                output_dir
                / "baseline-visible.txt"
            ).write_text(
                self._status_report(
                    baseline_visible_result
                ),
                encoding="utf-8",
            )

            acceptance_target = (
                workspace_path
                / spec.acceptance_target
            )

            acceptance_target.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            shutil.copy2(
                spec.acceptance_file,
                acceptance_target,
            )

            baseline_acceptance_result = (
                self._run_evaluator_command(
                    command=(
                        spec.acceptance_command
                    ),
                    cwd=workspace_path,
                )
            )

            (
                output_dir
                / "baseline-acceptance.txt"
            ).write_text(
                self._status_report(
                    baseline_acceptance_result
                ),
                encoding="utf-8",
            )

            if acceptance_target.exists():
                acceptance_target.unlink()

            emit(
                "Baseline visible: {}".format(
                    "PASS"
                    if baseline_visible_result.ok
                    else "FAIL"
                )
            )

            emit(
                "Baseline acceptance: {} (expected FAIL)".format(
                    "PASS"
                    if baseline_acceptance_result.ok
                    else "FAIL"
                )
            )

            workspace = Workspace(
                workspace_path
            )

            registry = (
                create_default_registry(
                    workspace,
                    command_timeout_sec=(
                        self.agent_config
                        .command_timeout_sec
                    ),
                    max_command_output_chars=(
                        self.agent_config
                        .max_tool_output_chars
                    ),
                    include_apply_patch=(
                        self.include_apply_patch
                    ),
                )
            )

            agent = MiniCoderAgent(
                model=self.model,
                tools=registry,
                config=(
                    self.agent_config
                ),
                on_event=emit,
            )

            emit(
                "Evaluation task: {}".format(
                    spec.name
                )
            )

            agent_result = agent.run(
                spec.task
            )

            # Important:
            # snapshot immediately after the agent finishes,
            # before hidden tests exist in the workspace.
            after = (
                snapshot_repository(
                    workspace_path
                )
            )

            changed_files = (
                changed_file_names(
                    before,
                    after,
                )
            )

            patch = make_repository_diff(
                before,
                after,
            )

            (
                output_dir
                / "patch.diff"
            ).write_text(
                patch,
                encoding="utf-8",
            )

            visible_result = (
                self._run_evaluator_command(
                    command=(
                        spec.visible_command
                    ),
                    cwd=workspace_path,
                )
            )

            (
                output_dir
                / "visible-tests.txt"
            ).write_text(
                self._status_report(
                    visible_result
                ),
                encoding="utf-8",
            )

            acceptance_target.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            # Hidden test is introduced only now.
            shutil.copy2(
                spec.acceptance_file,
                acceptance_target,
            )

            acceptance_result = (
                self._run_evaluator_command(
                    command=(
                        spec.acceptance_command
                    ),
                    cwd=workspace_path,
                )
            )

            (
                output_dir
                / "acceptance-tests.txt"
            ).write_text(
                self._status_report(
                    acceptance_result
                ),
                encoding="utf-8",
            )

            if (
                agent_result.trace
                is not None
            ):
                agent_result.trace.save_json(
                    output_dir
                    / "trace.json"
                )

            (
                output_dir
                / "console.txt"
            ).write_text(
                "\n".join(
                    console_lines
                )
                + "\n",
                encoding="utf-8",
            )

            duration_sec = (
                time.monotonic()
                - started
            )

            result = EvaluationResult(
                name=spec.name,
                agent_completed=(
                    agent_result.completed
                ),
                termination_reason=(
                    agent_result
                    .termination_reason
                ),
                model_steps=(
                    agent_result.steps
                ),
                tool_calls=(
                    agent_result
                    .tool_calls
                ),
                tool_failures=(
                    agent_result
                    .tool_failures
                ),
                agent_repo_changed=(
                    agent_result
                    .repo_changed
                ),
                validation_attempted=(
                    agent_result
                    .validation_attempted
                ),
                validation_passed=(
                    agent_result
                    .validation_passed
                ),
                actual_repo_changed=(
                    before.hashes
                    != after.hashes
                ),
                changed_files=(
                    changed_files
                ),
                baseline_visible_passed=(
                    baseline_visible_result.ok
                ),
                baseline_acceptance_passed=(
                    baseline_acceptance_result.ok
                ),
                visible_passed=(
                    visible_result.ok
                ),
                visible_exit_code=(
                    visible_result
                    .exit_code
                ),
                acceptance_passed=(
                    acceptance_result.ok
                ),
                acceptance_exit_code=(
                    acceptance_result
                    .exit_code
                ),
                duration_sec=(
                    duration_sec
                ),
                usage=dict(
                    agent_result.usage
                ),
            )

            save_evaluation_summary(
                result,
                output_dir
                / "summary.json",
            )

            return result

    def _status_report(
        self,
        result: EvaluatorCommandResult,
    ) -> str:

        status = (
            "PASS"
            if result.ok
            else "FAIL"
        )

        return (
            status
            + "\n\n"
            + result.output
            + "\n"
        )

    def _copy_baseline(
        self,
        source: Path,
        destination: Path,
    ) -> None:

        def ignore(
            directory: str,
            names: List[str],
        ) -> Set[str]:

            ignored: Set[
                str
            ] = set()

            for name in names:

                if (
                    name in _IGNORE_NAMES
                    or name.endswith(
                        ".pyc"
                    )
                ):
                    ignored.add(
                        name
                    )

            return ignored

        shutil.copytree(
            source,
            destination,
            ignore=ignore,
        )

    def _run_evaluator_command(
        self,
        command: List[str],
        cwd: Path,
    ) -> EvaluatorCommandResult:

        normalized = [
            (
                sys.executable
                if item
                == "{python}"
                else item
            )
            for item in command
        ]

        environment = (
            self._clean_environment()
        )

        started = (
            time.monotonic()
        )

        try:
            completed = subprocess.run(
                normalized,
                cwd=str(cwd),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=(
                    self.evaluator_timeout_sec
                ),
                shell=False,
                env=environment,
            )

        except subprocess.TimeoutExpired as exc:

            duration = (
                time.monotonic()
                - started
            )

            stdout = (
                exc.stdout
                if isinstance(
                    exc.stdout,
                    str,
                )
                else ""
            )

            stderr = (
                exc.stderr
                if isinstance(
                    exc.stderr,
                    str,
                )
                else ""
            )

            output = (
                "[evaluator timeout]\n"
                + stdout
                + "\n"
                + stderr
            )

            return EvaluatorCommandResult(
                ok=False,
                exit_code=None,
                timed_out=True,
                duration_sec=duration,
                output=output,
            )

        duration = (
            time.monotonic()
            - started
        )

        output = (
            "[stdout]\n"
            + completed.stdout
            + "\n[stderr]\n"
            + completed.stderr
        )

        return EvaluatorCommandResult(
            ok=(
                completed.returncode
                == 0
            ),
            exit_code=(
                completed.returncode
            ),
            timed_out=False,
            duration_sec=duration,
            output=output,
        )

    def _clean_environment(
        self,
    ) -> Dict[str, str]:

        environment = dict(
            os.environ
        )

        for key in list(
            environment
        ):

            upper = (
                key.upper()
            )

            if any(
                marker in upper
                for marker
                in _SECRET_MARKERS
            ):
                environment.pop(
                    key,
                    None,
                )

        environment[
            "PYTHONIOENCODING"
        ] = "utf-8"

        return environment

def snapshot_repository(
    root: Path,
) -> RepositorySnapshot:

    root = Path(
        root
    ).resolve()

    hashes: Dict[
        str,
        str,
    ] = {}

    texts: Dict[
        str,
        str,
    ] = {}

    for path in sorted(
        root.rglob("*")
    ):

        if not path.is_file():
            continue

        relative = (
            path.relative_to(
                root
            )
            .as_posix()
        )

        if _should_ignore_path(
            relative
        ):
            continue

        try:
            data = (
                path.read_bytes()
            )
        except OSError:
            continue

        hashes[relative] = (
            hashlib.sha256(
                data
            ).hexdigest()
        )

        try:
            texts[relative] = (
                data.decode(
                    "utf-8"
                )
            )
        except UnicodeDecodeError:
            pass

    return RepositorySnapshot(
        hashes=hashes,
        texts=texts,
    )


def changed_file_names(
    before: RepositorySnapshot,
    after: RepositorySnapshot,
) -> List[str]:

    names = (
        set(before.hashes)
        | set(after.hashes)
    )

    changed = [
        name
        for name in names
        if (
            before.hashes.get(name)
            != after.hashes.get(name)
        )
    ]

    return sorted(
        changed
    )


def make_repository_diff(
    before: RepositorySnapshot,
    after: RepositorySnapshot,
) -> str:

    changed = changed_file_names(
        before,
        after,
    )

    pieces: List[
        str
    ] = []

    for name in changed:

        before_text = (
            before.texts.get(
                name
            )
        )

        after_text = (
            after.texts.get(
                name
            )
        )

        if (
            before_text is None
            and after_text is None
        ):
            pieces.append(
                "Binary file changed: {}\n".format(
                    name
                )
            )
            continue

        old_lines = (
            []
            if before_text is None
            else before_text.splitlines(
                keepends=True
            )
        )

        new_lines = (
            []
            if after_text is None
            else after_text.splitlines(
                keepends=True
            )
        )

        old_name = (
            "/dev/null"
            if before_text is None
            else "a/{}".format(
                name
            )
        )

        new_name = (
            "/dev/null"
            if after_text is None
            else "b/{}".format(
                name
            )
        )

        diff = difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=old_name,
            tofile=new_name,
        )

        pieces.extend(
            diff
        )

    return "".join(
        pieces
    )


def save_evaluation_summary(
    result: EvaluationResult,
    path: Path,
) -> None:

    data = asdict(
        result
    )

    # dataclass @property is not included by asdict()
    data["resolved"] = (
        result.resolved
    )
    data["clean_completion"] = (
        result.clean_completion
    )
    data["valid_benchmark_setup"] = (
        result.valid_benchmark_setup
    )
    data["failure_class"] = (
        result.failure_class
    )

    serialized = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
    )

    Path(path).write_text(
        serialized + "\n",
        encoding="utf-8",
    )


def _should_ignore_path(
    relative: str,
) -> bool:

    parts = (
        relative.split("/")
    )

    if any(
        part in _IGNORE_NAMES
        for part in parts
    ):
        return True

    if relative.endswith(
        ".pyc"
    ):
        return True

    return False
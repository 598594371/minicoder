from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time

from pathlib import Path
from typing import Any, Dict, List

from minicoder.tools.base import (
    BaseTool,
    ToolError,
    ToolResult,
)


SENSITIVE_ENV_MARKERS = (
    "API_KEY",
    "TOKEN",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "CREDENTIAL",
    "PRIVATE_KEY",
)


class RunCommandTool(BaseTool):

    name = "run_command"

    description = (
        "Execute a local command inside the repository workspace. "
        "Always provide command as an array of argument strings. "
        "Use {python} for the current Python interpreter, which is "
        "portable across Windows, macOS, and Linux. "
        "Example: "
        '["{python}", "-m", "pytest", "-q"]. '
        "Shell operators are not supported."
    )

    input_schema: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "command": {
                "type": "array",
                "items": {
                    "type": "string",
                },
                "minItems": 1,
                "description": (
                    "Command program and arguments as a JSON array. "
                    "Use {python} for the current Python interpreter. "
                    "Example: "
                    '["{python}", "-m", "pytest", "-q"]. '
                    "Do not pass a shell command string."
                ),
            },
            "cwd": {
                "type": "string",
                "description": (
                    "Working directory relative to the "
                    "repository root."
                ),
                "default": ".",
            },
        },
        "required": [
            "command",
        ],
        "additionalProperties": False,
    }

    def __init__(
        self,
        workspace,
        timeout_sec: float = 30.0,
        max_output_chars: int = 12000,
    ) -> None:

        super().__init__(
            workspace
        )

        if timeout_sec <= 0:
            raise ValueError(
                "timeout_sec must be greater than 0."
            )

        if max_output_chars < 500:
            raise ValueError(
                "max_output_chars must be at least 500."
            )

        self.timeout_sec = timeout_sec
        self.max_output_chars = max_output_chars

    def run(
        self,
        command,
        cwd: str = ".",
    ) -> ToolResult:

        command = self._normalize_command(
            command
        )

        self._validate_command(
            command
        )

        working_directory = (
            self.workspace.resolve(
                cwd,
                must_exist=True,
            )
        )

        if not working_directory.is_dir():
            raise ToolError(
                "Command cwd is not a directory: {}".format(
                    cwd
                )
            )

        environment = (
            self._build_environment()
        )

        popen_kwargs = {
            "args": command,
            "cwd": str(
                working_directory
            ),
            "env": environment,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "shell": False,
        }

        if os.name == "posix":
            popen_kwargs[
                "start_new_session"
            ] = True

        started_at = time.monotonic()

        try:
            process = subprocess.Popen(
                **popen_kwargs
            )

        except FileNotFoundError as exc:
            raise ToolError(
                "Command executable was not found: {}".format(
                    command[0]
                )
            ) from exc

        except PermissionError as exc:
            raise ToolError(
                "Permission denied while executing: {}".format(
                    command[0]
                )
            ) from exc

        except OSError as exc:
            raise ToolError(
                "Could not start command: {}".format(
                    command[0]
                )
            ) from exc

        timed_out = False

        try:
            stdout, stderr = (
                process.communicate(
                    timeout=self.timeout_sec
                )
            )

        except subprocess.TimeoutExpired:

            timed_out = True

            self._terminate_process(
                process
            )

            stdout, stderr = (
                process.communicate()
            )

        duration_sec = (
            time.monotonic()
            - started_at
        )

        return_code = (
            process.returncode
        )

        output = self._render_output(
            stdout=stdout,
            stderr=stderr,
            return_code=return_code,
            timed_out=timed_out,
        )

        output, truncated = (
            self._truncate_output(
                output
            )
        )

        relative_cwd = (
            self.workspace.relative_path(
                working_directory
            )
        )

        ok = (
            not timed_out
            and return_code == 0
        )

        error_type = None

        if timed_out:
            error_type = (
                "command_timeout"
            )

        elif return_code != 0:
            error_type = (
                "command_failed"
            )

        return ToolResult(
            ok=ok,
            output=output,
            metadata={
                "cwd": relative_cwd,
                "exit_code": return_code,
                "timed_out": timed_out,
                "duration_sec": round(
                    duration_sec,
                    3,
                ),
                "truncated": truncated,
                "error_type": error_type,
            },
        )

    def _normalize_command(
        self,
        command,
    ) -> List[str]:

        if isinstance(
            command,
            list,
        ):

            normalized = command

        elif isinstance(
            command,
            str,
        ):

            stripped = (
                command.strip()
            )

            try:
                parsed = json.loads(
                    stripped
                )

            except json.JSONDecodeError as exc:

                raise ToolError(
                    "command must be a JSON-style list "
                    "of argument strings. Example: "
                    '["{python}", "-m", "pytest", "-q"].'
                ) from exc

            if not isinstance(
                parsed,
                list,
            ):

                raise ToolError(
                    "command JSON must decode "
                    "to a list."
                )

            normalized = parsed

        else:

            raise ToolError(
                "command must be a list of strings."
            )

        result: List[str] = []

        for argument in normalized:

            if argument == "{python}":

                result.append(
                    sys.executable
                )

            else:

                result.append(
                    argument
                )

        return self._rewrite_windows_aliases(
            result
        )

    def _rewrite_windows_aliases(
        self,
        command: List[str],
    ) -> List[str]:
        """
        Map a few common Unix utilities to Windows-safe forms.

        Only rewrites when the first token is a known Unix command
        name. Keeps argument semantics best-effort; complex shell
        pipelines are still unsupported (argv list only).
        """

        if os.name != "nt" or not command:
            return command

        executable = Path(
            command[0]
        ).name.lower()

        args = command[1:]

        if executable in {
            "ls",
            "dir",
        }:
            # Prefer a portable listing via Python.
            target = args[0] if args else "."
            script = (
                "import os,sys;"
                "p=sys.argv[1];"
                "print('\\n'.join(os.listdir(p)) "
                "if os.path.isdir(p) else p)"
            )
            return [
                sys.executable,
                "-c",
                script,
                target,
            ]

        if executable in {
            "rm",
            "del",
            "unlink",
        }:
            targets = [
                item
                for item in args
                if not item.startswith("-")
            ]
            if not targets:
                return command
            script = (
                "import os,sys,shutil;"
                "p=sys.argv[1];"
                "os.remove(p) if os.path.isfile(p) "
                "else shutil.rmtree(p)"
            )
            # Delete sequentially when multiple paths.
            # run_command executes one argv list; handle first path.
            return [
                sys.executable,
                "-c",
                script,
                targets[0],
            ]

        if executable == "cat":
            if not args:
                return command
            script = (
                "import pathlib,sys;"
                "sys.stdout.write("
                "pathlib.Path(sys.argv[1]).read_text("
                "encoding='utf-8',errors='replace'))"
            )
            return [
                sys.executable,
                "-c",
                script,
                args[0],
            ]

        if executable in {
            "touch",
        }:
            if not args:
                return command
            script = (
                "import pathlib,sys;"
                "pathlib.Path(sys.argv[1]).touch()"
            )
            return [
                sys.executable,
                "-c",
                script,
                args[0],
            ]

        return command

    def _validate_command(
        self,
        command: List[str],
    ) -> None:

        if not isinstance(
            command,
            list,
        ):
            raise ToolError(
                "command must be a list of strings."
            )

        if not command:
            raise ToolError(
                "command must not be empty."
            )

        for index, argument in enumerate(
            command
        ):

            if not isinstance(
                argument,
                str,
            ):
                raise ToolError(
                    "command argument {} must be a string.".format(
                        index
                    )
                )

            if argument == "":
                raise ToolError(
                    "command argument {} must not be empty.".format(
                        index
                    )
                )

    def _build_environment(
        self,
    ) -> Dict[str, str]:
        """
        Inherit the normal execution environment while removing
        likely secrets such as model API keys.

        The model client runs in the parent MiniCoder process and
        does not need to expose its API key to repository commands.
        """

        environment = dict(
            os.environ
        )

        for key in list(
            environment.keys()
        ):

            upper_key = key.upper()

            if any(
                marker in upper_key
                for marker
                in SENSITIVE_ENV_MARKERS
            ):
                environment.pop(
                    key,
                    None,
                )

        environment.setdefault(
            "PYTHONIOENCODING",
            "utf-8",
        )

        return environment

    def _terminate_process(
        self,
        process,
    ) -> None:
        """
        Best-effort process cleanup after a timeout.

        On POSIX systems the command is started in a new process
        session, so we can terminate its process group as well.
        """

        if process.poll() is not None:
            return

        if os.name == "posix":

            try:
                os.killpg(
                    os.getpgid(
                        process.pid
                    ),
                    signal.SIGKILL,
                )

            except (
                ProcessLookupError,
                PermissionError,
            ):
                try:
                    process.kill()
                except OSError:
                    pass

        else:

            try:
                process.kill()
            except OSError:
                pass

    def _render_output(
        self,
        stdout: str,
        stderr: str,
        return_code: int,
        timed_out: bool,
    ) -> str:

        if timed_out:
            status = (
                "Command timed out after "
                "{:.2f} seconds.".format(
                    self.timeout_sec
                )
            )
        else:
            status = (
                "Command exited with code {}.".format(
                    return_code
                )
            )

        stdout_text = (
            stdout.rstrip()
            if stdout
            else "<empty>"
        )

        stderr_text = (
            stderr.rstrip()
            if stderr
            else "<empty>"
        )

        return (
            "{}\n\n"
            "[stdout]\n"
            "{}\n\n"
            "[stderr]\n"
            "{}".format(
                status,
                stdout_text,
                stderr_text,
            )
        )

    def _truncate_output(
        self,
        text: str,
    ):
        if (
            len(text)
            <= self.max_output_chars
        ):
            return text, False

        marker = (
            "\n\n... <command output truncated> ...\n\n"
        )

        available = (
            self.max_output_chars
            - len(marker)
        )

        head_size = (
            available // 3
        )

        tail_size = (
            available
            - head_size
        )

        truncated = (
            text[:head_size]
            + marker
            + text[-tail_size:]
        )

        return truncated, True
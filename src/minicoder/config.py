from __future__ import annotations

import os

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentConfig:
    """
    Runtime limits for the MiniCoder agent.
    """

    max_steps: int = 20

    command_timeout_sec: float = 30.0

    max_tool_output_chars: int = 12_000

    max_context_chars: int = 60_000

    repeated_action_limit: int = 3

    require_validation_after_change: bool = True

    validation_guard_limit: int = 2

    # Recoveries after finish_reason=length with no tool calls.
    truncation_recovery_limit: int = 2


@dataclass(frozen=True)
class DeepSeekConfig:
    """
    Configuration for the DeepSeek V4 model client.

    API keys are intentionally not stored in this object.
    They are read from the environment by DeepSeekClient.
    """

    model: str = "deepseek-v4-pro"

    base_url: str = "https://api.deepseek.com"

    api_key_env: str = "DEEPSEEK_API_KEY"

    request_timeout_sec: float = 120.0

    thinking_enabled: bool = True

    # Prefer low so tool calls retain completion budget.
    reasoning_effort: str = "low"

    max_tokens: int = 8192

    def __post_init__(
        self,
    ) -> None:

        if self.reasoning_effort not in {
            "low",
            "high",
            "max",
        }:
            raise ValueError(
                "reasoning_effort must be one of: "
                "low, high, max."
            )

        if self.request_timeout_sec <= 0:
            raise ValueError(
                "request_timeout_sec must be greater than 0."
            )

        if self.max_tokens <= 0:
            raise ValueError(
                "max_tokens must be greater than 0."
            )

    @classmethod
    def from_env(
        cls,
    ) -> "DeepSeekConfig":
        """
        Build configuration while allowing safe,
        non-secret environment overrides.
        """

        reasoning_effort = os.environ.get(
            "DEEPSEEK_REASONING_EFFORT",
            "low",
        )

        max_tokens_raw = os.environ.get(
            "DEEPSEEK_MAX_TOKENS",
            "8192",
        )

        try:
            max_tokens = int(
                max_tokens_raw
            )
        except ValueError as exc:
            raise ValueError(
                "DEEPSEEK_MAX_TOKENS must be an integer."
            ) from exc

        return cls(
            model=os.environ.get(
                "DEEPSEEK_MODEL",
                "deepseek-v4-pro",
            ),
            base_url=os.environ.get(
                "DEEPSEEK_BASE_URL",
                "https://api.deepseek.com",
            ),
            reasoning_effort=(
                reasoning_effort
            ),
            max_tokens=max_tokens,
        )

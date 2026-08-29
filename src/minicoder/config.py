from dataclasses import dataclass


@dataclass(frozen=True)
class AgentConfig:
    """Runtime limits owned by our agent, not by the model provider."""

    max_steps: int = 20

    command_timeout_sec: int = 30

    max_tool_output_chars: int = 12_000

    max_context_chars: int = 60_000

    repeated_action_limit: int = 3
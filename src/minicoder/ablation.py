from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from minicoder.config import (
    AgentConfig,
)


ABLATION_VARIANTS = (
    "full",
    "no_validation_guard",
    "no_truncation_recovery",
    "no_apply_patch",
)


@dataclass(frozen=True)
class AblationVariant:
    """One controlled ablation of the MiniCoder harness."""

    name: str

    description: str

    agent_config: AgentConfig

    include_apply_patch: bool = True


def build_ablation_variant(
    name: str,
    *,
    max_steps: int = 40,
    base: Optional[AgentConfig] = None,
) -> AblationVariant:
    """
    Construct a named ablation.

    Variants (Dev only; do not retarget held-out seals):
      full                     — default agent
      no_validation_guard      — allow finish without validated tests
      no_truncation_recovery   — no recovery after finish_reason=length
      no_apply_patch           — write_file only (no apply_patch tool)
    """

    if name not in ABLATION_VARIANTS:
        raise ValueError(
            "Unknown ablation variant {!r}. "
            "Expected one of: {}.".format(
                name,
                ", ".join(
                    ABLATION_VARIANTS
                ),
            )
        )

    if base is None:
        base = AgentConfig(
            max_steps=max_steps,
        )
    else:
        base = AgentConfig(
            max_steps=max_steps,
            command_timeout_sec=(
                base.command_timeout_sec
            ),
            max_tool_output_chars=(
                base.max_tool_output_chars
            ),
            max_context_chars=(
                base.max_context_chars
            ),
            repeated_action_limit=(
                base.repeated_action_limit
            ),
            require_validation_after_change=(
                base.require_validation_after_change
            ),
            validation_guard_limit=(
                base.validation_guard_limit
            ),
            truncation_recovery_limit=(
                base.truncation_recovery_limit
            ),
        )

    if name == "full":

        return AblationVariant(
            name=name,
            description=(
                "Full MiniCoder harness "
                "(validation guard + truncation "
                "recovery + apply_patch)."
            ),
            agent_config=base,
            include_apply_patch=True,
        )

    if name == "no_validation_guard":

        config = AgentConfig(
            max_steps=base.max_steps,
            command_timeout_sec=(
                base.command_timeout_sec
            ),
            max_tool_output_chars=(
                base.max_tool_output_chars
            ),
            max_context_chars=(
                base.max_context_chars
            ),
            repeated_action_limit=(
                base.repeated_action_limit
            ),
            require_validation_after_change=False,
            validation_guard_limit=0,
            truncation_recovery_limit=(
                base.truncation_recovery_limit
            ),
        )

        return AblationVariant(
            name=name,
            description=(
                "Disable validation-after-change guard."
            ),
            agent_config=config,
            include_apply_patch=True,
        )

    if name == "no_truncation_recovery":

        config = AgentConfig(
            max_steps=base.max_steps,
            command_timeout_sec=(
                base.command_timeout_sec
            ),
            max_tool_output_chars=(
                base.max_tool_output_chars
            ),
            max_context_chars=(
                base.max_context_chars
            ),
            repeated_action_limit=(
                base.repeated_action_limit
            ),
            require_validation_after_change=(
                base.require_validation_after_change
            ),
            validation_guard_limit=(
                base.validation_guard_limit
            ),
            truncation_recovery_limit=0,
        )

        return AblationVariant(
            name=name,
            description=(
                "Disable truncation recovery "
                "(finish_reason=length)."
            ),
            agent_config=config,
            include_apply_patch=True,
        )

    # no_apply_patch
    return AblationVariant(
        name=name,
        description=(
            "Remove apply_patch; keep write_file only."
        ),
        agent_config=base,
        include_apply_patch=False,
    )


def list_ablation_variants(
    *,
    max_steps: int = 40,
) -> List[AblationVariant]:

    return [
        build_ablation_variant(
            name,
            max_steps=max_steps,
        )
        for name in ABLATION_VARIANTS
    ]

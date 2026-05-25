"""Validate an agent YAML file against the swarm agent schema."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import ValidationError
from swarm_core.agents.errors import AgentLoadError
from swarm_core.agents.schema import AgentDefinition


@dataclass
class ValidationResult:
    path: Path
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load_agent_file(path: Path) -> AgentDefinition:
    """Load and validate a single agent YAML file.

    Raises ``AgentLoadError`` on parse/schema failure or missing prompt files.
    """
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise AgentLoadError(f"{path}: invalid YAML: {exc}") from exc

    if raw is None:
        raise AgentLoadError(f"{path}: empty YAML document")
    if not isinstance(raw, dict):
        raise AgentLoadError(
            f"{path}: expected a mapping at the top level, got {type(raw).__name__}"
        )

    try:
        agent = AgentDefinition.model_validate(raw)
    except ValidationError as exc:
        raise AgentLoadError(f"{path}: invalid agent definition:\n{exc}") from exc

    # Verify that referenced prompt files exist relative to the YAML location.
    base = path.parent
    system_path = (base / agent.system_prompt_path).resolve()
    if not system_path.is_file():
        raise AgentLoadError(
            f"agent {agent.id!r}: system_prompt_path does not exist: {system_path}"
        )
    if agent.plan_prompt_path is not None:
        plan_path = (base / agent.plan_prompt_path).resolve()
        if not plan_path.is_file():
            raise AgentLoadError(
                f"agent {agent.id!r}: plan_prompt_path does not exist: {plan_path}"
            )

    return agent


def validate_agent(path: Path) -> ValidationResult:
    """Load and validate a single agent YAML. Returns a ValidationResult."""
    try:
        agent = load_agent_file(path)
        warnings: list[str] = []
        # Warn if max_iterations is very high
        if agent.max_iterations > 10:
            warnings.append(
                f"max_iterations={agent.max_iterations} is unusually high"
            )
        return ValidationResult(path=path, ok=True, warnings=warnings)
    except Exception as exc:
        return ValidationResult(path=path, ok=False, errors=[str(exc)])

"""Load, validate, and register agent definitions from a directory of YAML files."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import yaml
from pydantic import ValidationError

from .errors import AgentLoadError, DuplicateAgentError
from .schema import AgentDefinition


class AgentRegistry:
    """In-memory registry of loaded agents, keyed by id.

    Backs the `/agents` HTTP routes and the planner's agent selection. Built
    by `load_agents_dir`; do not mutate after construction.
    """

    def __init__(self) -> None:
        self._by_id: dict[str, AgentDefinition] = {}
        self._sources: dict[str, Path] = {}

    def add(self, definition: AgentDefinition, source: Path) -> None:
        if definition.id in self._by_id:
            existing = self._sources[definition.id]
            raise DuplicateAgentError(
                f"agent id {definition.id!r} declared in both {existing} and {source}"
            )
        self._by_id[definition.id] = definition
        self._sources[definition.id] = source

    def list(self) -> list[AgentDefinition]:
        return list(self._by_id.values())

    def get(self, agent_id: str) -> AgentDefinition | None:
        return self._by_id.get(agent_id)

    def source(self, agent_id: str) -> Path | None:
        return self._sources.get(agent_id)

    def __len__(self) -> int:
        return len(self._by_id)

    def __contains__(self, agent_id: object) -> bool:
        return agent_id in self._by_id

    def __iter__(self) -> Iterator[AgentDefinition]:
        return iter(self._by_id.values())


def load_agents_dir(path: Path) -> AgentRegistry:
    """Load every ``*.yaml`` / ``*.yml`` file in ``path`` as an agent.

    On any parse, schema, or prompt-file error, raises ``AgentLoadError`` with
    the offending path baked into the message. Duplicate ids raise
    ``DuplicateAgentError``.

    An empty directory is valid (returns an empty registry); a missing
    directory is not.
    """
    if not path.exists():
        raise AgentLoadError(f"agents directory does not exist: {path}")
    if not path.is_dir():
        raise AgentLoadError(f"agents path is not a directory: {path}")

    registry = AgentRegistry()
    yaml_files = sorted([*path.glob("*.yaml"), *path.glob("*.yml")])

    for yaml_path in yaml_files:
        definition = _load_one(yaml_path)
        _check_prompt_files(definition, yaml_path.parent)
        registry.add(definition, yaml_path)

    return registry


def _load_one(path: Path) -> AgentDefinition:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise AgentLoadError(f"{path}: invalid YAML: {e}") from e

    if raw is None:
        raise AgentLoadError(f"{path}: empty YAML document")
    if not isinstance(raw, dict):
        raise AgentLoadError(
            f"{path}: expected a mapping at the top level, got {type(raw).__name__}"
        )

    try:
        return AgentDefinition.model_validate(raw)
    except ValidationError as e:
        raise AgentLoadError(f"{path}: invalid agent definition:\n{e}") from e


def _check_prompt_files(definition: AgentDefinition, base: Path) -> None:
    system_path = (base / definition.system_prompt_path).resolve()
    if not system_path.is_file():
        raise AgentLoadError(
            f"agent {definition.id!r}: system_prompt_path does not exist: {system_path}"
        )
    if definition.plan_prompt_path is not None:
        plan_path = (base / definition.plan_prompt_path).resolve()
        if not plan_path.is_file():
            raise AgentLoadError(
                f"agent {definition.id!r}: plan_prompt_path does not exist: {plan_path}"
            )

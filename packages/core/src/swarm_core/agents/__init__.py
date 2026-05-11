"""Agent schema, loader, and registry.

This package owns the foundational data model for the platform: the YAML-backed
`AgentDefinition` and the loader that reads, validates, and registers agents at
startup. See PROJECT_PLAN.md ("THE AGENT DEFINITION SCHEMA") for the contract.
"""

from .errors import AgentError, AgentLoadError, DuplicateAgentError
from .loader import AgentRegistry, load_agents_dir
from .schema import (
    Abilities,
    AgentDefinition,
    CostTier,
    ModelSelection,
)

__all__ = [
    "Abilities",
    "AgentDefinition",
    "AgentError",
    "AgentLoadError",
    "AgentRegistry",
    "CostTier",
    "DuplicateAgentError",
    "ModelSelection",
    "load_agents_dir",
]

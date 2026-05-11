"""The agent definition schema — the spine of the platform.

Every downstream feature (planner, orchestrator, spidergraph UI, registry) reads
from `AgentDefinition`. The schema is intentionally strict (`extra="forbid"`)
so that typos in community-contributed YAML are caught at load time rather than
silently ignored.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Kebab-case: lowercase letters/digits, dash-separated, must start with a letter.
_ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

# A score is an integer 0..100. Used for every ability axis.
AbilityScores = dict[str, int]

# `local` is for agents that prefer a self-hosted model (Ollama, vLLM, etc.) —
# zero variable cost but capability-bounded. Lets users budget-filter ("show
# me agents that run free") and lets the planner avoid pairing a `local`-only
# agent with a task that demands `premium` reasoning.
CostTier = Literal["cheap", "standard", "premium", "local"]


def _validate_scores(scores: AbilityScores) -> AbilityScores:
    for key, value in scores.items():
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"score for {key!r} must be an integer, got {value!r}")
        if not 0 <= value <= 100:
            raise ValueError(f"score for {key!r} must be in [0, 100], got {value}")
    return scores


class Abilities(BaseModel):
    """The three spidergraph axes.

    Each axis is an open map of `name -> 0..100`. New languages / domains /
    task types may be added by any agent; the planner ranks agents by score.
    """

    model_config = ConfigDict(extra="forbid")

    languages: AbilityScores = Field(default_factory=dict)
    domains: AbilityScores = Field(default_factory=dict)
    task_types: AbilityScores = Field(default_factory=dict)

    @field_validator("languages", "domains", "task_types")
    @classmethod
    def _check_scores(cls, v: AbilityScores) -> AbilityScores:
        return _validate_scores(v)


class ModelSelection(BaseModel):
    """Preferred model + ordered fallbacks.

    Users can override either at the agent or platform level; this is the
    agent author's recommended default.

    `provider` is optional. When set, it applies to both `preferred` and every
    `fallback` entry — Phase 0 does not support cross-provider fallback in a
    single agent declaration. Recognised values are `anthropic`, `openai`,
    `google`, `ollama`; plugins may register additional providers.

    When `provider` is omitted, the runtime infers it from the model id (e.g.
    `claude-*` → anthropic, `gpt-*` → openai) once multi-provider routing
    lands in Phase 2.
    """

    model_config = ConfigDict(extra="forbid")

    preferred: str = Field(min_length=1)
    provider: str | None = None
    fallback: list[str] = Field(default_factory=list)
    # Sampling temperature for this agent's calls. `None` defers to the
    # provider / caller default. Anthropic accepts 0..1; OpenAI 0..2. We
    # accept the wider range and rely on the provider to clamp / error.
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)


class AgentDefinition(BaseModel):
    """A YAML-backed agent definition.

    See PROJECT_PLAN.md → "THE AGENT DEFINITION SCHEMA" for the authoritative
    description of each field. The shape here mirrors the YAML exactly.
    """

    model_config = ConfigDict(
        extra="forbid",
        # `model` is a top-level field; opt out of Pydantic's `model_` protection
        # so we can use it without warnings.
        protected_namespaces=(),
    )

    id: str
    name: str = Field(min_length=1)
    version: str = "0.0.1"
    description: str = ""

    abilities: Abilities = Field(default_factory=Abilities)

    model: ModelSelection

    context_window_target: int = Field(default=100_000, gt=0)
    max_iterations: int = Field(
        default=5,
        gt=0,
        description=(
            "Maximum number of self-correction iterations the orchestrator "
            "will grant this agent on a single task. One iteration = one "
            "model call (plus any tool calls it makes within that turn); "
            "a failed output-schema check or reviewer rejection consumes one "
            "iteration and triggers a retry until this limit is reached."
        ),
    )
    cost_tier: CostTier = "standard"

    # Freeform discovery tags surfaced in Phase 4's agent registry. Convention
    # is lowercase kebab-case (e.g. `backend`, `ml-ops`, `bug-fix`) but the
    # schema does not enforce casing — only uniqueness.
    tags: list[str] = Field(default_factory=list)

    tools: list[str] = Field(default_factory=list)

    # Paths are relative to the YAML file that declares the agent.
    # The loader resolves them and verifies the files exist.
    system_prompt_path: str = Field(min_length=1)
    plan_prompt_path: str | None = None

    # Identifier of a known output format. Phase 1 will introduce a registry;
    # Phase 0 just records the string.
    output_schema: str | None = None

    @field_validator("id")
    @classmethod
    def _kebab(cls, v: str) -> str:
        if not _ID_RE.fullmatch(v):
            raise ValueError(
                f"id must be kebab-case (lowercase letters/digits separated by '-'), "
                f"got {v!r}"
            )
        return v

    @field_validator("tools")
    @classmethod
    def _unique_tools(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("tools must be unique")
        return v

    @field_validator("tags")
    @classmethod
    def _unique_tags(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("tags must be unique")
        return v

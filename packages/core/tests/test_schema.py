"""Tests for the agent definition Pydantic schema."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from swarm_core.agents import AgentDefinition


def _minimal_kwargs(**overrides):
    base = {
        "id": "backend-coder",
        "name": "Backend Coder",
        "model": {"preferred": "claude-opus-4-7"},
        "system_prompt_path": "./prompts/backend-coder.system.md",
    }
    base.update(overrides)
    return base


def test_minimal_definition_is_valid() -> None:
    defn = AgentDefinition.model_validate(_minimal_kwargs())
    assert defn.id == "backend-coder"
    assert defn.cost_tier == "standard"
    assert defn.max_iterations == 5
    assert defn.context_window_target == 100_000
    assert defn.abilities.languages == {}
    assert defn.model.fallback == []


def test_full_definition_round_trips() -> None:
    payload = {
        "id": "backend-coder",
        "name": "Backend Coder",
        "version": "0.1.0",
        "description": "Implements backend logic",
        "abilities": {
            "languages": {"python": 95, "typescript": 80},
            "domains": {"api_design": 90, "ui": 10},
            "task_types": {"implementation": 95, "testing": 50},
        },
        "model": {
            "preferred": "claude-opus-4-7",
            "provider": "anthropic",
            "fallback": ["claude-sonnet-4-6", "gpt-5"],
            "temperature": 0.7,
        },
        "context_window_target": 100_000,
        "max_iterations": 5,
        "cost_tier": "premium",
        "tags": ["backend", "python", "api"],
        "tools": ["read_file", "write_file", "run_tests"],
        "system_prompt_path": "./prompts/backend-coder.system.md",
        "plan_prompt_path": "./prompts/backend-coder.plan.md",
        "output_schema": "code_changes",
    }
    defn = AgentDefinition.model_validate(payload)
    assert defn.cost_tier == "premium"
    assert defn.abilities.languages["python"] == 95
    assert defn.tools == ["read_file", "write_file", "run_tests"]
    assert defn.tags == ["backend", "python", "api"]
    assert defn.model.fallback == ["claude-sonnet-4-6", "gpt-5"]
    assert defn.model.provider == "anthropic"
    assert defn.model.temperature == 0.7


@pytest.mark.parametrize(
    "bad_id",
    [
        "BackendCoder",       # uppercase
        "backend_coder",      # underscore
        "1backend",           # leading digit
        "-backend",           # leading dash
        "backend-",           # trailing dash
        "backend--coder",     # consecutive dashes
        "",                   # empty
    ],
)
def test_rejects_non_kebab_ids(bad_id: str) -> None:
    with pytest.raises(ValidationError, match=r"kebab-case|at least"):
        AgentDefinition.model_validate(_minimal_kwargs(id=bad_id))


def test_rejects_extra_top_level_fields() -> None:
    with pytest.raises(ValidationError, match="extra"):
        AgentDefinition.model_validate(_minimal_kwargs(unexpected="oops"))


def test_rejects_extra_ability_axis() -> None:
    with pytest.raises(ValidationError):
        AgentDefinition.model_validate(
            _minimal_kwargs(abilities={"languages": {"python": 95}, "made_up": {}})
        )


def test_rejects_out_of_range_score() -> None:
    with pytest.raises(ValidationError, match=r"\[0, 100\]"):
        AgentDefinition.model_validate(
            _minimal_kwargs(abilities={"languages": {"python": 101}})
        )


def test_rejects_non_int_score() -> None:
    with pytest.raises(ValidationError, match="integer"):
        AgentDefinition.model_validate(
            _minimal_kwargs(abilities={"languages": {"python": "high"}})
        )


def test_rejects_invalid_cost_tier() -> None:
    with pytest.raises(ValidationError):
        AgentDefinition.model_validate(_minimal_kwargs(cost_tier="ultra"))


@pytest.mark.parametrize("tier", ["cheap", "standard", "premium", "local"])
def test_accepts_all_cost_tiers(tier: str) -> None:
    defn = AgentDefinition.model_validate(_minimal_kwargs(cost_tier=tier))
    assert defn.cost_tier == tier


def test_model_provider_defaults_to_none() -> None:
    defn = AgentDefinition.model_validate(_minimal_kwargs())
    assert defn.model.provider is None
    assert defn.model.temperature is None


def test_temperature_range_enforced() -> None:
    with pytest.raises(ValidationError):
        AgentDefinition.model_validate(
            _minimal_kwargs(
                model={"preferred": "claude-opus-4-7", "temperature": -0.1}
            )
        )
    with pytest.raises(ValidationError):
        AgentDefinition.model_validate(
            _minimal_kwargs(
                model={"preferred": "claude-opus-4-7", "temperature": 2.1}
            )
        )


def test_temperature_at_bounds() -> None:
    for t in (0.0, 1.0, 2.0):
        defn = AgentDefinition.model_validate(
            _minimal_kwargs(
                model={"preferred": "claude-opus-4-7", "temperature": t}
            )
        )
        assert defn.model.temperature == t


def test_tags_default_empty() -> None:
    defn = AgentDefinition.model_validate(_minimal_kwargs())
    assert defn.tags == []


def test_rejects_duplicate_tags() -> None:
    with pytest.raises(ValidationError, match="unique"):
        AgentDefinition.model_validate(
            _minimal_kwargs(tags=["backend", "backend"])
        )


def test_rejects_extra_model_field() -> None:
    with pytest.raises(ValidationError, match="extra"):
        AgentDefinition.model_validate(
            _minimal_kwargs(
                model={"preferred": "claude-opus-4-7", "made_up": "value"}
            )
        )


def test_rejects_duplicate_tools() -> None:
    with pytest.raises(ValidationError, match="unique"):
        AgentDefinition.model_validate(
            _minimal_kwargs(tools=["read_file", "read_file"])
        )


def test_rejects_zero_context_window() -> None:
    with pytest.raises(ValidationError):
        AgentDefinition.model_validate(_minimal_kwargs(context_window_target=0))


def test_requires_model_preferred() -> None:
    payload = _minimal_kwargs()
    payload.pop("model")
    with pytest.raises(ValidationError):
        AgentDefinition.model_validate(payload)

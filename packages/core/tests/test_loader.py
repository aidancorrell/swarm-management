"""Tests for the YAML agent loader."""

from __future__ import annotations

from pathlib import Path

import pytest
from swarm_core.agents import (
    AgentLoadError,
    DuplicateAgentError,
    load_agents_dir,
)

_VALID_AGENT_YAML = """\
id: backend-coder
name: Backend Coder
version: 0.1.0
description: Implements backend logic
abilities:
  languages:
    python: 95
  domains:
    api_design: 90
  task_types:
    implementation: 95
model:
  preferred: claude-opus-4-7
  fallback:
    - claude-sonnet-4-6
context_window_target: 100000
max_iterations: 5
cost_tier: premium
tools:
  - read_file
  - write_file
system_prompt_path: ./prompts/backend-coder.system.md
output_schema: code_changes
"""


def _write_agent(dir: Path, filename: str, body: str) -> None:
    (dir / filename).write_text(body, encoding="utf-8")


def _write_prompt(dir: Path, rel: str, body: str = "system prompt") -> None:
    path = dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def test_loads_valid_agent(tmp_path: Path) -> None:
    _write_agent(tmp_path, "backend-coder.yaml", _VALID_AGENT_YAML)
    _write_prompt(tmp_path, "prompts/backend-coder.system.md")

    registry = load_agents_dir(tmp_path)
    assert len(registry) == 1
    assert "backend-coder" in registry
    agent = registry.get("backend-coder")
    assert agent is not None
    assert agent.cost_tier == "premium"
    assert agent.tools == ["read_file", "write_file"]
    assert registry.source("backend-coder") == tmp_path / "backend-coder.yaml"


def test_empty_dir_returns_empty_registry(tmp_path: Path) -> None:
    registry = load_agents_dir(tmp_path)
    assert len(registry) == 0
    assert registry.list() == []


def test_missing_dir_raises(tmp_path: Path) -> None:
    with pytest.raises(AgentLoadError, match="does not exist"):
        load_agents_dir(tmp_path / "does-not-exist")


def test_invalid_yaml_raises_with_path(tmp_path: Path) -> None:
    _write_agent(tmp_path, "broken.yaml", "id: backend-coder\n  bad: indent")
    with pytest.raises(AgentLoadError, match=r"broken\.yaml") as exc:
        load_agents_dir(tmp_path)
    assert "invalid YAML" in str(exc.value)


def test_invalid_schema_raises_with_path(tmp_path: Path) -> None:
    _write_agent(tmp_path, "bad.yaml", "id: BadID\nname: X\n")
    with pytest.raises(AgentLoadError, match=r"bad\.yaml"):
        load_agents_dir(tmp_path)


def test_top_level_must_be_mapping(tmp_path: Path) -> None:
    _write_agent(tmp_path, "list.yaml", "- one\n- two\n")
    with pytest.raises(AgentLoadError, match="mapping"):
        load_agents_dir(tmp_path)


def test_empty_yaml_doc_raises(tmp_path: Path) -> None:
    _write_agent(tmp_path, "empty.yaml", "")
    with pytest.raises(AgentLoadError, match="empty YAML"):
        load_agents_dir(tmp_path)


def test_missing_system_prompt_raises(tmp_path: Path) -> None:
    _write_agent(tmp_path, "backend-coder.yaml", _VALID_AGENT_YAML)
    # don't write the prompt file
    with pytest.raises(AgentLoadError, match="system_prompt_path"):
        load_agents_dir(tmp_path)


def test_missing_plan_prompt_raises(tmp_path: Path) -> None:
    body = _VALID_AGENT_YAML + "plan_prompt_path: ./prompts/backend-coder.plan.md\n"
    _write_agent(tmp_path, "backend-coder.yaml", body)
    _write_prompt(tmp_path, "prompts/backend-coder.system.md")
    # plan prompt not written
    with pytest.raises(AgentLoadError, match="plan_prompt_path"):
        load_agents_dir(tmp_path)


def test_duplicate_ids_raise(tmp_path: Path) -> None:
    _write_agent(tmp_path, "a.yaml", _VALID_AGENT_YAML)
    _write_agent(tmp_path, "b.yaml", _VALID_AGENT_YAML)
    _write_prompt(tmp_path, "prompts/backend-coder.system.md")
    with pytest.raises(DuplicateAgentError, match="backend-coder"):
        load_agents_dir(tmp_path)


def test_picks_up_both_yaml_and_yml_extensions(tmp_path: Path) -> None:
    _write_agent(tmp_path, "a.yaml", _VALID_AGENT_YAML)
    _write_agent(
        tmp_path,
        "b.yml",
        _VALID_AGENT_YAML.replace("backend-coder", "frontend-coder").replace(
            "Backend Coder", "Frontend Coder"
        ),
    )
    _write_prompt(tmp_path, "prompts/backend-coder.system.md")
    _write_prompt(tmp_path, "prompts/frontend-coder.system.md")
    registry = load_agents_dir(tmp_path)
    assert len(registry) == 2
    assert {a.id for a in registry.list()} == {"backend-coder", "frontend-coder"}

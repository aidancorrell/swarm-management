"""Scaffold a new agent directory from a template."""

from __future__ import annotations

from pathlib import Path

YAML_TEMPLATE = """\
id: "{agent_id}"
name: "{name}"
version: "0.1.0"
description: "Describe what this agent does."

abilities:
  languages:
    python: 80
  domains:
    api_design: 70
  task_types:
    implementation: 80

model:
  preferred: "claude-sonnet-4-6"
  provider: "anthropic"
  fallback: []
  temperature: 0.3

context_window_target: 100000
max_iterations: 5
cost_tier: "standard"
tags: ["{agent_id}"]

tools:
  - "read_file"
  - "write_file"
  - "list_files"

system_prompt_path: "./prompts/{agent_id}.system.md"
output_schema: "code_changes"
"""

PROMPT_TEMPLATE = """\
You are {name}, a specialized AI agent in the swarm platform.

# Your role

{description}

# Guidelines

- Be concise and precise.
- Use your tools to read context before writing code.
- Write clean, well-structured output.
"""


def scaffold_agent(
    output_dir: Path, agent_id: str, name: str, description: str
) -> list[Path]:
    """Create an agent directory with YAML + system prompt boilerplate.

    Returns the list of files created: ``[yaml_path, prompt_path]``.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    prompts_dir = output_dir / "prompts"
    prompts_dir.mkdir(exist_ok=True)

    yaml_path = output_dir / f"{agent_id}.yaml"
    prompt_path = prompts_dir / f"{agent_id}.system.md"

    yaml_path.write_text(YAML_TEMPLATE.format(agent_id=agent_id, name=name))
    prompt_path.write_text(PROMPT_TEMPLATE.format(name=name, description=description))

    return [yaml_path, prompt_path]

"""swarm-agent CLI — validate, scaffold, and test agent definitions."""

from __future__ import annotations

import sys
from pathlib import Path

import click
from rich import print as rprint
from rich.console import Console

from .harness import run_agent_test
from .scaffold import scaffold_agent
from .validate import validate_agent

console = Console()


@click.group()
def main() -> None:
    """swarm-agent — tools for authoring and validating swarm agents."""


@main.command("validate")
@click.argument(
    "paths", nargs=-1, type=click.Path(exists=True, path_type=Path), required=True
)
def cmd_validate(paths: tuple[Path, ...]) -> None:
    """Validate one or more agent YAML files."""
    all_ok = True
    for path in paths:
        result = validate_agent(path)
        if result.ok:
            status = "[green]✓[/green]"
        else:
            status = "[red]✗[/red]"
            all_ok = False
        rprint(f"{status} {path}")
        for err in result.errors:
            rprint(f"  [red]ERROR:[/red] {err}")
        for warn in result.warnings:
            rprint(f"  [yellow]WARN:[/yellow] {warn}")
    sys.exit(0 if all_ok else 1)


def _find_community_dir(start: Path) -> Path | None:
    """Walk up from `start` looking for `packages/agents/community`.

    Returns the community dir path if found in any ancestor of `start`
    (including `start` itself), else None. Lets `swarm-agent new
    --community` Just Work when run from anywhere inside the repo.
    """
    cur = start.resolve()
    for parent in (cur, *cur.parents):
        candidate = parent / "packages" / "agents" / "community"
        if candidate.is_dir():
            return candidate
    return None


@main.command("new")
@click.argument("agent_id")
@click.option("--name", default=None, help="Display name (defaults to title-cased agent_id)")
@click.option("--description", default="A swarm agent.", help="Short description")
@click.option(
    "--output-dir",
    default=".",
    type=click.Path(path_type=Path),
    help="Where to write the agent files",
)
@click.option(
    "--community",
    is_flag=True,
    default=False,
    help=(
        "Drop the agent into packages/agents/community/ in the swarm repo. "
        "Walks up from the current directory to find it; --output-dir wins "
        "if both are set."
    ),
)
def cmd_new(
    agent_id: str,
    name: str | None,
    description: str,
    output_dir: Path,
    community: bool,
) -> None:
    """Scaffold a new agent directory with boilerplate YAML and system prompt."""
    if name is None:
        name = agent_id.replace("-", " ").title()
    # If --community is set and the caller didn't override --output-dir,
    # try to locate the community dir by walking up from cwd.
    if community and str(output_dir) == ".":
        community_dir = _find_community_dir(Path.cwd())
        if community_dir is None:
            rprint(
                "[red]ERROR:[/red] --community set but could not find "
                "packages/agents/community/ in any parent of the current "
                "directory. Run from inside the swarm repo, or pass "
                "--output-dir explicitly."
            )
            sys.exit(1)
        output_dir = community_dir
    agent_dir = output_dir / agent_id
    files = scaffold_agent(agent_dir, agent_id, name, description)
    rprint(f"[green]Created[/green] agent [bold]{agent_id}[/bold]")
    for f in files:
        rprint(f"  {f}")
    rprint(f"\nValidate with: [cyan]swarm-agent validate {agent_dir / agent_id}.yaml[/cyan]")


@main.command("test")
@click.argument("path", type=click.Path(exists=True, path_type=Path))
@click.option("--prompt", default="Write a hello world program.", help="Test prompt")
@click.option("--response", default="Task completed.", help="Fake LLM response")
def cmd_test(path: Path, prompt: str, response: str) -> None:
    """Run an agent against a fake LLM response (smoke test)."""
    result = run_agent_test(path, prompt, response)
    if result.ok:
        rprint(
            f"[green]✓[/green] Agent [bold]{result.agent_id}[/bold] loaded and ran successfully"
        )
        rprint(f"  Prompt: {result.prompt[:60]}...")
        rprint(f"  Response: {result.response[:60]}")
    else:
        rprint(f"[red]✗[/red] Agent test failed: {result.error}")
        sys.exit(1)

"""swarm CLI — power-user interface for the swarm platform.

Commands:
  swarm agents list               — list loaded agents
  swarm agents install <id>       — install a community agent
  swarm jobs list                 — list recent jobs
  swarm jobs status <job-id>      — show a job's status
  swarm run "<prompt>"            — run the architect agent
  swarm registry list             — browse the community registry
"""

from __future__ import annotations

import sys

import click
import httpx
from rich.console import Console
from rich.table import Table

console = Console()

DEFAULT_API_URL = "http://localhost:8000"


def _api_url(ctx_obj: dict) -> str:
    return ctx_obj.get("api_url", DEFAULT_API_URL)


def _get(ctx_obj: dict, path: str) -> httpx.Response:
    url = f"{_api_url(ctx_obj)}{path}"
    try:
        resp = httpx.get(url, timeout=15.0)
        resp.raise_for_status()
        return resp
    except httpx.ConnectError:
        console.print(f"[red]Cannot connect to API at {_api_url(ctx_obj)}[/red]")
        sys.exit(1)
    except httpx.HTTPStatusError as exc:
        console.print(f"[red]API error {exc.response.status_code}: {exc.response.text}[/red]")
        sys.exit(1)


def _post(ctx_obj: dict, path: str, json: dict) -> httpx.Response:
    url = f"{_api_url(ctx_obj)}{path}"
    try:
        resp = httpx.post(url, json=json, timeout=30.0)
        resp.raise_for_status()
        return resp
    except httpx.ConnectError:
        console.print(f"[red]Cannot connect to API at {_api_url(ctx_obj)}[/red]")
        sys.exit(1)
    except httpx.HTTPStatusError as exc:
        console.print(f"[red]API error {exc.response.status_code}: {exc.response.text}[/red]")
        sys.exit(1)


# ---------------------------------------------------------------------------
# Root group
# ---------------------------------------------------------------------------


@click.group()
@click.option(
    "--api-url",
    default=None,
    envvar="SWARM_API_URL",
    help=f"Swarm API base URL (default: {DEFAULT_API_URL})",
)
@click.pass_context
def main(ctx: click.Context, api_url: str | None) -> None:
    """swarm — power-user CLI for the swarm platform."""
    ctx.ensure_object(dict)
    ctx.obj["api_url"] = api_url or DEFAULT_API_URL


# ---------------------------------------------------------------------------
# agents
# ---------------------------------------------------------------------------


@main.group()
def agents() -> None:
    """Manage and inspect agents."""


@agents.command("list")
@click.pass_context
def agents_list(ctx: click.Context) -> None:
    """List all loaded agents."""
    resp = _get(ctx.obj, "/agents")
    data = resp.json()

    if not data:
        console.print("[yellow]No agents loaded.[/yellow]")
        return

    table = Table(title="Agents", show_header=True, header_style="bold cyan")
    table.add_column("ID", style="bold")
    table.add_column("Name")
    table.add_column("Cost Tier")
    table.add_column("Tags")
    table.add_column("Model")

    for agent in data:
        table.add_row(
            agent.get("id", ""),
            agent.get("name", ""),
            agent.get("cost_tier", ""),
            ", ".join(agent.get("tags", [])),
            agent.get("model", {}).get("preferred", ""),
        )

    console.print(table)


@agents.command("install")
@click.argument("agent_id")
@click.pass_context
def agents_install(ctx: click.Context, agent_id: str) -> None:
    """Install a community agent by ID."""
    console.print(f"[cyan]Installing agent '{agent_id}'...[/cyan]")
    resp = _post(ctx.obj, "/registry/install", {"agent_id": agent_id})
    result = resp.json()
    agent_info = result.get("agent", {})
    console.print(f"[green]Installed:[/green] {agent_info.get('name', agent_id)}")
    console.print(f"  Path: {result.get('path', '')}")


# ---------------------------------------------------------------------------
# jobs
# ---------------------------------------------------------------------------


@main.group()
def jobs() -> None:
    """Inspect and manage jobs."""


@jobs.command("list")
@click.pass_context
def jobs_list(ctx: click.Context) -> None:
    """List recent jobs."""
    resp = _get(ctx.obj, "/jobs")
    data = resp.json()

    if not data:
        console.print("[yellow]No jobs found.[/yellow]")
        return

    STATUS_STYLE = {
        "completed": "green",
        "failed": "red",
        "running": "blue",
        "pending": "yellow",
        "cancelled": "dim",
    }

    table = Table(title="Jobs", show_header=True, header_style="bold cyan")
    table.add_column("Job ID", style="bold")
    table.add_column("Status")
    table.add_column("Tasks (done/total)")
    table.add_column("Started")

    for job in data[:20]:
        tasks = job.get("tasks", {})
        total = len(tasks)
        done = sum(1 for t in tasks.values() if t.get("status") == "completed")
        status = job.get("status", "unknown")
        style = STATUS_STYLE.get(status, "")
        table.add_row(
            job.get("job_id", ""),
            f"[{style}]{status}[/{style}]" if style else status,
            f"{done}/{total}",
            job.get("started_at", "")[:19],
        )

    console.print(table)


@jobs.command("status")
@click.argument("job_id")
@click.pass_context
def jobs_status(ctx: click.Context, job_id: str) -> None:
    """Show the status of a specific job."""
    resp = _get(ctx.obj, f"/jobs/{job_id}")
    job = resp.json()

    console.print(f"\n[bold]Job:[/bold] {job.get('job_id')}")
    console.print(f"[bold]Status:[/bold] {job.get('status')}")
    console.print(f"[bold]Started:[/bold] {job.get('started_at', '')[:19]}")
    if job.get("finished_at"):
        console.print(f"[bold]Finished:[/bold] {job.get('finished_at', '')[:19]}")
    if job.get("error"):
        console.print(f"[red]Error:[/red] {job.get('error')}")

    tasks = job.get("tasks", {})
    if tasks:
        table = Table(title="Tasks", show_header=True, header_style="bold")
        table.add_column("Task ID", style="dim")
        table.add_column("Agent")
        table.add_column("Status")
        table.add_column("Iterations", justify="right")

        STATUS_STYLE = {
            "completed": "green",
            "failed": "red",
            "running": "blue",
            "pending": "yellow",
            "skipped": "dim",
        }
        for task_id, task in tasks.items():
            status = task.get("status", "unknown")
            style = STATUS_STYLE.get(status, "")
            table.add_row(
                task_id,
                task.get("agent_id", ""),
                f"[{style}]{status}[/{style}]" if style else status,
                str(task.get("iterations", 0)),
            )
        console.print(table)


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------


@main.command("run")
@click.argument("prompt")
@click.option("--agent", default="architect", show_default=True, help="Agent ID to run")
@click.pass_context
def run_cmd(ctx: click.Context, prompt: str, agent: str) -> None:
    """Run an agent with a prompt and stream output."""
    api_url = _api_url(ctx.obj)
    url = f"{api_url}/agents/{agent}/run"

    console.print(f"[cyan]Running agent '{agent}'...[/cyan]\n")

    try:
        with httpx.stream(
            "POST",
            url,
            json={"prompt": prompt, "max_tokens": 8192},
            timeout=120.0,
        ) as resp:
            if resp.status_code != 200:
                body = resp.read().decode()
                console.print(f"[red]API error {resp.status_code}: {body}[/red]")
                sys.exit(1)
            for chunk in resp.iter_text():
                console.print(chunk, end="")
        console.print()  # Final newline
    except httpx.ConnectError:
        console.print(f"[red]Cannot connect to API at {api_url}[/red]")
        sys.exit(1)


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------


@main.group()
def registry() -> None:
    """Browse the community agent registry."""


@registry.command("list")
@click.pass_context
def registry_list(ctx: click.Context) -> None:
    """List agents available in the community registry."""
    resp = _get(ctx.obj, "/registry")
    data = resp.json()
    agents_list = data.get("agents", [])

    if not agents_list:
        console.print("[yellow]No agents in registry.[/yellow]")
        return

    table = Table(
        title=f"Community Registry (v{data.get('version', '?')})",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("ID", style="bold")
    table.add_column("Name")
    table.add_column("Version")
    table.add_column("Author")
    table.add_column("Cost Tier")
    table.add_column("Tags")

    for agent in agents_list:
        table.add_row(
            agent.get("id", ""),
            agent.get("name", ""),
            agent.get("version", ""),
            agent.get("author", ""),
            agent.get("cost_tier", ""),
            ", ".join(agent.get("tags", [])),
        )

    console.print(table)

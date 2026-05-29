"""swarm CLI — power-user interface for the swarm platform.

Commands:
  swarm agents list               — list loaded agents
  swarm agents install <id>       — install a community agent
  swarm jobs list                 — list recent jobs
  swarm jobs status <job-id>      — show a job's status
  swarm jobs download <id>        — extract a job's workspace.zip
  swarm jobs spec <id>            — print the architect spec for a job
  swarm jobs plan <id>            — print the validated plan JSON
  swarm scaffold "<prompt>"       — end-to-end prompt → scaffolded project
  swarm run "<prompt>"            — run the architect agent
  swarm registry list             — browse the community registry
"""

from __future__ import annotations

import io
import sys
import time
import zipfile
from pathlib import Path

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


@jobs.command("download")
@click.argument("job_id")
@click.option(
    "--to",
    "target_dir",
    default=None,
    help="Directory to extract the workspace into. Defaults to ./<job_id>/. Required for greenfield runs; existing-repo runs you usually just want the PR.",
)
@click.option(
    "--zip",
    "as_zip",
    is_flag=True,
    default=False,
    help="Save the raw .zip instead of extracting. Combine with --to for a custom path.",
)
@click.pass_context
def jobs_download(
    ctx: click.Context, job_id: str, target_dir: str | None, as_zip: bool
) -> None:
    """Pull a job's workspace from the API. Useful when the job ran in
    a hosted/Docker setup and the files aren't already on your disk —
    or when you want to grab a snapshot to share."""
    api_url = _api_url(ctx.obj)
    url = f"{api_url}/jobs/{job_id}/download"

    try:
        resp = httpx.get(url, timeout=60.0)
    except httpx.ConnectError:
        console.print(f"[red]Cannot connect to API at {api_url}[/red]")
        sys.exit(1)

    if resp.status_code == 404:
        console.print(f"[red]Job {job_id!r} not found.[/red]")
        sys.exit(1)
    if resp.status_code == 409:
        console.print(f"[yellow]Job {job_id!r} hasn't finished yet.[/yellow]")
        sys.exit(2)
    if resp.status_code != 200:
        console.print(f"[red]API error {resp.status_code}: {resp.text}[/red]")
        sys.exit(1)

    raw = resp.content

    if as_zip:
        dest_zip = Path(target_dir).expanduser() if target_dir else Path(
            f"./{job_id}.zip"
        )
        dest_zip.parent.mkdir(parents=True, exist_ok=True)
        dest_zip.write_bytes(raw)
        console.print(f"[green]Wrote zip to {dest_zip}[/green]")
        return

    dest_dir = (
        Path(target_dir).expanduser().resolve()
        if target_dir
        else Path(f"./{job_id}").resolve()
    )
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        for member in zf.namelist():
            zf.extract(member, dest_dir)
            extracted += 1
    console.print(
        f"[green]Extracted {extracted} entries to {dest_dir}[/green]"
    )


@jobs.command("spec")
@click.argument("job_id")
@click.pass_context
def jobs_spec(ctx: click.Context, job_id: str) -> None:
    """Print the architect-generated spec markdown for a job."""
    api_url = _api_url(ctx.obj)
    try:
        resp = httpx.get(f"{api_url}/jobs/{job_id}/spec", timeout=15.0)
    except httpx.ConnectError:
        console.print(f"[red]Cannot connect to API at {api_url}[/red]")
        sys.exit(1)
    if resp.status_code == 404:
        console.print(f"[yellow]No spec persisted for {job_id!r}.[/yellow]")
        sys.exit(2)
    if resp.status_code != 200:
        console.print(f"[red]API error {resp.status_code}: {resp.text}[/red]")
        sys.exit(1)
    # Plain print so the output is pipeable (e.g. `swarm jobs spec X | glow`).
    print(resp.text)


@jobs.command("plan")
@click.argument("job_id")
@click.pass_context
def jobs_plan(ctx: click.Context, job_id: str) -> None:
    """Print the validated Plan JSON for a job."""
    import json as _json

    api_url = _api_url(ctx.obj)
    try:
        resp = httpx.get(f"{api_url}/jobs/{job_id}/plan", timeout=15.0)
    except httpx.ConnectError:
        console.print(f"[red]Cannot connect to API at {api_url}[/red]")
        sys.exit(1)
    if resp.status_code == 404:
        console.print(f"[yellow]No plan persisted for {job_id!r}.[/yellow]")
        sys.exit(2)
    if resp.status_code != 200:
        console.print(f"[red]API error {resp.status_code}: {resp.text}[/red]")
        sys.exit(1)
    print(_json.dumps(resp.json(), indent=2))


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
# scaffold (greenfield prompt → project)
# ---------------------------------------------------------------------------


@main.command("scaffold")
@click.argument("prompt")
@click.option(
    "--to",
    "target_dir",
    required=True,
    help="Absolute path the scaffolded project should be written to.",
)
@click.option(
    "--poll-interval",
    default=2.0,
    show_default=True,
    help="Seconds between status polls while the job runs.",
)
@click.pass_context
def scaffold_cmd(
    ctx: click.Context, prompt: str, target_dir: str, poll_interval: float
) -> None:
    """End-to-end greenfield run: prompt → architect → planner → scaffold.

    Submits to POST /jobs/from-prompt with target_dir set, then polls the
    job until terminal. On success prints the absolute path where the
    project was written. Equivalent to filling in the web UI and clicking
    "Execute" — useful when you'd rather stay in the terminal.
    """
    target_path = Path(target_dir).expanduser().resolve()
    console.print(f"[cyan]Scaffolding to {target_path}…[/cyan]")
    console.print(f"[dim]Prompt:[/dim] {prompt}\n")

    api_url = _api_url(ctx.obj)
    try:
        resp = httpx.post(
            f"{api_url}/jobs/from-prompt",
            json={"prompt": prompt, "target_dir": str(target_path)},
            timeout=30.0,
        )
        resp.raise_for_status()
    except httpx.ConnectError:
        console.print(f"[red]Cannot connect to API at {api_url}[/red]")
        sys.exit(1)
    except httpx.HTTPStatusError as exc:
        console.print(f"[red]API error {exc.response.status_code}: {exc.response.text}[/red]")
        sys.exit(1)

    body = resp.json()
    console.print(
        f"[green]Accepted.[/green] Workspace will be at: {target_path}\n"
    )

    # The pipeline creates its own job; we have to find it via the
    # listing API since /from-prompt only returns workspace_id.
    job_id = _wait_for_pipeline_job(ctx.obj, body.get("workspace_id"))
    if job_id is None:
        console.print("[red]Timed out waiting for the pipeline to create a job.[/red]")
        sys.exit(1)
    console.print(f"[dim]Job id:[/dim] {job_id}\n")

    last_status = None
    while True:
        resp = _get(ctx.obj, f"/jobs/{job_id}")
        job = resp.json()
        status = job.get("status")
        if status != last_status:
            console.print(f"[cyan]→ {status}[/cyan]")
            last_status = status
        if status in {"completed", "failed", "cancelled"}:
            break
        time.sleep(poll_interval)

    if status == "completed":
        console.print(f"\n[green]✓ Wrote project to {target_path}[/green]")
        # Best-effort: list a few top-level files so the user knows what
        # to look at first.
        try:
            entries = sorted(target_path.iterdir())[:10]
            if entries:
                console.print("[dim]Top-level entries:[/dim]")
                for entry in entries:
                    marker = "/" if entry.is_dir() else ""
                    console.print(f"  {entry.name}{marker}")
        except Exception:
            pass
        sys.exit(0)
    else:
        err = job.get("error") or "(no error message)"
        console.print(f"\n[red]Job ended in {status}: {err}[/red]")
        sys.exit(2)


def _wait_for_pipeline_job(
    ctx_obj: dict, workspace_id: str | None, attempts: int = 20
) -> str | None:
    """Poll /jobs until the auto-pipeline registers its job entry.

    /jobs/from-prompt returns 202 immediately without a job_id (the
    pipeline creates the entry asynchronously). We find the newest job
    in the workspace and assume it's ours. Good enough for a CLI that
    one user invokes synchronously; race-prone for parallel users.
    """
    for _ in range(attempts):
        try:
            resp = httpx.get(f"{_api_url(ctx_obj)}/jobs", timeout=10.0)
            jobs = resp.json()
        except httpx.HTTPError:
            time.sleep(0.5)
            continue
        if jobs:
            return jobs[0].get("job_id")
        time.sleep(0.5)
    return None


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

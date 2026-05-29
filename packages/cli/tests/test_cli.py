"""Tests for the swarm CLI."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from click.testing import CliRunner
from swarm_cli.cli import main


def test_help() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "Usage" in result.output


def test_agents_subcommand_help() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["agents", "--help"])
    assert result.exit_code == 0
    assert "Usage" in result.output


def test_jobs_subcommand_help() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["jobs", "--help"])
    assert result.exit_code == 0
    assert "Usage" in result.output


def test_registry_subcommand_help() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["registry", "--help"])
    assert result.exit_code == 0
    assert "Usage" in result.output


def _make_mock_response(json_data) -> MagicMock:
    mock = MagicMock()
    mock.json.return_value = json_data
    mock.status_code = 200
    mock.raise_for_status = MagicMock()
    return mock


def test_agents_list_shows_table() -> None:
    fake_agents = [
        {
            "id": "architect",
            "name": "Architect",
            "cost_tier": "standard",
            "tags": ["planning"],
            "model": {"preferred": "claude-opus-4-5"},
        }
    ]
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response(fake_agents)):
        runner = CliRunner()
        result = runner.invoke(main, ["agents", "list"])
    assert result.exit_code == 0
    assert "architect" in result.output
    assert "Architect" in result.output


def test_agents_list_empty() -> None:
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response([])):
        runner = CliRunner()
        result = runner.invoke(main, ["agents", "list"])
    assert result.exit_code == 0
    assert "No agents" in result.output


def test_jobs_list_shows_table() -> None:
    fake_jobs = [
        {
            "job_id": "job-abc123",
            "status": "completed",
            "started_at": "2026-05-19T12:00:00Z",
            "tasks": {
                "t1": {"status": "completed"},
                "t2": {"status": "completed"},
            },
        }
    ]
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response(fake_jobs)):
        runner = CliRunner()
        result = runner.invoke(main, ["jobs", "list"])
    assert result.exit_code == 0
    assert "job-abc123" in result.output


def test_jobs_list_empty() -> None:
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response([])):
        runner = CliRunner()
        result = runner.invoke(main, ["jobs", "list"])
    assert result.exit_code == 0
    assert "No jobs" in result.output


def test_registry_list_shows_table() -> None:
    fake_registry = {
        "version": "1",
        "agents": [
            {
                "id": "data-analyst",
                "name": "Data Analyst",
                "version": "0.1.0",
                "author": "community",
                "cost_tier": "standard",
                "tags": ["data", "python"],
            }
        ],
    }
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response(fake_registry)):
        runner = CliRunner()
        result = runner.invoke(main, ["registry", "list"])
    assert result.exit_code == 0
    assert "data-analyst" in result.output
    assert "Data Analyst" in result.output


def test_registry_list_empty() -> None:
    fake_registry = {"version": "1", "agents": []}
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response(fake_registry)):
        runner = CliRunner()
        result = runner.invoke(main, ["registry", "list"])
    assert result.exit_code == 0
    assert "No agents" in result.output


def test_jobs_status() -> None:
    fake_job = {
        "job_id": "job-xyz",
        "status": "failed",
        "started_at": "2026-05-19T10:00:00Z",
        "finished_at": "2026-05-19T10:05:00Z",
        "error": "something went wrong",
        "tasks": {
            "t1": {
                "status": "completed",
                "agent_id": "architect",
                "iterations": 3,
            }
        },
    }
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response(fake_job)):
        runner = CliRunner()
        result = runner.invoke(main, ["jobs", "status", "job-xyz"])
    assert result.exit_code == 0
    assert "job-xyz" in result.output
    assert "failed" in result.output


def test_api_url_env_var() -> None:
    """--api-url / SWARM_API_URL env var is respected."""
    with patch("swarm_cli.cli.httpx.get", return_value=_make_mock_response([])) as mock_get:
        runner = CliRunner(env={"SWARM_API_URL": "http://myserver:9000"})
        runner.invoke(main, ["jobs", "list"])
    assert mock_get.called
    call_url = mock_get.call_args[0][0]
    assert "myserver:9000" in call_url


def test_scaffold_success(tmp_path) -> None:
    """End-to-end scaffold: post + list + status polls return success."""
    target = tmp_path / "new-project"
    target.mkdir()
    (target / "README.md").write_text("hello")

    post_response = _make_mock_response({"workspace_id": "solo-default"})
    list_response = _make_mock_response([{"job_id": "job-1"}])
    status_response = _make_mock_response(
        {
            "job_id": "job-1",
            "status": "completed",
            "tasks": {},
        }
    )

    with (
        patch("swarm_cli.cli.httpx.post", return_value=post_response),
        patch(
            "swarm_cli.cli.httpx.get",
            side_effect=[list_response, status_response],
        ),
    ):
        runner = CliRunner()
        result = runner.invoke(
            main,
            ["scaffold", "build a CLI", "--to", str(target)],
        )

    assert result.exit_code == 0, result.output
    assert "completed" in result.output
    # Rich wraps long paths across lines in the terminal; strip
    # whitespace before checking the resolved path appears.
    assert str(target.resolve()) in result.output.replace("\n", "")
    # The top-level entries listing should include the README we
    # planted as a sanity-check shim.
    assert "README.md" in result.output


def test_jobs_spec_outputs_markdown() -> None:
    """`swarm jobs spec <id>` pipes the architect spec to stdout."""
    spec_response = MagicMock()
    spec_response.status_code = 200
    spec_response.text = "# Spec\n\nThe thing.\n"

    with patch("swarm_cli.cli.httpx.get", return_value=spec_response):
        runner = CliRunner()
        result = runner.invoke(main, ["jobs", "spec", "job-x"])

    assert result.exit_code == 0
    assert "# Spec" in result.output
    assert "The thing." in result.output


def test_jobs_spec_404_exits_2() -> None:
    bad = MagicMock()
    bad.status_code = 404
    bad.text = "no spec"

    with patch("swarm_cli.cli.httpx.get", return_value=bad):
        runner = CliRunner()
        result = runner.invoke(main, ["jobs", "spec", "job-x"])

    assert result.exit_code == 2
    assert "No spec persisted" in result.output


def test_jobs_plan_outputs_json() -> None:
    plan_response = _make_mock_response(
        {"dag": {"tasks": []}, "meta": {"plan_id": "p1"}}
    )

    with patch("swarm_cli.cli.httpx.get", return_value=plan_response):
        runner = CliRunner()
        result = runner.invoke(main, ["jobs", "plan", "job-x"])

    assert result.exit_code == 0
    assert '"plan_id": "p1"' in result.output


def test_jobs_download_extracts_zip(tmp_path) -> None:
    """`swarm jobs download <id> --to <dir>` extracts the workspace.zip
    payload into the target dir."""
    import io
    import zipfile

    # Build a tiny zip in memory.
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("README.md", "hello world")
        zf.writestr("src/main.py", "print('hi')")
    zip_bytes = buf.getvalue()

    download_resp = MagicMock()
    download_resp.status_code = 200
    download_resp.content = zip_bytes

    out = tmp_path / "out"
    with patch("swarm_cli.cli.httpx.get", return_value=download_resp):
        runner = CliRunner()
        result = runner.invoke(
            main, ["jobs", "download", "job-x", "--to", str(out)]
        )

    assert result.exit_code == 0, result.output
    assert (out / "README.md").read_text() == "hello world"
    assert (out / "src" / "main.py").read_text() == "print('hi')"


def test_jobs_download_zip_mode_writes_archive(tmp_path) -> None:
    """`swarm jobs download <id> --zip --to <path>` writes the raw archive."""
    download_resp = MagicMock()
    download_resp.status_code = 200
    download_resp.content = b"PK\x03\x04fake-zip"

    dest = tmp_path / "snapshot.zip"
    with patch("swarm_cli.cli.httpx.get", return_value=download_resp):
        runner = CliRunner()
        result = runner.invoke(
            main, ["jobs", "download", "job-x", "--zip", "--to", str(dest)]
        )

    assert result.exit_code == 0
    assert dest.read_bytes() == b"PK\x03\x04fake-zip"


def test_jobs_download_409_when_unfinished() -> None:
    """`swarm jobs download <id>` for a still-running job exits 2."""
    pending = MagicMock()
    pending.status_code = 409
    pending.text = "job has not finished yet"

    with patch("swarm_cli.cli.httpx.get", return_value=pending):
        runner = CliRunner()
        result = runner.invoke(main, ["jobs", "download", "job-x"])

    assert result.exit_code == 2
    assert "hasn't finished" in result.output


def test_scaffold_failure_exits_2(tmp_path) -> None:
    """A FAILED terminal status produces exit code 2 and prints the error."""
    target = tmp_path / "doomed"
    target.mkdir()

    post_response = _make_mock_response({"workspace_id": "solo-default"})
    list_response = _make_mock_response([{"job_id": "job-2"}])
    status_response = _make_mock_response(
        {
            "job_id": "job-2",
            "status": "failed",
            "error": "planner produced bad JSON",
            "tasks": {},
        }
    )

    with (
        patch("swarm_cli.cli.httpx.post", return_value=post_response),
        patch(
            "swarm_cli.cli.httpx.get",
            side_effect=[list_response, status_response],
        ),
    ):
        runner = CliRunner()
        result = runner.invoke(
            main,
            ["scaffold", "build a CLI", "--to", str(target)],
        )

    assert result.exit_code == 2
    assert "failed" in result.output
    assert "planner produced bad JSON" in result.output

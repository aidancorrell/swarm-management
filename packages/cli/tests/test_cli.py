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

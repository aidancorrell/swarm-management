"""SDK unit tests."""

from __future__ import annotations

from pathlib import Path

from swarm_sdk.harness import run_agent_test
from swarm_sdk.scaffold import scaffold_agent
from swarm_sdk.validate import validate_agent

# packages/sdk/tests/ → up 3 levels to repo root, then down to builtin agents.
_BUILTIN_DIR = Path(__file__).parents[3] / "packages" / "agents" / "builtin"


def test_validate_builtin_architect() -> None:
    """All builtin agents should pass validation."""
    architect = _BUILTIN_DIR / "architect.yaml"
    assert architect.exists(), f"architect.yaml not found at {architect}"
    result = validate_agent(architect)
    assert result.ok, result.errors


def test_validate_all_builtins() -> None:
    yaml_files = list(_BUILTIN_DIR.glob("*.yaml"))
    assert len(yaml_files) >= 5, "Expected at least 5 builtin agents"
    for yaml_file in yaml_files:
        result = validate_agent(yaml_file)
        assert result.ok, f"{yaml_file.name}: {result.errors}"


def test_validate_invalid_yaml(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("id: 123\nname: !!invalid")  # invalid YAML value
    result = validate_agent(bad)
    assert not result.ok


def test_validate_missing_required_field(tmp_path: Path) -> None:
    """A YAML missing a required field (model) should fail validation."""
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "id: my-agent\n"
        "name: My Agent\n"
        "system_prompt_path: ./prompts/my-agent.system.md\n"
        # intentionally missing `model:`
    )
    result = validate_agent(bad)
    assert not result.ok


def test_validate_missing_prompt_file(tmp_path: Path) -> None:
    """A YAML with a system_prompt_path pointing to a nonexistent file should fail."""
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "id: my-agent\n"
        "name: My Agent\n"
        "model:\n"
        "  preferred: claude-sonnet-4-6\n"
        "  provider: anthropic\n"
        "system_prompt_path: ./prompts/does-not-exist.system.md\n"
    )
    result = validate_agent(bad)
    assert not result.ok
    assert any("system_prompt_path" in e for e in result.errors)


def test_validate_high_max_iterations_warns(tmp_path: Path) -> None:
    """max_iterations > 10 should produce a warning, not an error."""
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    (prompts / "my-agent.system.md").write_text("You are an agent.")
    agent_yaml = tmp_path / "my-agent.yaml"
    agent_yaml.write_text(
        "id: my-agent\n"
        "name: My Agent\n"
        "model:\n"
        "  preferred: claude-sonnet-4-6\n"
        "  provider: anthropic\n"
        "max_iterations: 15\n"
        "system_prompt_path: ./prompts/my-agent.system.md\n"
    )
    result = validate_agent(agent_yaml)
    assert result.ok
    assert any("max_iterations" in w for w in result.warnings)


def test_scaffold_creates_files(tmp_path: Path) -> None:
    files = scaffold_agent(tmp_path / "my-agent", "my-agent", "My Agent", "A test agent.")
    assert len(files) == 2
    yaml_file, prompt_file = files
    assert yaml_file.exists()
    assert prompt_file.exists()
    content = yaml_file.read_text()
    assert "my-agent" in content
    assert "My Agent" in content


def test_scaffold_then_validate(tmp_path: Path) -> None:
    files = scaffold_agent(tmp_path / "test-agent", "test-agent", "Test Agent", "desc")
    yaml_file = files[0]
    result = validate_agent(yaml_file)
    assert result.ok, result.errors


def test_scaffold_prompt_content(tmp_path: Path) -> None:
    """Verify the prompt file is created with expected content."""
    files = scaffold_agent(tmp_path / "my-agent", "my-agent", "My Agent", "Does stuff.")
    prompt_file = files[1]
    content = prompt_file.read_text()
    assert "My Agent" in content
    assert "Does stuff." in content


def test_scaffold_idempotent(tmp_path: Path) -> None:
    """Calling scaffold_agent twice on the same path should not raise."""
    scaffold_agent(tmp_path / "my-agent", "my-agent", "My Agent", "First run.")
    files = scaffold_agent(tmp_path / "my-agent", "my-agent", "My Agent", "Second run.")
    assert files[0].exists()


def test_harness_runs_builtin() -> None:
    scaffolder = _BUILTIN_DIR / "scaffolder.yaml"
    result = run_agent_test(scaffolder, "Build a hello world app")
    assert result.ok
    assert result.agent_id == "scaffolder"


def test_harness_runs_all_builtins() -> None:
    for yaml_file in _BUILTIN_DIR.glob("*.yaml"):
        result = run_agent_test(yaml_file, "test prompt")
        assert result.ok, f"{yaml_file.name}: {result.error}"


def test_harness_custom_fake_response() -> None:
    architect = _BUILTIN_DIR / "architect.yaml"
    custom_response = "Here is your architecture."
    result = run_agent_test(architect, "Design a service", fake_response=custom_response)
    assert result.ok
    assert result.response == custom_response


def test_harness_fails_on_bad_file(tmp_path: Path) -> None:
    bad = tmp_path / "nonexistent.yaml"
    result = run_agent_test(bad, "test")
    assert not result.ok
    assert result.error is not None


def test_harness_fails_on_invalid_agent(tmp_path: Path) -> None:
    """A YAML with schema errors should produce a failed HarnessResult."""
    bad = tmp_path / "bad.yaml"
    bad.write_text("id: 123\nname: Bad")
    result = run_agent_test(bad, "test")
    assert not result.ok
    assert result.error is not None


def test_validation_result_structure() -> None:
    """ValidationResult should carry the correct path."""
    architect = _BUILTIN_DIR / "architect.yaml"
    result = validate_agent(architect)
    assert result.path == architect
    assert isinstance(result.errors, list)
    assert isinstance(result.warnings, list)


# --- swarm-agent new --community ----------------------------------------


def test_find_community_dir_walks_up_to_repo_root(tmp_path: Path) -> None:
    from swarm_sdk.cli import _find_community_dir

    # Build a fake repo layout under tmp_path and run the search from a
    # nested subdirectory.
    community = tmp_path / "packages" / "agents" / "community"
    community.mkdir(parents=True)
    nested = tmp_path / "apps" / "api" / "src"
    nested.mkdir(parents=True)

    assert _find_community_dir(nested) == community.resolve()


def test_find_community_dir_returns_none_when_absent(tmp_path: Path) -> None:
    from swarm_sdk.cli import _find_community_dir

    nested = tmp_path / "not" / "a" / "repo"
    nested.mkdir(parents=True)
    assert _find_community_dir(nested) is None


def test_cmd_new_community_flag(tmp_path: Path, monkeypatch) -> None:
    """`swarm-agent new <id> --community` drops the agent under
    packages/agents/community/ when run from inside the repo."""
    from click.testing import CliRunner
    from swarm_sdk.cli import main

    # Build a fake repo + cd into a subdir of it before invoking the CLI.
    community = tmp_path / "packages" / "agents" / "community"
    community.mkdir(parents=True)
    sub = tmp_path / "apps" / "api"
    sub.mkdir(parents=True)
    monkeypatch.chdir(sub)

    runner = CliRunner()
    result = runner.invoke(
        main, ["new", "my-test-agent", "--community"]
    )
    assert result.exit_code == 0, result.output
    assert (community / "my-test-agent" / "my-test-agent.yaml").exists()
    assert (community / "my-test-agent" / "prompts" / "my-test-agent.system.md").exists()


def test_cmd_new_community_flag_errors_outside_repo(
    tmp_path: Path, monkeypatch
) -> None:
    from click.testing import CliRunner
    from swarm_sdk.cli import main

    nested = tmp_path / "nowhere" / "useful"
    nested.mkdir(parents=True)
    monkeypatch.chdir(nested)

    runner = CliRunner()
    result = runner.invoke(main, ["new", "x", "--community"])
    assert result.exit_code == 1
    assert "packages/agents/community" in result.output

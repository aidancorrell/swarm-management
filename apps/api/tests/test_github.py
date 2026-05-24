"""Tests for github.py utilities."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from swarm_api.github import (
    GitHubError,
    _inject_token,
    _parse_repo,
    push_branch_and_open_pr,
)


def test_inject_token_github():
    url = "https://github.com/owner/repo"
    result = _inject_token(url, "mytoken")
    assert result == "https://x-access-token:mytoken@github.com/owner/repo"


def test_inject_token_non_github():
    url = "https://gitlab.com/owner/repo"
    result = _inject_token(url, "mytoken")
    assert result == url  # unchanged


def test_parse_repo_plain():
    owner, repo = _parse_repo("https://github.com/owner/myrepo")
    assert owner == "owner"
    assert repo == "myrepo"


def test_parse_repo_git_suffix():
    owner, repo = _parse_repo("https://github.com/owner/myrepo.git")
    assert owner == "owner"
    assert repo == "myrepo"


def test_push_branch_raises_without_token():
    with pytest.raises(GitHubError, match="GITHUB_TOKEN"):
        asyncio.run(
            push_branch_and_open_pr(
                workspace=Path("/tmp"),
                repo_url="https://github.com/owner/repo",
                branch_name="swarm/test",
                pr_title="Test",
                pr_body="body",
                github_token="",
            )
        )

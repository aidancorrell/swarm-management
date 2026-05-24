"""GitHub integration — push a branch and open a PR after a job completes."""

from __future__ import annotations

import subprocess
from pathlib import Path

import httpx


class GitHubError(Exception):
    pass


async def push_branch_and_open_pr(
    *,
    workspace: Path,
    repo_url: str,
    branch_name: str,
    pr_title: str,
    pr_body: str,
    github_token: str,
) -> str:
    """Push the workspace as a git branch and open a PR. Returns the PR URL."""
    if not github_token:
        raise GitHubError("GITHUB_TOKEN is not set")

    # Inject token into the remote URL for authentication.
    # https://x-access-token:<token>@github.com/owner/repo.git
    authed_url = _inject_token(repo_url, github_token)

    # Init git repo in workspace if not already one.
    _git(workspace, "init")
    _git(workspace, "checkout", "-b", branch_name)
    _git(workspace, "add", "-A")
    _git(workspace, "commit", "-m", f"swarm: {pr_title}", "--allow-empty")
    _git(workspace, "remote", "add", "origin", authed_url)
    _git(workspace, "push", "origin", branch_name, "--force")

    # Open PR via GitHub REST API.
    owner, repo = _parse_repo(repo_url)
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"https://api.github.com/repos/{owner}/{repo}/pulls",
            headers={
                "Authorization": f"Bearer {github_token}",
                "Accept": "application/vnd.github+json",
            },
            json={
                "title": pr_title,
                "body": pr_body,
                "head": branch_name,
                "base": "main",
            },
        )
    if resp.status_code not in (200, 201):
        raise GitHubError(f"GitHub API {resp.status_code}: {resp.text}")
    return resp.json()["html_url"]


def _inject_token(url: str, token: str) -> str:
    """Transform https://github.com/... to https://x-access-token:<token>@github.com/..."""
    if url.startswith("https://github.com/"):
        return url.replace(
            "https://github.com/", f"https://x-access-token:{token}@github.com/"
        )
    return url  # non-github or SSH — return as-is


def _parse_repo(url: str) -> tuple[str, str]:
    """Extract (owner, repo) from a GitHub HTTPS URL."""
    # https://github.com/owner/repo or https://github.com/owner/repo.git
    parts = url.rstrip("/").removesuffix(".git").split("/")
    if len(parts) < 2:
        raise GitHubError(f"Cannot parse owner/repo from URL: {url}")
    return parts[-2], parts[-1]


def _git(cwd: Path, *args: str) -> None:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise GitHubError(f"git {' '.join(args)} failed: {result.stderr}")

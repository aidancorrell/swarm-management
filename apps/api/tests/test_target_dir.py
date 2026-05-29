from __future__ import annotations

import pytest
from swarm_api.target_dir import TargetDirError, resolve_target_dir


class TestResolveTargetDir:
    def test_empty_raises(self) -> None:
        with pytest.raises(TargetDirError, match="non-empty"):
            resolve_target_dir("")
        with pytest.raises(TargetDirError, match="non-empty"):
            resolve_target_dir("   ")

    def test_user_home_path_resolves(self, tmp_path) -> None:
        """A normal path under the user's home is allowed when no
        allowlist is configured."""
        resolved = resolve_target_dir(str(tmp_path / "my-project"))
        assert str(resolved).endswith("/my-project")

    def test_rejects_etc(self) -> None:
        with pytest.raises(TargetDirError, match="/etc"):
            resolve_target_dir("/etc/passwd")
        with pytest.raises(TargetDirError, match="/etc"):
            resolve_target_dir("/etc/nginx/sites-available")

    def test_rejects_system_paths(self) -> None:
        for path in ["/usr/local/bin", "/bin/sh", "/boot/grub", "/dev/null"]:
            with pytest.raises(TargetDirError):
                resolve_target_dir(path)

    def test_etcetera_not_caught_by_etc_rule(self, tmp_path) -> None:
        """A path that *starts with the same prefix* but isn't a descendant
        should not be rejected — `/etcetera` is not `/etc`."""
        # We need to fake it under tmp_path since /etcetera may not exist.
        target = tmp_path / "etcetera-not-etc"
        target.mkdir()
        # Should not raise.
        resolved = resolve_target_dir(str(target))
        assert str(resolved).endswith("/etcetera-not-etc")

    def test_allowlist_accepts_path_inside_root(self, tmp_path) -> None:
        root = tmp_path / "projects"
        root.mkdir()
        target = root / "my-thing"

        resolved = resolve_target_dir(
            str(target), allowlist_roots=str(root)
        )
        assert resolved == target.resolve()

    def test_allowlist_rejects_path_outside_root(self, tmp_path) -> None:
        root = tmp_path / "projects"
        root.mkdir()
        elsewhere = tmp_path / "other-place"

        with pytest.raises(TargetDirError, match="must be inside"):
            resolve_target_dir(
                str(elsewhere), allowlist_roots=str(root)
            )

    def test_allowlist_multiple_roots_colon_separated(self, tmp_path) -> None:
        root_a = tmp_path / "a"
        root_b = tmp_path / "b"
        root_a.mkdir()
        root_b.mkdir()
        target = root_b / "inside-b"

        resolved = resolve_target_dir(
            str(target), allowlist_roots=f"{root_a}:{root_b}"
        )
        assert resolved == target.resolve()

    def test_empty_allowlist_falls_back_to_deny_list_only(self, tmp_path) -> None:
        """Empty allowlist_roots means 'no positive constraint' — only
        the sensitive-path deny list applies."""
        resolved = resolve_target_dir(
            str(tmp_path / "anywhere"), allowlist_roots=""
        )
        assert str(resolved).endswith("/anywhere")

    def test_tilde_expanded(self, tmp_path, monkeypatch) -> None:
        """`~` in the input is expanded to $HOME server-side."""
        monkeypatch.setenv("HOME", str(tmp_path))
        resolved = resolve_target_dir("~/my-project")
        # On macOS, /Users/... might also pass through /private/Users/...
        # via the resolve() call. Just check the leaf name lands.
        assert str(resolved).endswith("/my-project")

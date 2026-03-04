"""Test shared utilities."""

from __future__ import annotations

from pathlib import Path

import pytest

from chuk_mcp_code_raptor.utils.diff import apply_edits, unified_diff
from chuk_mcp_code_raptor.utils.paths import relative_to_repo, resolve_repo_path, should_exclude


class TestPaths:
    def test_resolve_relative(self, tmp_path: Path) -> None:
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "main.py").touch()
        result = resolve_repo_path("src/main.py", tmp_path)
        assert result == (tmp_path / "src" / "main.py").resolve()

    def test_resolve_absolute(self, tmp_path: Path) -> None:
        target = tmp_path / "file.py"
        target.touch()
        result = resolve_repo_path(str(target), tmp_path)
        assert result == target.resolve()

    def test_escape_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="outside repository root"):
            resolve_repo_path("/etc/passwd", tmp_path)

    def test_relative_to_repo(self, tmp_path: Path) -> None:
        absolute = tmp_path / "src" / "main.py"
        result = relative_to_repo(absolute, tmp_path)
        assert result == Path("src/main.py")

    def test_should_exclude_component(self) -> None:
        assert should_exclude(Path("foo/node_modules/bar"), ["node_modules"])
        assert should_exclude(Path(".git/config"), [".git"])
        assert not should_exclude(Path("src/main.py"), [".git", "node_modules"])

    def test_should_exclude_suffix(self) -> None:
        assert should_exclude(Path("my_pkg.egg-info"), ["*.egg-info"])
        assert not should_exclude(Path("main.py"), ["*.egg-info"])


class TestDiff:
    def test_unified_diff_no_changes(self) -> None:
        content = "line1\nline2\n"
        result = unified_diff(content, content, Path("test.py"))
        assert result == ""

    def test_unified_diff_with_changes(self) -> None:
        original = "line1\nline2\nline3\n"
        modified = "line1\nchanged\nline3\n"
        result = unified_diff(original, modified, Path("test.py"))
        assert "-line2" in result
        assert "+changed" in result
        assert "a/test.py" in result

    def test_apply_edits_single(self) -> None:
        content = "line1\nline2\nline3\n"
        result = apply_edits(content, [(2, 2, "replaced")])
        assert "replaced" in result
        assert "line1" in result
        assert "line3" in result

    def test_apply_edits_multiple(self) -> None:
        content = "a\nb\nc\nd\n"
        # Replace line 2 and line 4 (bottom-to-top safe)
        result = apply_edits(content, [(2, 2, "B"), (4, 4, "D")])
        lines = result.strip().split("\n")
        assert lines == ["a", "B", "c", "D"]

    def test_apply_edits_insert(self) -> None:
        content = "a\nc\n"
        # Insert between line 1 and 2 by replacing empty range
        result = apply_edits(content, [(2, 1, "b")])
        assert "b" in result

"""Test the project scanner."""

from __future__ import annotations

from pathlib import Path

import pytest

from chuk_mcp_code_raptor.indexing.scanner import scan


class TestScanDetection:
    @pytest.mark.asyncio
    async def test_detects_python(self, repo_root: Path) -> None:
        info = await scan(repo_root)
        assert "python" in info.languages

    @pytest.mark.asyncio
    async def test_detects_pytest(self, repo_root: Path) -> None:
        info = await scan(repo_root)
        assert info.test_framework == "pytest"

    @pytest.mark.asyncio
    async def test_detects_pip(self, repo_root: Path) -> None:
        info = await scan(repo_root)
        # pyproject.toml without a lock file → pip
        assert info.package_manager == "pip"

    @pytest.mark.asyncio
    async def test_file_count(self, repo_root: Path) -> None:
        info = await scan(repo_root)
        assert info.file_count > 0

    @pytest.mark.asyncio
    async def test_repo_name(self, repo_root: Path) -> None:
        info = await scan(repo_root)
        assert info.name == repo_root.name

    @pytest.mark.asyncio
    async def test_root_path(self, repo_root: Path) -> None:
        info = await scan(repo_root)
        assert info.root_path == repo_root


class TestScanEdgeCases:
    @pytest.mark.asyncio
    async def test_empty_repo(self, tmp_path: Path) -> None:
        info = await scan(tmp_path)
        assert info.languages == []
        assert info.file_count == 0

    @pytest.mark.asyncio
    async def test_no_python(self, tmp_path: Path) -> None:
        (tmp_path / "app.js").write_text("console.log('hello');\n")
        (tmp_path / "package.json").write_text('{"name":"test","dependencies":{"express":"^4"}}')
        info = await scan(tmp_path)
        assert "javascript" in info.languages
        assert "python" not in info.languages
        assert info.framework == "express"

    @pytest.mark.asyncio
    async def test_mixed_languages(self, tmp_path: Path) -> None:
        (tmp_path / "main.py").write_text("print('hello')\n")
        (tmp_path / "app.js").write_text("console.log('hello');\n")
        (tmp_path / "lib.rs").write_text("fn main() {}\n")
        info = await scan(tmp_path)
        assert len(info.languages) >= 2

    @pytest.mark.asyncio
    async def test_poetry_detected(self, tmp_path: Path) -> None:
        (tmp_path / "poetry.lock").write_text("# lock file\n")
        (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
        info = await scan(tmp_path)
        assert info.package_manager == "poetry"

    @pytest.mark.asyncio
    async def test_entry_points(self, repo_root: Path) -> None:
        # The repo has src/main.py but not a top-level main.py
        # The scanner checks for main.py in file names
        info = await scan(repo_root)
        # main.py is in src/, so it should appear
        entry_names = [Path(e).name for e in info.entry_points]
        assert "main.py" in entry_names

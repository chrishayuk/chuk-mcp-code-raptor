"""Shared fixtures for all tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.state import ServerState, set_state


@pytest.fixture
def repo_root(tmp_path: Path) -> Path:
    """Create a minimal fake repository for testing."""
    src = tmp_path / "src"
    src.mkdir()
    (src / "main.py").write_text(
        'class App:\n    """Main application."""\n\n'
        "    def run(self):\n        return True\n\n\n"
        'def helper():\n    """A helper function."""\n    return 42\n',
    )
    (src / "utils.py").write_text(
        "import os\n\n\n"
        "def format_path(p: str) -> str:\n"
        '    """Format an absolute path."""\n'
        "    return os.path.abspath(p)\n",
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "test-repo"\n\n[tool.pytest.ini_options]\ntestpaths = ["tests"]\n',
    )
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "conftest.py").write_text("# test fixtures\n")
    (tests_dir / "test_main.py").write_text("def test_run():\n    assert True\n")
    return tmp_path


@pytest.fixture
def server_config(repo_root: Path) -> ServerConfig:
    """A ServerConfig pointing at the fake repo."""
    return ServerConfig(target_repo=repo_root)


@pytest.fixture
async def server_state(server_config: ServerConfig) -> ServerState:
    """An initialized ServerState for testing."""
    state = ServerState(config=server_config)
    await state.initialize()
    set_state(state)
    return state

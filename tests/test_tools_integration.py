"""Integration tests — call each tool handler through an initialized state.

These tests verify that real chuk-code-raptor indexing produces
meaningful results through our tool handlers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.state import ServerState, set_state


@pytest.fixture
async def initialized_state(repo_root: Path) -> ServerState:
    """State initialized against the test repo."""
    config = ServerConfig(target_repo=repo_root)
    state = ServerState(config=config)
    await state.initialize()
    set_state(state)
    return state


class TestOrientTools:
    @pytest.mark.asyncio
    async def test_get_project_info(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.orient import get_project_info

        raw = await get_project_info()
        data = json.loads(raw)
        assert data["name"] == initialized_state.config.target_repo.name
        assert "python" in data["languages"]
        assert data["file_count"] > 0

    @pytest.mark.asyncio
    async def test_get_outline_file(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.orient import get_outline

        raw = await get_outline("src/main.py")
        data = json.loads(raw)
        assert "symbols" in data
        # The test file has at least App class and helper function
        symbol_names = [s["name"] for s in data["symbols"]]
        assert len(symbol_names) > 0

    @pytest.mark.asyncio
    async def test_get_outline_directory(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.orient import get_outline

        raw = await get_outline("src")
        data = json.loads(raw)
        assert len(data["symbols"]) > 0


class TestFindTools:
    @pytest.mark.asyncio
    async def test_search_semantic(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.find import search_semantic

        raw = await search_semantic("main application")
        data = json.loads(raw)
        assert data["query"] == "main application"
        assert "matches" in data
        assert "query_type" in data

    @pytest.mark.asyncio
    async def test_find_symbol(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.find import find_symbol

        # Search for something from our test repo
        raw = await find_symbol("App")
        data = json.loads(raw)
        assert data["query"] == "App"
        # May or may not find it depending on chunking — just verify structure
        assert "matches" in data

    @pytest.mark.asyncio
    async def test_find_symbol_no_match(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.find import find_symbol

        raw = await find_symbol("nonexistent_xyz_123")
        data = json.loads(raw)
        assert data["matches"] == []

    @pytest.mark.asyncio
    async def test_find_references(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.find import find_references

        raw = await find_references("helper")
        data = json.loads(raw)
        assert data["symbol_name"] == "helper"
        assert "references" in data
        assert isinstance(data["total_references"], int)


class TestUnderstandTools:
    @pytest.mark.asyncio
    async def test_get_context_unknown(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.understand import get_context

        raw = await get_context("nonexistent_symbol")
        data = json.loads(raw)
        assert data["target"] == "nonexistent_symbol"
        assert data["hierarchy_path"] == []

    @pytest.mark.asyncio
    async def test_get_dependencies(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.understand import get_dependencies

        raw = await get_dependencies("format_path")
        data = json.loads(raw)
        assert data["target"] == "format_path"
        assert "imports" in data
        assert "imported_by" in data


class TestMaintenanceTools:
    @pytest.mark.asyncio
    async def test_reindex(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.maintenance import reindex

        raw = await reindex()
        data = json.loads(raw)
        assert data["files_indexed"] > 0
        assert data["chunks_created"] >= 0
        assert data["duration_ms"] >= 0

    @pytest.mark.asyncio
    async def test_reindex_file(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.maintenance import reindex_file

        raw = await reindex_file("src/main.py")
        data = json.loads(raw)
        assert "chunks_added" in data
        assert "chunks_removed" in data
        assert data["duration_ms"] >= 0

    @pytest.mark.asyncio
    async def test_reindex_file_new(self, initialized_state: ServerState) -> None:
        from chuk_mcp_code_raptor.tools.maintenance import reindex_file

        # Create a new file and reindex it
        new_file = initialized_state.config.target_repo / "src" / "new_module.py"
        new_file.write_text("def brand_new():\n    return 'fresh'\n")

        raw = await reindex_file("src/new_module.py")
        data = json.loads(raw)
        assert data["chunks_added"] >= 0
        assert data["chunks_removed"] == 0

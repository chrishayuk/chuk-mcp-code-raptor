"""Test that all 9 tools register correctly with the MCP server.

This is the Phase 0 acceptance test — every tool must appear in tools/list
with the correct name and a non-empty description.
"""

from __future__ import annotations

import chuk_mcp_code_raptor.tools  # noqa: F401  — trigger registration

from chuk_mcp_server.decorators import get_global_tools

# The 9 intelligence + maintenance tools
EXPECTED_TOOLS: dict[str, list[str]] = {
    "orient": ["get_project_info", "get_outline"],
    "find": ["search_semantic", "find_symbol", "find_references"],
    "understand": ["get_context", "get_dependencies"],
    "maintenance": ["reindex", "reindex_file"],
}

ALL_TOOL_NAMES: set[str] = {name for names in EXPECTED_TOOLS.values() for name in names}


class TestToolRegistration:
    def test_all_tools_registered(self) -> None:
        """Every tool must appear in the global registry."""
        tools = get_global_tools()
        registered_names = {t.mcp_tool.name for t in tools}

        missing = ALL_TOOL_NAMES - registered_names
        assert not missing, f"Tools not registered: {missing}"

    def test_correct_count(self) -> None:
        tools = get_global_tools()
        registered_names = {t.mcp_tool.name for t in tools if t.mcp_tool.name in ALL_TOOL_NAMES}
        assert len(registered_names) == 9

    def test_every_tool_has_description(self) -> None:
        tools = get_global_tools()
        for t in tools:
            if t.mcp_tool.name in ALL_TOOL_NAMES:
                desc = t.mcp_tool.description or ""
                assert len(desc) > 10, f"{t.mcp_tool.name} has no meaningful description"

    def test_intelligence_tools_are_read_only(self) -> None:
        """Orient, find, and understand tools should be marked read-only."""
        read_only_names = (
            set(EXPECTED_TOOLS["orient"])
            | set(EXPECTED_TOOLS["find"])
            | set(EXPECTED_TOOLS["understand"])
        )
        tools = get_global_tools()
        for t in tools:
            if t.mcp_tool.name in read_only_names:
                annotations = t.annotations or {}
                assert annotations.get("readOnlyHint") is True, (
                    f"{t.mcp_tool.name} should have readOnlyHint=True"
                )

    def test_maintenance_tools_are_idempotent(self) -> None:
        """Reindex tools should be marked idempotent."""
        maintenance_names = set(EXPECTED_TOOLS["maintenance"])
        tools = get_global_tools()
        for t in tools:
            if t.mcp_tool.name in maintenance_names:
                annotations = t.annotations or {}
                assert annotations.get("idempotentHint") is True, (
                    f"{t.mcp_tool.name} should have idempotentHint=True"
                )

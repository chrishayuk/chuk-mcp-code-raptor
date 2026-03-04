#!/usr/bin/env python3
"""Demo: start the server, list all tools, inspect their schemas.

Shows that the MCP server registers all 9 intelligence tools correctly
and that each tool has proper descriptions and parameter schemas.

Usage:
    python examples/server_demo.py
"""

from __future__ import annotations

import asyncio
import logging

from chuk_mcp_server import ToolRunner

from chuk_mcp_code_raptor.server import create_server

# Suppress framework noise so the demo output is clean
logging.getLogger("chuk_mcp_server").setLevel(logging.CRITICAL)


async def main() -> None:
    server = create_server()
    runner = ToolRunner(server)

    print("=" * 70)
    print("chuk-mcp-code-raptor — Server Demo")
    print("=" * 70)
    print()

    # ── List all registered tools ──────────────────────────────────────
    tools = await runner.list_tools()
    print(f"Registered tools: {len(tools)}")
    print()

    groups: dict[str, list[dict]] = {
        "Orient": [],
        "Find": [],
        "Understand": [],
        "Maintenance": [],
    }
    tool_groups = {
        "get_project_info": "Orient",
        "get_outline": "Orient",
        "search_semantic": "Find",
        "find_symbol": "Find",
        "find_references": "Find",
        "get_context": "Understand",
        "get_dependencies": "Understand",
        "reindex": "Maintenance",
        "reindex_file": "Maintenance",
    }

    for tool in sorted(tools, key=lambda t: t["name"]):
        group = tool_groups.get(tool["name"], "Unknown")
        groups[group].append(tool)

    for group_name, group_tools in groups.items():
        if not group_tools:
            continue
        print(f"── {group_name} {'─' * (65 - len(group_name))}")
        for tool in group_tools:
            annotations = tool.get("annotations", {})
            hints = []
            if annotations.get("readOnlyHint"):
                hints.append("read-only")
            if annotations.get("idempotentHint"):
                hints.append("idempotent")
            hint_str = f"  [{', '.join(hints)}]" if hints else ""

            print(f"  {tool['name']}{hint_str}")
            print(f"    {tool['description'][:80]}")

            # Show parameters
            schema = tool.get("inputSchema", {})
            props = schema.get("properties", {})
            required = set(schema.get("required", []))
            if props:
                params = []
                for name, info in props.items():
                    req = "*" if name in required else "?"
                    params.append(f"{name}{req}:{info.get('type', '?')}")
                print(f"    params: {', '.join(params)}")
            else:
                print("    params: (none)")
            print()

    # ── Show tool count by group ───────────────────────────────────────
    print("── Summary " + "─" * 58)
    for group_name, group_tools in groups.items():
        print(f"  {group_name:15s} {len(group_tools)} tools")
    print(f"  {'Total':15s} {len(tools)} tools")
    print()
    print("All 9 tools are live. Configure target_repo to index a codebase.")


if __name__ == "__main__":
    asyncio.run(main())

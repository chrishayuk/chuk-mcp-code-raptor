#!/usr/bin/env python3
"""Demo: interact with the server through the MCP protocol via ToolRunner.

Shows how an MCP client would discover and call tools. This is what
Claude, Cursor, or any MCP-compatible agent sees when it connects.

Usage:
    python examples/mcp_client_demo.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import tempfile
from pathlib import Path

from chuk_mcp_server import ToolRunner

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.server import create_server
from chuk_mcp_code_raptor.state import ServerState, set_state

# Suppress all library noise
logging.getLogger("chuk_mcp_server").setLevel(logging.CRITICAL)
logging.getLogger("chuk_mcp_code_raptor").setLevel(logging.WARNING)
logging.getLogger("chuk_code_raptor").setLevel(logging.WARNING)
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("datasets").setLevel(logging.WARNING)


# ── Sample project ──────────────────────────────────────────────────────────


def create_project(base: Path) -> Path:
    """Create a small but interesting project."""
    src = base / "src"
    src.mkdir()
    (base / "pyproject.toml").write_text(
        '[project]\nname = "calculator"\n\n[tool.pytest.ini_options]\ntestpaths = ["tests"]\n'
    )
    (src / "__init__.py").write_text("")
    (src / "engine.py").write_text(
        '"""Calculation engine — core math operations."""\n\n\n'
        "class Calculator:\n"
        '    """A stateful calculator with history."""\n\n'
        "    def __init__(self):\n"
        "        self.history: list[str] = []\n\n"
        "    def add(self, a: float, b: float) -> float:\n"
        '        """Add two numbers."""\n'
        "        result = a + b\n"
        '        self.history.append(f"{a} + {b} = {result}")\n'
        "        return result\n\n"
        "    def multiply(self, a: float, b: float) -> float:\n"
        '        """Multiply two numbers."""\n'
        "        result = a * b\n"
        '        self.history.append(f"{a} * {b} = {result}")\n'
        "        return result\n\n"
        "    def get_history(self) -> list[str]:\n"
        '        """Return calculation history."""\n'
        "        return list(self.history)\n"
    )
    (src / "formatter.py").write_text(
        '"""Result formatting — pretty-print calculation results."""\n\n'
        "from src.engine import Calculator\n\n\n"
        "class ResultFormatter:\n"
        '    """Formats calculator results for display."""\n\n'
        "    def __init__(self, calculator: Calculator):\n"
        "        self.calculator = calculator\n\n"
        "    def format_result(self, value: float) -> str:\n"
        '        """Format a numeric result as a display string."""\n'
        "        if value == int(value):\n"
        '            return f"Result: {int(value)}"\n'
        '        return f"Result: {value:.4f}"\n\n'
        "    def format_history(self) -> str:\n"
        '        """Format the full calculation history."""\n'
        "        items = self.calculator.get_history()\n"
        "        if not items:\n"
        '            return "No calculations yet."\n'
        '        return "\\n".join(f"  {i+1}. {item}" for i, item in enumerate(items))\n'
    )
    tests = base / "tests"
    tests.mkdir()
    (tests / "__init__.py").write_text("")
    (tests / "test_engine.py").write_text(
        '"""Tests for the calculation engine."""\n\n'
        "from src.engine import Calculator\n\n\n"
        "def test_add():\n"
        "    calc = Calculator()\n"
        "    assert calc.add(2, 3) == 5\n\n\n"
        "def test_multiply():\n"
        "    calc = Calculator()\n"
        "    assert calc.multiply(4, 5) == 20\n\n\n"
        "def test_history():\n"
        "    calc = Calculator()\n"
        "    calc.add(1, 2)\n"
        "    calc.multiply(3, 4)\n"
        "    assert len(calc.get_history()) == 2\n"
    )
    return base


# ── Helpers ─────────────────────────────────────────────────────────────────


def extract_text(response: dict) -> str | None:
    """Extract the text content from an MCP tool response."""
    # MCP responses: {"jsonrpc":"2.0", "result": {"content": [{"type":"text","text":"..."}]}}
    if "error" in response:
        return None

    result = response.get("result", response)
    content = result.get("content", [])
    for item in content:
        if item.get("type") == "text":
            return item["text"]
    return None


def show(label: str, response: dict, max_lines: int = 25) -> None:
    """Display a tool response."""
    text = extract_text(response)
    if text is None:
        error = response.get("error", {})
        msg = error.get("message", str(error)) if isinstance(error, dict) else str(error)
        print(f"\n  Error: {msg}")
        return

    data = json.loads(text)
    formatted = json.dumps(data, indent=2, default=str)
    lines = formatted.split("\n")
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f"  ... ({len(lines) - max_lines} more lines)"]
    indented = "\n".join(f"    {line}" for line in lines)
    print(f"\n  {label}:")
    print(indented)


# ── Main ────────────────────────────────────────────────────────────────────


async def main() -> None:
    print("=" * 70)
    print("  chuk-mcp-code-raptor — MCP Client Demo")
    print("  Interacting through the MCP protocol via ToolRunner")
    print("=" * 70)

    # ── Set up: index a project, create MCP server ──────────────────────
    with tempfile.TemporaryDirectory() as tmpdir:
        project_root = create_project(Path(tmpdir))

        # Initialize the index (happens at server startup)
        print("\n  Indexing project...")
        config = ServerConfig(target_repo=project_root)
        state = ServerState(config=config)
        await state.initialize()
        set_state(state)
        print(f"  Ready — {len(state.chunks)} chunks indexed")

        # Create the MCP server and ToolRunner (what a client connects to)
        server = create_server()
        runner = ToolRunner(server)

        # ── Step 1: Discover available tools ────────────────────────────
        print("\n── Step 1: Tool Discovery " + "─" * 44)
        print("  (MCP client calls tools/list)")
        tools = await runner.list_tools()
        print(f"\n  Found {len(tools)} tools:")
        for t in sorted(tools, key=lambda x: x["name"]):
            hints = []
            ann = t.get("annotations", {})
            if ann.get("readOnlyHint"):
                hints.append("read-only")
            if ann.get("idempotentHint"):
                hints.append("idempotent")
            hint_str = f" [{', '.join(hints)}]" if hints else ""
            print(f"    {t['name']}{hint_str}")
            # Show parameters inline
            schema = t.get("inputSchema", {})
            props = schema.get("properties", {})
            if props:
                required = set(schema.get("required", []))
                params = []
                for name, info in props.items():
                    req = "*" if name in required else "?"
                    params.append(f"{name}{req}")
                print(f"      params: {', '.join(params)}")

        # ── Step 2: Orient — understand the project ─────────────────────
        print("\n── Step 2: Orient " + "─" * 52)
        print('  (Agent thinks: "I just connected — what is this project?")')

        response = await runner.call_tool("get_project_info", {})
        show("get_project_info()", response)

        # ── Step 3: Outline — file structure ────────────────────────────
        print("\n── Step 3: File Outline " + "─" * 46)
        print('  (Agent thinks: "What symbols are in engine.py?")')

        response = await runner.call_tool("get_outline", {"path": "src/engine.py"})
        show('get_outline("src/engine.py")', response)

        # ── Step 4: Find — symbol lookup ────────────────────────────────
        print("\n── Step 4: Symbol Lookup " + "─" * 45)
        print('  (Agent thinks: "Find the Calculator class")')

        response = await runner.call_tool("find_symbol", {"name": "Calculator"})
        show('find_symbol("Calculator")', response)

        # ── Step 5: Find — references ───────────────────────────────────
        print("\n── Step 5: Find References " + "─" * 43)
        print('  (Agent thinks: "Before I refactor Calculator, who uses it?")')

        response = await runner.call_tool(
            "find_references",
            {"symbol_name": "Calculator"},
        )
        show('find_references("Calculator")', response)

        # ── Step 6: Understand — dependencies ───────────────────────────
        print("\n── Step 6: Dependencies " + "─" * 46)
        print('  (Agent thinks: "What does ResultFormatter depend on?")')

        response = await runner.call_tool(
            "get_dependencies",
            {"target": "ResultFormatter"},
        )
        show('get_dependencies("ResultFormatter")', response)

        # ── Step 7: Understand — context ────────────────────────────────
        print("\n── Step 7: Hierarchical Context " + "─" * 38)
        print('  (Agent thinks: "Where does Calculator sit in the architecture?")')

        response = await runner.call_tool(
            "get_context",
            {"target": "Calculator"},
        )
        show('get_context("Calculator")', response)

        # ── Step 8: Maintenance — reindex ───────────────────────────────
        print("\n── Step 8: Reindex " + "─" * 51)
        print("  (Agent just edited a file — update the index)")

        response = await runner.call_tool("reindex", {})
        show("reindex()", response)

        # ── Summary ─────────────────────────────────────────────────────
        print("\n" + "=" * 70)
        print("  Summary")
        print("=" * 70)
        print()
        print("  The MCP client discovered 9 tools and called 7 of them.")
        print("  Every response is structured JSON — not raw file contents.")
        print()
        print("  This is exactly what Claude, Cursor, or any MCP-compatible")
        print("  agent sees when it connects to chuk-mcp-code-raptor.")
        print()
        print("  The ToolRunner simulates the MCP protocol locally,")
        print("  so these are the same calls that go over stdio/HTTP.")
        print()


if __name__ == "__main__":
    asyncio.run(main())

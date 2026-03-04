"""Unified diff generation for file mutations."""

from __future__ import annotations

import difflib
from pathlib import Path


def unified_diff(
    original: str,
    modified: str,
    path: Path,
    context_lines: int = 3,
) -> str:
    """Generate a unified diff between original and modified content.

    Returns an empty string if there are no differences.
    """
    original_lines = original.splitlines(keepends=True)
    modified_lines = modified.splitlines(keepends=True)

    diff_lines = difflib.unified_diff(
        original_lines,
        modified_lines,
        fromfile=f"a/{path}",
        tofile=f"b/{path}",
        n=context_lines,
    )

    return "".join(diff_lines)


def apply_edits(
    content: str,
    edits: list[tuple[int, int, str]],
) -> str:
    """Apply line-range edits to file content.

    Each edit is ``(start_line, end_line, new_content)`` using 1-based
    line numbers. Edits are applied bottom-to-top so line numbers stay stable.
    """
    lines = content.splitlines(keepends=True)

    # Sort edits by start_line descending so later edits don't shift earlier ones
    sorted_edits = sorted(edits, key=lambda e: e[0], reverse=True)

    for start_line, end_line, new_content in sorted_edits:
        # Convert to 0-based indexing
        start_idx = start_line - 1
        end_idx = end_line  # exclusive in slice

        new_lines = new_content.splitlines(keepends=True)
        # Ensure trailing newline on last replacement line
        if new_lines and not new_lines[-1].endswith("\n"):
            new_lines[-1] += "\n"

        lines[start_idx:end_idx] = new_lines

    return "".join(lines)

"""Async subprocess runner — single utility used by run_command, run_tests, and all git tools."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessResult:
    """Raw output from a subprocess execution."""

    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool


async def run_process(
    *args: str,
    cwd: str | None = None,
    timeout_seconds: int = 30,
    env: dict[str, str] | None = None,
) -> ProcessResult:
    """Run a subprocess asynchronously with timeout and output capture.

    Parameters
    ----------
    *args:
        Command and arguments (e.g. ``"git", "status", "--porcelain=v2"``).
    cwd:
        Working directory. Defaults to current.
    timeout_seconds:
        Kill the process after this many seconds.
    env:
        Extra environment variables merged with the current env.
    """
    start = time.monotonic()
    timed_out = False

    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
        env=env,
    )

    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(),
            timeout=timeout_seconds,
        )
    except asyncio.TimeoutError:
        proc.kill()
        stdout_bytes, stderr_bytes = await proc.communicate()
        timed_out = True

    elapsed_ms = int((time.monotonic() - start) * 1000)

    return ProcessResult(
        exit_code=proc.returncode or -1,
        stdout=stdout_bytes.decode(errors="replace"),
        stderr=stderr_bytes.decode(errors="replace"),
        duration_ms=elapsed_ms,
        timed_out=timed_out,
    )

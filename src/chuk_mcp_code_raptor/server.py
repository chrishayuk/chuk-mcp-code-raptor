"""Server entry point — creates the ChukMCPServer and wires all tools.

Importing this module triggers tool registration via the tools package.
Call ``create_server()`` to get a configured server instance, or
``run()`` for the one-liner startup.
"""

from __future__ import annotations

import chuk_mcp_code_raptor.tools  # noqa: F401  — triggers @tool registration

from chuk_mcp_server import ChukMCPServer

from chuk_mcp_code_raptor.constants import (
    SERVER_DESCRIPTION,
    SERVER_NAME,
    SERVER_VERSION,
)


def create_server() -> ChukMCPServer:
    """Build a fully-wired server instance.

    All 9 tools are registered via global ``@tool`` decorators that
    were activated by the ``import chuk_mcp_code_raptor.tools`` above.
    The ``ChukMCPServer`` constructor calls ``register_global_functions()``
    which picks them up automatically.
    """
    server = ChukMCPServer(
        name=SERVER_NAME,
        version=SERVER_VERSION,
        description=SERVER_DESCRIPTION,
    )
    return server


def run() -> None:
    """Create and run the server. Auto-detects stdio vs HTTP."""
    server = create_server()
    server.run()

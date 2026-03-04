"""Server entry point — creates the ChukMCPServer and wires all tools.

Importing this module triggers tool registration via the tools package.
Call ``create_server()`` to get a configured server instance, or
``main()`` for the one-liner startup.
"""

from __future__ import annotations

import logging
import sys

from chuk_mcp_server import ChukMCPServer, run as _framework_run

import chuk_mcp_code_raptor.tools  # noqa: F401  — triggers @tool registration

from chuk_mcp_code_raptor.constants import (
    SERVER_DESCRIPTION,
    SERVER_NAME,
    SERVER_VERSION,
)

# Configure logging — in STDIO mode we must stay quiet to avoid polluting JSON-RPC
logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s:%(name)s:%(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)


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


def main() -> None:
    """Run the Code Raptor MCP server."""
    transport = "stdio"

    # Allow HTTP mode via command line
    if len(sys.argv) > 1 and sys.argv[1] in ("http", "--http"):
        transport = "http"
        logger.warning("Starting Code Raptor MCP Server in HTTP mode")

    # Suppress framework logging in STDIO mode
    if transport == "stdio":
        logging.getLogger("chuk_mcp_server").setLevel(logging.ERROR)
        logging.getLogger("chuk_mcp_server.core").setLevel(logging.ERROR)
        logging.getLogger("chuk_mcp_server.stdio_transport").setLevel(logging.ERROR)

    _framework_run(transport=transport)


# Backwards compat alias
run = main

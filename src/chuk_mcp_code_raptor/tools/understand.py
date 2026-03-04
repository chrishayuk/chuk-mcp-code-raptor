"""Understand tools — context and relationships.

get_context      : RAPTOR hierarchical context for a symbol or file
get_dependencies : directed dependency graph from the CPG
"""

from __future__ import annotations

from chuk_mcp_server import tool

from chuk_mcp_code_raptor.indexing.converters import (
    chunk_to_dep_node,
    find_chunk_by_target,
    hierarchy_context_dict_to_model,
)
from chuk_mcp_code_raptor.models.understand import (
    DependencyGraph,
    DependencyNode,
    HierarchyContext,
)
from chuk_mcp_code_raptor.state import get_state
from chuk_mcp_code_raptor.utils.async_bridge import run_sync


@tool(read_only_hint=True)
async def get_context(target: str) -> str:
    """Get hierarchical context for a symbol or file — its place in the architecture, related components, dependencies, and impact scope."""
    state = get_state()
    target_chunk = find_chunk_by_target(
        target,
        state.chunks,
        state.config.target_repo,
    )

    if target_chunk is None:
        result = HierarchyContext(target=target)
        return result.model_dump_json()

    raw = await run_sync(
        state.raptor_builder.get_hierarchical_context,
        target_chunk.id,
    )
    result = hierarchy_context_dict_to_model(target, raw)
    return result.model_dump_json()


@tool(read_only_hint=True)
async def get_dependencies(target: str) -> str:
    """Get the dependency graph for a file or symbol — what it imports/uses and what imports/uses it."""
    state = get_state()
    target_chunk = find_chunk_by_target(
        target,
        state.chunks,
        state.config.target_repo,
    )

    imports: list[DependencyNode] = []
    imported_by: list[DependencyNode] = []
    uses: list[DependencyNode] = []
    used_by: list[DependencyNode] = []

    if target_chunk:
        from chuk_code_raptor.graph.models import GraphType

        # Import graph: out = imports, in = imported_by
        out_imports = await run_sync(
            state.cpg.get_neighbors,
            target_chunk.id,
            GraphType.IMPORT_GRAPH,
            "out",
            1,
        )
        in_imports = await run_sync(
            state.cpg.get_neighbors,
            target_chunk.id,
            GraphType.IMPORT_GRAPH,
            "in",
            1,
        )
        for nid in out_imports:
            imports.append(chunk_to_dep_node(nid, state.chunks))
        for nid in in_imports:
            imported_by.append(chunk_to_dep_node(nid, state.chunks))

        # Data flow: out = uses, in = used_by
        out_data = await run_sync(
            state.cpg.get_neighbors,
            target_chunk.id,
            GraphType.DATA_FLOW,
            "out",
            1,
        )
        in_data = await run_sync(
            state.cpg.get_neighbors,
            target_chunk.id,
            GraphType.DATA_FLOW,
            "in",
            1,
        )
        for nid in out_data:
            uses.append(chunk_to_dep_node(nid, state.chunks))
        for nid in in_data:
            used_by.append(chunk_to_dep_node(nid, state.chunks))

    result = DependencyGraph(
        target=target,
        imports=imports,
        imported_by=imported_by,
        uses=uses,
        used_by=used_by,
    )
    return result.model_dump_json()

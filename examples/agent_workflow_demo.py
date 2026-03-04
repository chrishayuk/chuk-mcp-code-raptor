#!/usr/bin/env python3
"""Demo: simulate an agent workflow with realistic model data.

Shows what the full agent experience looks like when an MCP-connected
agent explores a codebase. Each step creates realistic Pydantic model
instances showing the exact output shape the agent receives.

This is the pitch: an agent connects via MCP, and in 6 tool calls it
understands a codebase it has never seen before.

Usage:
    python examples/agent_workflow_demo.py
"""

from __future__ import annotations

import json
from pathlib import Path

from chuk_mcp_code_raptor.constants import (
    Framework,
    Language,
    PackageManager,
    QueryLevel,
    QueryType,
    RelationshipKind,
    SymbolKind,
    TestFramework,
)
from chuk_mcp_code_raptor.models.find import (
    FindReferencesResult,
    ReferenceLocation,
    SemanticMatch,
    SemanticSearchResult,
)
from chuk_mcp_code_raptor.models.maintenance import FileReindexResult
from chuk_mcp_code_raptor.models.orient import ProjectInfo
from chuk_mcp_code_raptor.models.understand import (
    DependencyGraph,
    DependencyNode,
    HierarchyContext,
    HierarchyStep,
)


def step(number: int, tool: str, description: str) -> None:
    print()
    print(f"{'─' * 70}")
    print(f"  Step {number}: {tool}")
    print(f'  Agent thinks: "{description}"')
    print(f"{'─' * 70}")


def show(model_name: str, result: str) -> None:
    parsed = json.loads(result)
    formatted = json.dumps(parsed, indent=2)
    # Indent each line for display
    indented = "\n".join(f"    {line}" for line in formatted.split("\n"))
    print(f"\n  -> {model_name}:")
    print(indented)


def main() -> None:
    print("=" * 70)
    print("  chuk-mcp-code-raptor — Agent Workflow Demo")
    print("  Simulating an agent exploring a FastAPI codebase")
    print("=" * 70)

    # ── Step 1: Orient ─────────────────────────────────────────────────
    step(1, "get_project_info()", "I just connected. What am I looking at?")

    project = ProjectInfo(
        name="acme-api",
        root_path=Path("/home/dev/acme-api"),
        languages=[Language.PYTHON],
        framework=Framework.FASTAPI,
        package_manager=PackageManager.POETRY,
        test_framework=TestFramework.PYTEST,
        entry_points=["src/main.py"],
        file_count=87,
        directory_count=12,
    )
    show("ProjectInfo", project.model_dump_json())
    print("\n  Agent now knows: FastAPI app, Poetry, pytest, 87 files.")

    # ── Step 2: Semantic Search ────────────────────────────────────────
    step(
        2,
        'search_semantic("authentication and login flow")',
        "I need to understand how auth works in this project.",
    )

    search = SemanticSearchResult(
        query="authentication and login flow",
        query_type=QueryType.ARCHITECTURAL,
        matches=[
            SemanticMatch(
                file_path=Path("src/auth/service.py"),
                start_line=15,
                end_line=48,
                content="class AuthService:\n    async def authenticate(self, credentials)...",
                summary="Core authentication service handling JWT token creation, "
                "validation, and refresh. Depends on UserRepository and "
                "TokenStore.",
                score=0.94,
                level=QueryLevel.FILE,
            ),
            SemanticMatch(
                file_path=Path("src/auth/middleware.py"),
                start_line=1,
                end_line=35,
                content="class AuthMiddleware:\n    async def __call__(self, request)...",
                summary="FastAPI middleware that extracts and validates JWT tokens "
                "from the Authorization header on every request.",
                score=0.87,
                level=QueryLevel.FILE,
            ),
            SemanticMatch(
                file_path=Path("src/api/routes/login.py"),
                start_line=10,
                end_line=30,
                content="@router.post('/login')\nasync def login(form: LoginForm)...",
                summary="Login endpoint that accepts credentials and returns "
                "access + refresh tokens via AuthService.",
                score=0.82,
                level=QueryLevel.CHUNK,
            ),
        ],
        level=QueryLevel.FILE,
        token_usage=1840,
    )
    show("SemanticSearchResult", search.model_dump_json())
    print("\n  Agent now knows: auth lives in src/auth/, with service + middleware + route.")
    print(f"  Token cost: {search.token_usage} tokens (within budget).")
    print(f"  Query routed as: {search.query_type.value} -> searched at FILE level.")

    # ── Step 3: Hierarchical Context ───────────────────────────────────
    step(3, 'get_context("AuthService")', "Where does AuthService sit in the architecture?")

    context = HierarchyContext(
        target="AuthService",
        hierarchy_path=[
            HierarchyStep(
                level=QueryLevel.CHUNK,
                name="AuthService",
                summary="JWT-based authentication with token refresh",
            ),
            HierarchyStep(
                level=QueryLevel.FILE,
                name="src/auth/service.py",
                summary="Core auth logic — service layer between routes and data",
            ),
            HierarchyStep(
                level=QueryLevel.MODULE,
                name="src/auth/",
                summary="Authentication module: service, middleware, models, exceptions",
            ),
            HierarchyStep(
                level=QueryLevel.REPOSITORY,
                name="acme-api",
                summary="REST API for Acme Corp — FastAPI with auth, users, billing",
            ),
        ],
        related_components=[
            "UserRepository",
            "TokenStore",
            "AuthMiddleware",
            "LoginRoute",
            "RefreshRoute",
        ],
        architectural_role="Service layer — orchestrates auth logic between "
        "HTTP routes and data repositories",
        impact_scope=12,
    )
    show("HierarchyContext", context.model_dump_json())
    print("\n  Agent now knows: AuthService is a service-layer class in the auth module.")
    print(f"  Changing it affects {context.impact_scope} other components.")

    # ── Step 4: Find References ────────────────────────────────────────
    step(4, 'find_references("AuthService")', "Before I touch AuthService, what uses it?")

    refs = FindReferencesResult(
        symbol_name="AuthService",
        definition_file=Path("src/auth/service.py"),
        references=[
            ReferenceLocation(
                file_path=Path("src/auth/middleware.py"),
                line=8,
                context="self.auth_service = AuthService(token_store, user_repo)",
                relationship=RelationshipKind.IMPORTS,
            ),
            ReferenceLocation(
                file_path=Path("src/api/routes/login.py"),
                line=12,
                context="auth_service: AuthService = Depends(get_auth_service)",
                relationship=RelationshipKind.IMPORTS,
            ),
            ReferenceLocation(
                file_path=Path("src/api/routes/refresh.py"),
                line=9,
                context="auth_service: AuthService = Depends(get_auth_service)",
                relationship=RelationshipKind.IMPORTS,
            ),
            ReferenceLocation(
                file_path=Path("tests/test_auth.py"),
                line=22,
                context="service = AuthService(mock_token_store, mock_user_repo)",
                relationship=RelationshipKind.TEXT_REFERENCE,
            ),
        ],
        total_references=4,
    )
    show("FindReferencesResult", refs.model_dump_json())
    print("\n  Agent now knows: 4 references — middleware, 2 routes, 1 test file.")
    print("  Safe to refactor if all 4 sites are updated.")

    # ── Step 5: Dependencies ───────────────────────────────────────────
    step(5, 'get_dependencies("src/auth/service.py")', "What does the auth service depend on?")

    deps = DependencyGraph(
        target="src/auth/service.py",
        imports=[
            DependencyNode(name="jwt", file_path=None, kind=SymbolKind.MODULE),
            DependencyNode(
                name="UserRepository",
                file_path=Path("src/users/repository.py"),
                kind=SymbolKind.CLASS,
            ),
            DependencyNode(
                name="TokenStore",
                file_path=Path("src/auth/token_store.py"),
                kind=SymbolKind.CLASS,
            ),
            DependencyNode(
                name="AuthError",
                file_path=Path("src/auth/exceptions.py"),
                kind=SymbolKind.CLASS,
            ),
        ],
        imported_by=[
            DependencyNode(
                name="AuthMiddleware",
                file_path=Path("src/auth/middleware.py"),
                kind=SymbolKind.CLASS,
            ),
            DependencyNode(
                name="login",
                file_path=Path("src/api/routes/login.py"),
                kind=SymbolKind.FUNCTION,
            ),
            DependencyNode(
                name="refresh",
                file_path=Path("src/api/routes/refresh.py"),
                kind=SymbolKind.FUNCTION,
            ),
        ],
        uses=[
            DependencyNode(name="datetime", file_path=None, kind=SymbolKind.MODULE),
            DependencyNode(
                name="settings",
                file_path=Path("src/config.py"),
                kind=SymbolKind.VARIABLE,
            ),
        ],
        used_by=[],
    )
    show("DependencyGraph", deps.model_dump_json())
    print("\n  Agent now knows the full dependency picture:")
    print(f"    Imports:     {len(deps.imports)} (jwt, UserRepository, TokenStore, AuthError)")
    print(f"    Imported by: {len(deps.imported_by)} (middleware, login route, refresh route)")
    print(f"    Uses:        {len(deps.uses)} (datetime, settings)")

    # ── Bonus: After editing, reindex ──────────────────────────────────
    step(
        6,
        'reindex_file("src/auth/service.py")',
        "I edited the file with my client's Edit tool. Update the index.",
    )

    reindex = FileReindexResult(
        path=Path("src/auth/service.py"),
        chunks_updated=3,
        chunks_added=1,
        chunks_removed=0,
        duration_ms=45,
    )
    show("FileReindexResult", reindex.model_dump_json())
    print(f"\n  Index updated in {reindex.duration_ms}ms. Next search reflects the changes.")

    # ── Summary ────────────────────────────────────────────────────────
    print()
    print("=" * 70)
    print("  Summary: 6 tool calls, and the agent fully understands the auth system.")
    print()
    print("  What the agent learned:")
    print("    1. It's a FastAPI app with 87 files, using Poetry + pytest")
    print("    2. Auth lives in src/auth/ with service, middleware, and routes")
    print("    3. AuthService is the service layer, affects 12 components")
    print("    4. 4 files reference it (middleware, 2 routes, 1 test)")
    print("    5. It depends on jwt, UserRepository, TokenStore, AuthError")
    print("    6. After editing, the index updates in 45ms")
    print()
    print("  Total token cost: ~1,840 tokens for the semantic search.")
    print("  Everything else was structured data, not raw file dumps.")
    print("=" * 70)


if __name__ == "__main__":
    main()

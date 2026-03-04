#!/usr/bin/env python3
"""Demo: index a real project and call every tool with live results.

Creates a realistic Python project in a temp directory, indexes it with
the full RAPTOR + CPG pipeline, then calls all 9 tools showing actual
structured output. This proves the entire stack works end-to-end.

Usage:
    python examples/live_indexing_demo.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import tempfile
import time
from pathlib import Path

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.state import ServerState, set_state

# Suppress all library logging — demo uses print() for its own output
logging.disable(logging.CRITICAL)


# ── Sample project ──────────────────────────────────────────────────────────

SAMPLE_FILES: dict[str, str] = {
    "pyproject.toml": """\
[project]
name = "acme-api"

[tool.pytest.ini_options]
testpaths = ["tests"]
""",
    "src/__init__.py": "",
    "src/app.py": """\
\"\"\"Application entry point — creates and configures the FastAPI app.\"\"\"

from src.auth.service import AuthService
from src.users.repository import UserRepository


class Application:
    \"\"\"Main application container.\"\"\"

    def __init__(self):
        self.user_repo = UserRepository()
        self.auth_service = AuthService(self.user_repo)

    def run(self):
        \"\"\"Start the application server.\"\"\"
        print("Server starting...")
        return True
""",
    "src/config.py": """\
\"\"\"Application configuration loaded from environment.\"\"\"

import os


class Settings:
    \"\"\"Global application settings.\"\"\"

    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///db.sqlite3")
    TOKEN_EXPIRY_MINUTES: int = 30
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"


settings = Settings()
""",
    "src/auth/__init__.py": "",
    "src/auth/service.py": """\
\"\"\"Authentication service — JWT token creation and validation.\"\"\"

import hashlib
from src.config import settings
from src.auth.exceptions import AuthError
from src.users.repository import UserRepository


class AuthService:
    \"\"\"Handles login, token creation, and token validation.\"\"\"

    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo
        self.secret = settings.SECRET_KEY

    def authenticate(self, username: str, password: str) -> dict:
        \"\"\"Verify credentials and return an access token.\"\"\"
        user = self.user_repo.find_by_username(username)
        if user is None:
            raise AuthError("User not found")
        hashed = hashlib.sha256(password.encode()).hexdigest()
        if user["password_hash"] != hashed:
            raise AuthError("Invalid password")
        return {"access_token": self._create_token(user["id"]), "user_id": user["id"]}

    def validate_token(self, token: str) -> dict:
        \"\"\"Validate a JWT token and return the payload.\"\"\"
        if not token or len(token) < 10:
            raise AuthError("Invalid token")
        return {"user_id": token[:8], "valid": True}

    def _create_token(self, user_id: str) -> str:
        \"\"\"Create a signed JWT token for the given user.\"\"\"
        payload = f"{user_id}:{self.secret}"
        return hashlib.sha256(payload.encode()).hexdigest()
""",
    "src/auth/middleware.py": """\
\"\"\"Authentication middleware — validates tokens on incoming requests.\"\"\"

from src.auth.service import AuthService


class AuthMiddleware:
    \"\"\"Middleware that extracts and validates JWT from the Authorization header.\"\"\"

    def __init__(self, auth_service: AuthService):
        self.auth_service = auth_service

    def process_request(self, request: dict) -> dict:
        \"\"\"Validate the authorization token on every request.\"\"\"
        token = request.get("headers", {}).get("Authorization", "")
        if token.startswith("Bearer "):
            token = token[7:]
        result = self.auth_service.validate_token(token)
        request["user_id"] = result["user_id"]
        return request
""",
    "src/auth/exceptions.py": """\
\"\"\"Authentication-related exception classes.\"\"\"


class AuthError(Exception):
    \"\"\"Raised when authentication fails — invalid credentials or token.\"\"\"

    def __init__(self, message: str, code: str = "AUTH_ERROR"):
        super().__init__(message)
        self.code = code
""",
    "src/users/__init__.py": "",
    "src/users/repository.py": """\
\"\"\"User repository — data access layer for user operations.\"\"\"


class UserRepository:
    \"\"\"Handles user CRUD operations against the data store.\"\"\"

    def __init__(self):
        self._store: dict[str, dict] = {}

    def find_by_username(self, username: str) -> dict | None:
        \"\"\"Look up a user by username. Returns None if not found.\"\"\"
        for user in self._store.values():
            if user.get("username") == username:
                return user
        return None

    def find_by_id(self, user_id: str) -> dict | None:
        \"\"\"Look up a user by their unique ID.\"\"\"
        return self._store.get(user_id)

    def create(self, username: str, password_hash: str) -> dict:
        \"\"\"Create a new user and return the user record.\"\"\"
        user_id = str(len(self._store) + 1)
        user = {"id": user_id, "username": username, "password_hash": password_hash}
        self._store[user_id] = user
        return user
""",
    "src/users/routes.py": """\
\"\"\"User API routes — profile retrieval and update.\"\"\"

from src.users.repository import UserRepository


class UserRoutes:
    \"\"\"HTTP route handlers for user operations.\"\"\"

    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    def get_profile(self, user_id: str) -> dict:
        \"\"\"Get a user's profile by ID.\"\"\"
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            return {"error": "User not found"}
        return {"id": user["id"], "username": user["username"]}

    def update_profile(self, user_id: str, data: dict) -> dict:
        \"\"\"Update a user's profile fields.\"\"\"
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            return {"error": "User not found"}
        user.update(data)
        return user
""",
    "tests/__init__.py": "",
    "tests/conftest.py": """\
\"\"\"Test fixtures for the acme-api test suite.\"\"\"

from src.users.repository import UserRepository
from src.auth.service import AuthService


def make_auth_service() -> AuthService:
    \"\"\"Create an AuthService with a fresh repository.\"\"\"
    repo = UserRepository()
    return AuthService(repo)
""",
    "tests/test_auth.py": """\
\"\"\"Tests for the authentication service.\"\"\"

from src.auth.service import AuthService
from src.auth.exceptions import AuthError
from src.users.repository import UserRepository


def test_authenticate_creates_token():
    repo = UserRepository()
    repo.create("alice", "abc123hash")
    service = AuthService(repo)
    # This would need a real hash match — just testing structure
    assert service is not None


def test_validate_token_rejects_short():
    repo = UserRepository()
    service = AuthService(repo)
    try:
        service.validate_token("short")
        assert False, "Should have raised"
    except AuthError:
        pass
""",
}


# ── Helpers ─────────────────────────────────────────────────────────────────


def create_sample_project(base: Path) -> Path:
    """Write the sample files into a temp directory."""
    for rel_path, content in SAMPLE_FILES.items():
        full = base / rel_path
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(content)
    return base


def section(title: str) -> None:
    print(f"\n{'=' * 70}")
    print(f"  {title}")
    print(f"{'=' * 70}")


def tool_call(number: int, call: str, description: str) -> None:
    print(f"\n{'─' * 70}")
    print(f"  Tool {number}: {call}")
    print(f"  Purpose: {description}")
    print(f"{'─' * 70}")


def show_json(label: str, raw: str, max_lines: int = 30) -> None:
    parsed = json.loads(raw)
    formatted = json.dumps(parsed, indent=2, default=str)
    lines = formatted.split("\n")
    if len(lines) > max_lines:
        shown = lines[:max_lines]
        shown.append(f"  ... ({len(lines) - max_lines} more lines)")
    else:
        shown = lines
    indented = "\n".join(f"    {line}" for line in shown)
    print(f"\n  {label}:")
    print(indented)


# ── Main ────────────────────────────────────────────────────────────────────


async def main() -> None:
    section("chuk-mcp-code-raptor — Live Indexing Demo")
    print()
    print("  This demo creates a realistic Python project, indexes it with")
    print("  the full RAPTOR + CPG pipeline, then calls all 9 tools to show")
    print("  actual structured output.")

    # ── Create project and index ────────────────────────────────────────
    section("Phase 1: Create and Index")

    with tempfile.TemporaryDirectory() as tmpdir:
        project_root = create_sample_project(Path(tmpdir))
        file_count = sum(1 for f in project_root.rglob("*.py"))
        print(f"\n  Created sample project: {project_root}")
        print(f"  Python files: {file_count}")
        print("  Modules: src/app.py, src/config.py, src/auth/*, src/users/*, tests/*")

        print("\n  Indexing...")
        start = time.monotonic()

        config = ServerConfig(target_repo=project_root)
        state = ServerState(config=config)
        await state.initialize()
        set_state(state)

        elapsed = time.monotonic() - start
        print(f"  Indexed in {elapsed:.2f}s — {len(state.chunks)} chunks created")

        # ── Orient tools ────────────────────────────────────────────────
        section("Phase 2: Orient — What Am I Looking At?")

        from chuk_mcp_code_raptor.tools.orient import get_outline, get_project_info

        tool_call(1, "get_project_info()", "Detect language, framework, and structure")
        raw = await get_project_info()
        show_json("ProjectInfo", raw)

        tool_call(2, 'get_outline("src/auth/service.py")', "Show symbols in the auth service")
        raw = await get_outline("src/auth/service.py")
        show_json("OutlineResult", raw)

        tool_call(3, 'get_outline("src/auth")', "Show all symbols in the auth module")
        raw = await get_outline("src/auth")
        show_json("OutlineResult", raw)

        # ── Find tools ──────────────────────────────────────────────────
        section("Phase 3: Find — Search and Discover")

        from chuk_mcp_code_raptor.tools.find import find_references, find_symbol, search_semantic

        tool_call(4, 'search_semantic("authentication and login")', "Semantic code search")
        raw = await search_semantic("authentication and login")
        show_json("SemanticSearchResult", raw)

        tool_call(5, 'find_symbol("AuthService")', "Find a class by name")
        raw = await find_symbol("AuthService")
        show_json("FindSymbolResult", raw)

        tool_call(6, 'find_references("AuthService")', "Find all references across codebase")
        raw = await find_references("AuthService")
        show_json("FindReferencesResult", raw)

        # ── Understand tools ────────────────────────────────────────────
        section("Phase 4: Understand — Context and Relationships")

        from chuk_mcp_code_raptor.tools.understand import get_context, get_dependencies

        tool_call(7, 'get_context("AuthService")', "Hierarchical context in the architecture")
        raw = await get_context("AuthService")
        show_json("HierarchyContext", raw)

        tool_call(8, 'get_dependencies("AuthService")', "Import and data-flow graph")
        raw = await get_dependencies("AuthService")
        show_json("DependencyGraph", raw)

        # ── Maintenance tools ───────────────────────────────────────────
        section("Phase 5: Maintenance — Keep the Index Fresh")

        from chuk_mcp_code_raptor.tools.maintenance import reindex, reindex_file

        # Simulate an edit
        service_file = project_root / "src" / "auth" / "service.py"
        original = service_file.read_text()
        service_file.write_text(
            original + "\n\n    def refresh_token(self, token: str) -> dict:\n"
            '        """Refresh an expired token."""\n'
            "        return self.validate_token(token)\n"
        )

        tool_call(
            9,
            'reindex_file("src/auth/service.py")',
            "Incrementally update after editing a file",
        )
        raw = await reindex_file("src/auth/service.py")
        show_json("FileReindexResult", raw)

        # Full reindex
        tool_call(10, "reindex()", "Full rebuild (after major changes)")
        raw = await reindex()
        show_json("ReindexResult", raw)

        # ── Summary ─────────────────────────────────────────────────────
        section("Summary")
        print()
        print("  All 9 tools demonstrated with live data:")
        print()
        print("    Orient:      get_project_info, get_outline")
        print("    Find:        search_semantic, find_symbol, find_references")
        print("    Understand:  get_context, get_dependencies")
        print("    Maintenance: reindex_file, reindex")
        print()
        print("  Key points:")
        print(f"    - Indexed {file_count} Python files into {len(state.chunks)} semantic chunks")
        print("    - RAPTOR hierarchy enables architectural vs implementation search")
        print("    - CPG tracks imports, calls, and data flow between symbols")
        print("    - Incremental reindex updates the index without full rebuild")
        print("    - All output is structured Pydantic JSON, not raw file dumps")
        print()


if __name__ == "__main__":
    asyncio.run(main())

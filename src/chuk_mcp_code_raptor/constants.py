"""Enums, literals, and constants. No magic strings anywhere else."""

from __future__ import annotations

from enum import Enum


# ---------------------------------------------------------------------------
# Server identity
# ---------------------------------------------------------------------------
SERVER_NAME: str = "chuk-mcp-code-raptor"
SERVER_VERSION: str = "0.1.0"
SERVER_DESCRIPTION: str = (
    "Deep code intelligence via RAPTOR hierarchical indexing and code property graphs"
)

# ---------------------------------------------------------------------------
# Tool groups — mirrors the folder layout in tools/
# ---------------------------------------------------------------------------


class ToolGroup(str, Enum):
    ORIENT = "orient"
    FIND = "find"
    UNDERSTAND = "understand"
    MAINTENANCE = "maintenance"


# ---------------------------------------------------------------------------
# Symbol / AST
# ---------------------------------------------------------------------------


class SymbolKind(str, Enum):
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"
    VARIABLE = "variable"
    IMPORT = "import"
    CONSTANT = "constant"
    PROPERTY = "property"
    MODULE = "module"


# ---------------------------------------------------------------------------
# Query routing
# ---------------------------------------------------------------------------


class QueryLevel(str, Enum):
    CHUNK = "chunk"
    FILE = "file"
    MODULE = "module"
    REPOSITORY = "repository"


class QueryType(str, Enum):
    ARCHITECTURAL = "architectural"
    IMPLEMENTATION = "implementation"
    RELATIONSHIP = "relationship"
    API = "api"
    QUALITY = "quality"
    GENERAL = "general"


# ---------------------------------------------------------------------------
# Project characteristics — detected by the scanner
# ---------------------------------------------------------------------------


class Language(str, Enum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    RUST = "rust"
    GO = "go"
    JAVA = "java"
    RUBY = "ruby"
    CPP = "c++"
    C = "c"
    CSHARP = "c#"
    SWIFT = "swift"
    KOTLIN = "kotlin"
    SCALA = "scala"
    PHP = "php"
    LUA = "lua"
    SHELL = "shell"


class Framework(str, Enum):
    DJANGO = "django"
    FASTAPI = "fastapi"
    FLASK = "flask"
    NEXTJS = "nextjs"
    REACT = "react"
    VUE = "vue"
    ANGULAR = "angular"
    EXPRESS = "express"


class PackageManager(str, Enum):
    UV = "uv"
    POETRY = "poetry"
    PIPENV = "pipenv"
    PIP = "pip"
    PNPM = "pnpm"
    YARN = "yarn"
    NPM = "npm"
    CARGO = "cargo"
    GO = "go"
    BUNDLER = "bundler"


class TestFramework(str, Enum):
    PYTEST = "pytest"
    JEST = "jest"
    MOCHA = "mocha"
    KARMA = "karma"
    VITEST = "vitest"
    CARGO_TEST = "cargo test"
    GO_TEST = "go test"


class RelationshipKind(str, Enum):
    CALLS = "calls"
    CALLED_BY = "called_by"
    IMPORTS = "imports"
    IMPORTED_BY = "imported_by"
    USES = "uses"
    USED_BY = "used_by"
    DEFINES = "defines"
    CONTAINS = "contains"
    SIMILAR_TO = "similar_to"
    CALL_GRAPH = "call_graph"
    DATA_FLOW = "data_flow"
    IMPORT_GRAPH = "import_graph"
    TEXT_REFERENCE = "text_reference"


# ---------------------------------------------------------------------------
# Provider selection (for config)
# ---------------------------------------------------------------------------


class EmbeddingProviderKind(str, Enum):
    LOCAL = "local"
    OPENAI = "openai"
    COHERE = "cohere"


class SummarizationProviderKind(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    LOCAL = "local"


# ---------------------------------------------------------------------------
# Numeric defaults
# ---------------------------------------------------------------------------
DEFAULT_MAX_RESULTS: int = 10
DEFAULT_TOKEN_BUDGET: int = 8000
DEFAULT_TIMEOUT_SECONDS: int = 30
DEFAULT_MAX_FILE_SIZE_BYTES: int = 1_000_000

# ---------------------------------------------------------------------------
# Path conventions
# ---------------------------------------------------------------------------
INDEX_DIR_NAME: str = ".raptor"

DEFAULT_EXCLUDE_PATTERNS: list[str] = [
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    "dist",
    "build",
    "*.egg-info",
]

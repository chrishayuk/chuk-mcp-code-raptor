"""Test the converter layer."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace


from chuk_mcp_code_raptor.constants import QueryLevel, QueryType, SymbolKind
from chuk_mcp_code_raptor.indexing.converters import (
    chunk_to_symbol_info,
    chunk_type_to_symbol_kind,
    hierarchy_context_dict_to_model,
    raptor_level_to_query_level,
    raptor_query_type_to_ours,
    search_dict_to_semantic_search_result,
    search_result_to_semantic_match,
)


class TestEnumConverters:
    def test_raptor_level_all(self) -> None:
        assert raptor_level_to_query_level(0) == QueryLevel.CHUNK
        assert raptor_level_to_query_level(1) == QueryLevel.FILE
        assert raptor_level_to_query_level(2) == QueryLevel.MODULE
        assert raptor_level_to_query_level(3) == QueryLevel.REPOSITORY

    def test_raptor_level_unknown_defaults_to_chunk(self) -> None:
        assert raptor_level_to_query_level(99) == QueryLevel.CHUNK

    def test_query_type_all(self) -> None:
        assert raptor_query_type_to_ours("architectural") == QueryType.ARCHITECTURAL
        assert raptor_query_type_to_ours("implementation") == QueryType.IMPLEMENTATION
        assert raptor_query_type_to_ours("relationship") == QueryType.RELATIONSHIP
        assert raptor_query_type_to_ours("api") == QueryType.API
        assert raptor_query_type_to_ours("quality") == QueryType.QUALITY
        assert raptor_query_type_to_ours("general") == QueryType.GENERAL

    def test_query_type_unknown(self) -> None:
        assert raptor_query_type_to_ours("unknown") == QueryType.GENERAL

    def test_chunk_type_to_symbol(self) -> None:
        assert chunk_type_to_symbol_kind("function") == SymbolKind.FUNCTION
        assert chunk_type_to_symbol_kind("class") == SymbolKind.CLASS
        assert chunk_type_to_symbol_kind("method") == SymbolKind.METHOD
        assert chunk_type_to_symbol_kind("import") == SymbolKind.IMPORT
        assert chunk_type_to_symbol_kind("variable") == SymbolKind.VARIABLE

    def test_chunk_type_tree_sitter_names(self) -> None:
        assert chunk_type_to_symbol_kind("function_definition") == SymbolKind.FUNCTION
        assert chunk_type_to_symbol_kind("class_definition") == SymbolKind.CLASS
        assert chunk_type_to_symbol_kind("import_statement") == SymbolKind.IMPORT
        assert chunk_type_to_symbol_kind("assignment") == SymbolKind.VARIABLE


class TestSearchConverters:
    def test_single_match(self) -> None:
        raw_result = {
            "file_path": "src/auth.py",
            "content": "class AuthService:\n    ...",
            "score": 0.95,
            "level": 1,
            "summary": "Auth service",
            "metadata": {"start_line": 10, "end_line": 50, "file_path": "src/auth.py"},
        }
        match = search_result_to_semantic_match(raw_result)
        assert match.file_path == Path("src/auth.py")
        assert match.score == 0.95
        assert match.level == QueryLevel.FILE
        assert match.start_line == 10

    def test_missing_fields_default(self) -> None:
        match = search_result_to_semantic_match({})
        assert match.file_path == Path(".")
        assert match.score == 0.0
        assert match.content == ""

    def test_full_search_result(self) -> None:
        raw = {
            "query_type": "architectural",
            "results": [
                {"content": "a", "score": 0.9, "level": 1, "metadata": {}},
                {"content": "b", "score": 0.8, "level": 0, "metadata": {}},
            ],
            "tokens_used": 1500,
        }
        result = search_dict_to_semantic_search_result("test query", raw)
        assert result.query == "test query"
        assert result.query_type == QueryType.ARCHITECTURAL
        assert len(result.matches) == 2
        assert result.token_usage == 1500

    def test_empty_search_result(self) -> None:
        result = search_dict_to_semantic_search_result("q", {})
        assert result.matches == []
        assert result.token_usage == 0


class TestChunkToSymbolInfo:
    def _make_chunk(self, **overrides):
        defaults = {
            "file_path": "src/main.py",
            "content": "def hello():\n    return 42\n",
            "start_line": 1,
            "end_line": 3,
            "chunk_type": "function",
            "metadata": {"identifier": "hello"},
        }
        defaults.update(overrides)
        return SimpleNamespace(**defaults)

    def test_basic_conversion(self) -> None:
        chunk = self._make_chunk()
        sym = chunk_to_symbol_info(chunk, Path("/repo"))
        assert sym is not None
        assert sym.name == "hello"
        assert sym.kind == SymbolKind.FUNCTION
        assert sym.start_line == 1
        assert sym.signature == "def hello()"

    def test_no_identifier_uses_first_line(self) -> None:
        chunk = self._make_chunk(metadata={})
        sym = chunk_to_symbol_info(chunk, Path("/repo"))
        assert sym is not None
        assert "def hello" in sym.name

    def test_empty_content_returns_none(self) -> None:
        chunk = self._make_chunk(metadata={}, content="")
        sym = chunk_to_symbol_info(chunk, Path("/repo"))
        assert sym is None

    def test_class_signature(self) -> None:
        chunk = self._make_chunk(
            content="class Foo(Bar):\n    pass\n",
            chunk_type="class",
            metadata={"identifier": "Foo"},
        )
        sym = chunk_to_symbol_info(chunk, Path("/repo"))
        assert sym is not None
        assert sym.kind == SymbolKind.CLASS
        assert sym.signature == "class Foo(Bar)"

    def test_docstring_extraction(self) -> None:
        chunk = self._make_chunk(
            content='def greet():\n    """Say hello."""\n    pass\n',
        )
        sym = chunk_to_symbol_info(chunk, Path("/repo"))
        assert sym is not None
        assert sym.docstring == "Say hello."


class TestHierarchyContextConverter:
    def test_full_context(self) -> None:
        raw = {
            "hierarchy_path": [
                {"level": 0, "name": "func", "summary": "A function"},
                {"level": 1, "name": "file.py", "summary": "A file"},
            ],
            "related_chunks": ["Foo", "Bar"],
            "architectural_context": {
                "importance_level": "service layer",
                "impact_scope": 5,
            },
        }
        ctx = hierarchy_context_dict_to_model("func", raw)
        assert ctx.target == "func"
        assert len(ctx.hierarchy_path) == 2
        assert ctx.hierarchy_path[0].level == QueryLevel.CHUNK
        assert ctx.hierarchy_path[1].level == QueryLevel.FILE
        assert ctx.related_components == ["Foo", "Bar"]
        assert ctx.architectural_role == "service layer"
        assert ctx.impact_scope == 5

    def test_empty_context(self) -> None:
        ctx = hierarchy_context_dict_to_model("x", {})
        assert ctx.target == "x"
        assert ctx.hierarchy_path == []
        assert ctx.related_components == []
        assert ctx.impact_scope == 0

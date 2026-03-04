"""Test that all Pydantic models validate and serialize correctly."""

from __future__ import annotations

from pathlib import Path

from chuk_mcp_code_raptor.constants import (
    QueryLevel,
    QueryType,
    SymbolKind,
)
from chuk_mcp_code_raptor.models.find import (
    FindReferencesResult,
    FindSymbolResult,
    ReferenceLocation,
    SemanticMatch,
    SemanticSearchResult,
    SymbolMatch,
)
from chuk_mcp_code_raptor.models.maintenance import FileReindexResult, ReindexResult
from chuk_mcp_code_raptor.models.orient import (
    FileEntry,
    ListFilesResult,
    OutlineResult,
    ProjectInfo,
    SymbolInfo,
)
from chuk_mcp_code_raptor.models.understand import (
    DependencyGraph,
    DependencyNode,
    HierarchyContext,
    HierarchyStep,
)


class TestOrientModels:
    def test_project_info_round_trip(self) -> None:
        info = ProjectInfo(
            name="my-project",
            root_path=Path("/tmp/repo"),
            languages=["python", "javascript"],
            framework="fastapi",
            package_manager="poetry",
            test_framework="pytest",
            file_count=42,
        )
        data = info.model_dump()
        restored = ProjectInfo.model_validate(data)
        assert restored.name == "my-project"
        assert restored.languages == ["python", "javascript"]

    def test_file_entry(self) -> None:
        entry = FileEntry(path=Path("src/main.py"), size_bytes=1024)
        assert entry.is_directory is False

    def test_list_files_result(self) -> None:
        result = ListFilesResult(
            root=Path("/tmp"),
            entries=[FileEntry(path=Path("a.py"), size_bytes=10)],
            total_files=1,
        )
        assert len(result.entries) == 1

    def test_symbol_info(self) -> None:
        sym = SymbolInfo(
            name="hello",
            kind=SymbolKind.FUNCTION,
            file_path=Path("main.py"),
            start_line=1,
            end_line=3,
            signature="def hello() -> str",
        )
        assert sym.kind == SymbolKind.FUNCTION

    def test_outline_result(self) -> None:
        outline = OutlineResult(path=Path("main.py"), language="python")
        assert outline.symbols == []


class TestFindModels:
    def test_semantic_match(self) -> None:
        match = SemanticMatch(
            file_path=Path("b.py"),
            score=0.95,
            level=QueryLevel.MODULE,
        )
        assert match.level == QueryLevel.MODULE

    def test_semantic_search_result(self) -> None:
        result = SemanticSearchResult(
            query="how does auth work",
            query_type=QueryType.ARCHITECTURAL,
            level=QueryLevel.MODULE,
        )
        assert result.query_type == QueryType.ARCHITECTURAL

    def test_semantic_search_result_json(self) -> None:
        result = SemanticSearchResult(query="foo")
        json_str = result.model_dump_json()
        assert "foo" in json_str

    def test_symbol_match(self) -> None:
        match = SymbolMatch(
            name="MyClass",
            kind=SymbolKind.CLASS,
            file_path=Path("models.py"),
            line=15,
        )
        assert match.score == 1.0  # default = exact

    def test_find_symbol_result(self) -> None:
        result = FindSymbolResult(query="MyClass", kind_filter=SymbolKind.CLASS)
        assert result.matches == []

    def test_reference_location(self) -> None:
        ref = ReferenceLocation(
            file_path=Path("test.py"),
            line=42,
            relationship="calls",
        )
        assert ref.relationship == "calls"

    def test_find_references_result(self) -> None:
        result = FindReferencesResult(symbol_name="foo", total_references=0)
        assert result.definition_file is None


class TestUnderstandModels:
    def test_hierarchy_context(self) -> None:
        ctx = HierarchyContext(
            target="auth.login",
            hierarchy_path=[
                HierarchyStep(level=QueryLevel.CHUNK, name="login"),
                HierarchyStep(level=QueryLevel.FILE, name="auth.py"),
                HierarchyStep(level=QueryLevel.MODULE, name="auth"),
            ],
            impact_scope=5,
        )
        assert len(ctx.hierarchy_path) == 3

    def test_dependency_graph(self) -> None:
        graph = DependencyGraph(
            target="auth.py",
            imports=[DependencyNode(name="jwt", kind=SymbolKind.MODULE)],
        )
        assert len(graph.imports) == 1
        assert graph.used_by == []


class TestMaintenanceModels:
    def test_reindex_result(self) -> None:
        result = ReindexResult(files_indexed=10, chunks_created=50, duration_ms=1200)
        assert result.files_indexed == 10

    def test_file_reindex_result(self) -> None:
        result = FileReindexResult(
            path=Path("src/main.py"),
            chunks_updated=2,
            chunks_added=1,
            chunks_removed=0,
            duration_ms=45,
        )
        assert result.path == Path("src/main.py")

    def test_reindex_result_defaults(self) -> None:
        result = ReindexResult()
        assert result.files_indexed == 0
        assert result.duration_ms == 0

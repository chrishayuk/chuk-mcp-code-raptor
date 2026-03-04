# chuk-mcp-code-raptor — Roadmap

A pure code intelligence MCP server. No filesystem, no git, no shell — just the things your client can't already do.

Built on `chuk-mcp-server` (the framework) and `chuk-code-raptor` (the brain).

---

## What Already Exists

**chuk-code-raptor** is not a sketch — it's 16,000+ lines of working infrastructure:

| Component | Status | What It Does |
|-----------|--------|--------------|
| SemanticChunk model | Done | Content fingerprinting (SHA256), versioned embeddings, quality metrics, relationship tracking |
| ChunkingEngine | Done | 20+ parsers (Python, JS, Rust, HTML, CSS, etc.) with tree-sitter, YAML registry, fallback chains |
| RAPTOR hierarchy | Done | 5-level tree (chunk → file → module → repository → domain) with multi-type summaries |
| Code Property Graph | Done | Typed edges (calls, depends_on, uses, similar_to), incremental updates, impact sets |
| Intelligent search | Done | Query classification → routing (architectural/implementation/relationship/api/quality/general) |
| Token-budget search | Done | `max_tokens` parameter, efficiency tracking, curated results |
| Incremental updates | Done | Triple fingerprinting, dirty node propagation, affected ancestor traversal |
| Quality scoring | Done | 11 metrics per chunk (documentation, testability, readability, etc.) |
| Graph analytics | Done | PageRank, centrality, community detection |

**chuk-mcp-server** provides the framework:

| Feature | What It Gives Us |
|---------|-----------------|
| `@tool` decorator | Function → MCP tool with auto schema from type hints |
| Eager schema caching | Pre-serialized with orjson at registration, zero per-request cost |
| Dual transport | HTTP (Starlette/Uvicorn) + STDIO, auto-detected |
| Smart config | Cloud/container/environment auto-detection |
| Composition | `import_server`, `mount`, proxy modes for multi-server setups |
| Testing | `ToolRunner` for zero-transport-overhead testing |

**The gap is plumbing, not invention.** The hard parts — hierarchical indexing, query routing, incremental updates, quality scoring — are done. What remains is: real embeddings, LLM summarization, and the MCP tool wrapper.

---

## Architectural Principles

These are non-negotiable. Every file, every function, every PR is measured against them.

### 1. Async Native

Every I/O-touching function is `async def`. No `sync_to_async` wrappers, no thread pool hacks, no `asyncio.run()` buried inside library code. The entire call chain from MCP transport → tool handler → indexing pipeline → embedding provider is async end-to-end.

```python
# Yes
async def search_semantic(query: str, max_results: int = 10) -> SemanticSearchResult:
    chunks = await state.raptor.intelligent_search(query, max_results)
    ...

# No
def search_semantic(query: str) -> dict:
    return asyncio.run(_search(query))  # blocks the event loop
```

### 2. Pydantic Native

All data boundaries — tool inputs, tool outputs, config, internal state — are Pydantic `BaseModel` subclasses. No raw dicts crossing function boundaries. Validation, serialization, and documentation come from the model definitions, not from hand-written checks.

```python
# Yes
class SemanticMatch(BaseModel):
    file_path: Path
    score: float
    level: QueryLevel

# No
def search(query: str) -> dict:
    return {"file": "...", "score": 0.9}
```

### 3. Composable

Every component works standalone and composes with others. The indexing pipeline doesn't know about MCP. The tools don't know about the transport. Embedding providers don't know about RAPTOR. Dependencies point inward, never outward.

```
Transport (stdio/HTTP)
    → Tool handlers (pure functions taking Pydantic models)
        → ServerState (holds index, CPG, RAPTOR)
            → Indexing pipeline (scan, chunk, embed, build)
                → Providers (embedding, summarization)
```

A tool handler receives typed params and returns a typed result. It doesn't import the server. It doesn't know how it was called.

### 4. No Magic Strings

Every string that appears more than once or carries semantic meaning becomes an `Enum`, a `Literal` type, or a module-level constant. grep for bare string comparisons should return zero hits in tool logic.

```python
# Yes
class SymbolKind(str, Enum):
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"

# No
if kind == "fucntion":  # typo, silent bug
```

### 5. No Dictionary Goop

Dicts are for genuinely dynamic/unknown-shape data (e.g., raw JSON from an external API before parsing). Everywhere else, use Pydantic models or dataclasses. If you're writing `result["key"]`, ask why it isn't `result.key`.

### 6. DRY

Extract shared logic into focused utilities. But don't abstract prematurely — three concrete usages before extracting. When you do extract, make the abstraction earn its keep by simplifying each call site.

### 7. Small Files, Good Folder Structure

No file exceeds ~300 lines. If it does, it has too many responsibilities. One module = one concept. The folder tree should read like a table of contents.

---

## Design Decision: Intelligence-First, Standalone-Ready

The core tools provide capabilities that no client has built-in — semantic search, dependency graphs, hierarchical context, AST-aware symbol lookup. Rich clients like Claude Code and Cursor already have file reading, grep, and shell access, so they only need the intelligence layer.

But lightweight clients like **mcp-cli** have *no* built-in tools — they rely entirely on what the MCP server provides. For these clients, the server also offers basic code access tools (`read_file`, `list_files`, `search_text`) so the LLM can follow up on intelligence results by reading actual code.

| Capability | Intelligence tools (all clients) | Code access tools (standalone clients) |
|---|---|---|
| Find code by meaning | `search_semantic` | — |
| Find symbols by name | `find_symbol`, `find_references` | — |
| Understand architecture | `get_context`, `get_dependencies` | — |
| Read actual code | — | `read_file` |
| Browse file tree | — | `list_files` |
| Text search (grep) | — | `search_text` |

When the client edits a file, it calls `reindex_file` to keep the index current. Or file watching (Phase 3) handles it automatically.

---

## The Tool Surface

13 tools across 6 groups.

### Session — Project Selection (1 tool)

| Tool | Input | Output | Maps To |
|------|-------|--------|---------|
| `set_project` | `project_path?` | files indexed, chunks created, duration | `initialize_state()` pipeline |

The `set_project` tool must be called before any other tool. If `project_path` is omitted, it falls back to the `CODE_RAPTOR_PROJECT` environment variable. Calling with a new path re-indexes; calling with the same path is a no-op.

### Orient — Project Awareness (2 tools)

| Tool | Input | Output | Maps To |
|------|-------|--------|---------|
| `get_project_info` | none | language, framework, package manager, test framework, entry points | Project scanner heuristics |
| `get_outline` | `path` (file or dir) | symbols with line numbers, signatures, docstrings | Tree-sitter AST extraction |

### Find — Search & Discovery (3 tools)

| Tool | Input | Output | Maps To |
|------|-------|--------|---------|
| `search_semantic` | `query`, `max_results?`, `token_budget?` | ranked results with score, summary, file_path, search_method | `RaptorBuilder.intelligent_search()` |
| `find_symbol` | `name`, `kind?` | matching symbols with file paths and line numbers | AST-based chunk store query |
| `find_references` | `symbol_name`, `file_path?` | everywhere that symbol is used | `CPG.get_neighbors()` + `get_impact_set()` |

### Understand — Context & Relationships (2 tools)

| Tool | Input | Output | Maps To |
|------|-------|--------|---------|
| `get_context` | `target` (symbol or file) | hierarchy path, related components, dependencies, impact scope | `RaptorBuilder.get_hierarchical_context()` |
| `get_dependencies` | `target` (file or symbol) | imports/uses and imported-by/used-by (directed graph) | `CPG` edge traversal |

### Code Access — Standalone Client Support (3 tools)

| Tool | Input | Output | Maps To |
|------|-------|--------|---------|
| `read_file` | `path`, `start_line?`, `end_line?` | file contents with line numbers | Direct file read within `target_repo` |
| `list_files` | `path?`, `pattern?` | file tree with sizes and types | Directory walk within `target_repo` |
| `search_text` | `pattern`, `path?`, `max_results?` | matching lines with file paths and line numbers | Text search (grep-like) within `target_repo` |

These tools exist for lightweight MCP clients (like mcp-cli) that don't have built-in file access. Rich clients like Claude Code can ignore them — they have better native equivalents. All three are **read-only** and scoped to the active project directory.

### Maintenance — Index Management (2 tools)

| Tool | Input | Output | Maps To |
|------|-------|--------|---------|
| `reindex` | none | files_indexed, chunks_created, duration_ms | Full indexing pipeline |
| `reindex_file` | `path` | chunks_updated, chunks_added, chunks_removed | Incremental update pipeline |

### Design Constraints

- **Every search tool accepts a token budget.** The agent says "give me the best context in 2000 tokens" and gets curated results, not a firehose.
- **Structured output everywhere.** `get_outline` returns typed symbol objects. `find_references` returns locations with relationship types.
- **RAPTOR level is implicit, not explicit.** "How does the processing system work?" routes to architecture level. "Show me the cache TTL logic" routes to chunk level.
- **All intelligence and code access tools are read-only.** Marked with `readOnlyHint=True`. The client does all mutation.
- **Code access tools are sandboxed.** All paths resolve within `target_repo` — no escape to parent directories.
- **Session and maintenance tools are idempotent.** Calling `set_project` or `reindex` twice gives the same result. Safe to retry.

---

## Phased Delivery

### Phase 0 — Scaffold ✅
**Goal:** MCP server that starts, registers all 9 tools, deploys via stdio and HTTP.

```
src/chuk_mcp_code_raptor/
├── __init__.py
├── __main__.py            # python -m chuk_mcp_code_raptor
├── server.py              # ChukMCPServer instance, tool registration
├── config.py              # ServerConfig Pydantic model
├── state.py               # ServerState (holds index, CPG, RAPTOR builder)
├── constants.py           # All enums, literals, constants
├── protocols.py           # Structural typing protocols
├── models/                # Pydantic models for tool I/O
│   ├── orient.py          # ProjectInfo, SymbolInfo, OutlineResult
│   ├── find.py            # SemanticMatch, SymbolMatch, ReferenceLocation
│   ├── understand.py      # HierarchyContext, DependencyGraph
│   └── maintenance.py     # ReindexResult, FileReindexResult
├── tools/                 # Tool handlers (pure async functions)
│   ├── session.py         # set_project
│   ├── orient.py          # get_project_info, get_outline
│   ├── find.py            # search_semantic, find_symbol, find_references
│   ├── understand.py      # get_context, get_dependencies
│   ├── code_access.py     # read_file, list_files, search_text (Phase 1.6)
│   └── maintenance.py     # reindex, reindex_file
├── indexing/              # Index pipeline
│   ├── pipeline.py        # Orchestration: scan → chunk → embed → build
│   ├── scanner.py         # Project detection (language, framework, tests)
│   ├── converters.py      # chuk-code-raptor ↔ Pydantic adapters
│   └── providers/         # Pluggable backends
│       ├── embeddings.py  # EmbeddingProvider protocol + implementations
│       └── summarization.py
└── utils/                 # Shared leaf utilities
    ├── async_bridge.py    # run_sync() — wraps sync calls in executor
    ├── paths.py           # Path resolution and validation
    ├── subprocess.py      # Async subprocess runner
    └── diff.py            # Unified diff generation
```

**Delivered:**
- [x] `pyproject.toml` with dependencies on `chuk-mcp-server` and `chuk-code-raptor`
- [x] `constants.py` — 7 enums (`ToolGroup`, `SymbolKind`, `QueryLevel`, `QueryType`, etc.)
- [x] `config.py` — `ServerConfig` Pydantic model
- [x] `state.py` — `ServerState` class with lazy init and module singleton
- [x] `models/` — Pydantic input/output models for all 4 tool groups
- [x] `tools/` — all 9 tool handlers as async stubs with MCP hints
- [x] `server.py` + `__main__.py` — runs via `python -m chuk_mcp_code_raptor`
- [x] `utils/` — `paths.py`, `subprocess.py`, `diff.py`
- [x] 54 tests passing — enums, config, models, state, tool registration, utils

---

### Phase 1 — Working Intelligence ✅
**Goal:** All 9 tools implemented with real embeddings and a working RAPTOR index. An agent can connect, index a repo, and get intelligent answers.

**Work:**

1. **Project scanner** (`indexing/scanner.py`)
   - Walk target repo, detect: language (file extensions + config files), framework (imports/config), package manager (lock files), test framework (config/imports)
   - Return `ProjectInfo` model

2. **Indexing pipeline** (`indexing/pipeline.py`)
   - Scan repo → chunk all files via `ChunkingEngine` → generate embeddings → build RAPTOR tree → build CPG
   - Store state in `ServerState`
   - Progress reporting to stderr

3. **Embedding integration** (`indexing/providers/embeddings.py`)
   - `EmbeddingProvider` protocol implementations: sentence-transformers (local, default), OpenAI, Cohere
   - Called during pipeline: each `SemanticChunk` gets `set_embedding()` with real vectors

4. **Wire all 9 tools**
   - `get_project_info` → `scanner.scan()` → `ProjectInfo`
   - `get_outline` → tree-sitter AST → `OutlineResult`
   - `search_semantic` → `RaptorBuilder.intelligent_search()` → `SemanticSearchResult`
   - `find_symbol` → chunk store query by name/kind → `FindSymbolResult`
   - `find_references` → CPG `get_neighbors()` → `FindReferencesResult`
   - `get_context` → `RaptorBuilder.get_hierarchical_context()` → `HierarchyContext`
   - `get_dependencies` → CPG edge traversal → `DependencyGraph`
   - `reindex` → full pipeline run → `ReindexResult`
   - `reindex_file` → incremental update → `FileReindexResult`

**Deliverables:**
- [x] `EmbeddingProvider` protocol + local sentence-transformers implementation
- [x] Indexing pipeline: scan → chunk → embed → RAPTOR tree → CPG
- [x] All 9 tools returning real, structured results
- [x] Integration test: index a small repo, run all tools, verify output
- [x] Test with Claude Code as the client (stdio mode)

---

### Phase 1.5 — MCP Client Integration ✅
**Goal:** Server works end-to-end with mcp-cli and other MCP clients. Interactive project selection, proper stdio transport, JSON-RPC compatibility.

**Work:**

1. **STDIO transport fix** — switched from `ChukMCPServer().run()` (HTTP default) to framework-level `run(transport="stdio")`, matching the pattern in `chuk-mcp-open-meteo`. Suppressed logging in stdio mode to avoid corrupting the JSON-RPC stream.

2. **`set_project` tool** — interactive project selection within a session. Eliminates the need to configure `target_repo` at startup. Falls back to `CODE_RAPTOR_PROJECT` environment variable.

3. **`console_scripts` entry point** — `chuk-mcp-code-raptor` command registered in `pyproject.toml` for clean `uv run` invocation.

4. **JSON-RPC type coercion** — fixed `search_semantic` crash where `max_results` and `token_budget` arrived as strings from JSON-RPC but `chuk_code_raptor` does integer division internally.

5. **Example configs** — `examples/mcp_config.json` with installed, dev, uv, and env-var variants.

**Deliverables:**
- [x] `server.py` rewritten to match working open-meteo pattern (stdio default, log suppression)
- [x] `set_project` tool with env var fallback (`CODE_RAPTOR_PROJECT`)
- [x] `[project.scripts]` entry point for `chuk-mcp-code-raptor` command
- [x] `search_semantic` int coercion fix for JSON-RPC string params
- [x] `examples/mcp_config.json` with 4 config variants
- [x] Tested with mcp-cli: 10 tools discovered, `set_project` + `find_symbol` + `get_dependencies` chain working
- [x] 104 tests passing, `make check` clean (lint, typecheck, security, tests)

---

### Phase 1.6 — Code Access Tools
**Goal:** Standalone MCP clients (mcp-cli, custom agents) can read code, browse files, and text-search without needing their own filesystem tools. The LLM can follow up on intelligence results by reading the actual code.

**Why:** Phase 1.5 testing with mcp-cli revealed that the LLM could find symbols and understand structure, but couldn't read file contents. It gave generic advice ("it is likely dedicated to...") instead of specific code-level answers. Rich clients like Claude Code don't need these tools — they have `Read`, `Grep`, `Glob` built in — but lightweight clients have nothing.

**Work:**

1. **`read_file` tool** (`tools/code_access.py`)
   - Read file contents within the active project, with optional line range (`start_line`, `end_line`)
   - Returns content with line numbers, language detection, file size
   - Path sandboxed to `target_repo` — no directory traversal escape

2. **`list_files` tool**
   - List files and directories within the active project
   - Optional `path` (subdirectory) and `pattern` (glob filter, e.g. `*.py`)
   - Returns file tree with sizes, types, and relative paths
   - Respects exclude patterns from config (`.git`, `node_modules`, etc.)

3. **`search_text` tool**
   - Grep-like text search across the project
   - Input: `pattern` (text or regex), optional `path` (scope), optional `max_results`
   - Returns matching lines with file paths, line numbers, and surrounding context
   - Complements `search_semantic` — exact text matches vs meaning-based matches

**Deliverables:**
- [ ] `tools/code_access.py` with 3 read-only tools
- [ ] Path sandboxing utility (reuse `resolve_repo_path`, add escape detection)
- [ ] Pydantic models for tool outputs (`FileContent`, `FileTree`, `TextSearchResult`)
- [ ] Exclude pattern support (skip `.git`, `node_modules`, binary files)
- [ ] Integration tests for all 3 tools
- [ ] Tested end-to-end with mcp-cli: LLM reads code after `find_symbol`, gives specific answers

---

### Phase 2 — LLM Summarization
**Goal:** RAPTOR summaries generated by LLM instead of empty strings. Dramatically improves `search_semantic` and `get_context` quality.

**Work:**

1. **Summarization provider** (`indexing/providers/summarization.py`)
   - `SummarizationProvider` protocol implementations: Anthropic, OpenAI, local (ollama)
   - Per-`SummaryType` prompt templates (FUNCTIONAL, ARCHITECTURAL, API, etc.)
   - Batch-friendly: summarize multiple chunks in one call

2. **Pipeline integration**
   - During RAPTOR tree construction: summarize parent nodes after clustering
   - During incremental updates: only re-summarize dirty nodes + ancestors
   - Cache summaries with content hash — skip if unchanged

3. **Cost control**
   - Token budget per summary (configurable)
   - Batch summarization to minimize API calls
   - Local model option for zero-cost (ollama)

**Deliverables:**
- [ ] `SummarizationProvider` + Anthropic/OpenAI/local implementations
- [ ] RAPTOR tree nodes have real summaries at all levels
- [ ] Incremental summarization: edit → only affected summaries regenerate

---

### Phase 3 — File Watching & Persistence
**Goal:** The index stays current without manual `reindex_file` calls, and survives restarts.

**Work:**

1. **File watcher** (`indexing/watcher.py`)
   - `watchfiles` (Rust-based) for filesystem events
   - On change: debounce → incremental update pipeline
   - Ignores patterns from config + .gitignore

2. **Index persistence** (`indexing/storage.py`)
   - Serialize: chunks, RAPTOR tree, CPG, embeddings → SQLite
   - On startup: load persisted index, incremental update for changed files
   - Index location: `.raptor/` in target repo

3. **Startup optimization**
   - Cold start: full pipeline with progress
   - Warm start: load index, update changed files
   - Hot start: load index, ready immediately

**Deliverables:**
- [ ] File watcher that triggers incremental updates on save
- [ ] SQLite persistence for full index state
- [ ] Warm start in seconds, not minutes

---

### Phase 4 — Production Hardening
**Goal:** Robust enough for daily use by teams.

**Work:**

1. **Concurrency** — read-write lock for index consistency under concurrent tool calls
2. **Large repos** — streaming index build, configurable chunk limits, `.raptorignore`
3. **Error handling** — structured errors, graceful degradation (no embeddings → text search fallback)
4. **Observability** — OpenTelemetry spans, index health endpoint, search quality metrics
5. **Configuration** — `chuk-mcp-code-raptor.toml` or environment variables

**Deliverables:**
- [ ] Handles 100k+ file repos without OOM
- [ ] Structured error responses for all tools
- [ ] Health/metrics endpoint
- [ ] Configuration file support

---

## Dependency Chain

```
Phase 0 (scaffold) ✅
    │
    ▼
Phase 1 (working intelligence) ✅
    │
    ▼
Phase 1.5 (MCP client integration) ✅
    │
    ├──▶ Phase 1.6 (code access tools) ──── next up
    │
    ├──▶ Phase 2 (LLM summaries) ──── can start in parallel
    │
    ▼
Phase 3 (file watching + persistence)
    │
    ▼
Phase 4 (production hardening)
```

Phase 1.6 and Phase 2 are independent and can be built in parallel.

---

## Success Criteria

**Phase 1 shipped:** An agent connects via stdio, indexes a repo, and `search_semantic` returns results that understand the codebase hierarchy — "how does auth work" finds the auth module, not just files containing the word "auth".

**Phase 1.6 shipped:** An mcp-cli user asks "how does error handling work in this codebase?" and the LLM chains `search_semantic` → `read_file` to find patterns, read the actual implementation, and give specific, code-level answers — not generic advice.

**Phase 3 shipped:** The server starts in seconds on warm repos. The agent edits files with its own tools and the index stays current via file watching. No manual `reindex_file` needed.

**Phase 4 shipped:** Teams use it daily. Handles large codebases. Survives restarts. Doesn't corrupt state under concurrent access.

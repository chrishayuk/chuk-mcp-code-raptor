"""Project scanner — detect language, framework, package manager, test framework.

Walks the target repo and uses heuristics (config files, file extensions,
import patterns) to populate a ProjectInfo model.
"""

from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path

from chuk_mcp_code_raptor.constants import (
    DEFAULT_EXCLUDE_PATTERNS,
    Framework,
    Language,
    PackageManager,
    TestFramework,
)
from chuk_mcp_code_raptor.models.orient import ProjectInfo
from chuk_mcp_code_raptor.utils.async_bridge import run_sync
from chuk_mcp_code_raptor.utils.paths import should_exclude

logger = logging.getLogger(__name__)

# ── Extension → Language mapping ────────────────────────────────────────────

_EXT_TO_LANG: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".js": Language.JAVASCRIPT,
    ".jsx": Language.JAVASCRIPT,
    ".ts": Language.TYPESCRIPT,
    ".tsx": Language.TYPESCRIPT,
    ".rs": Language.RUST,
    ".go": Language.GO,
    ".java": Language.JAVA,
    ".rb": Language.RUBY,
    ".cpp": Language.CPP,
    ".cc": Language.CPP,
    ".cxx": Language.CPP,
    ".h": Language.CPP,
    ".hpp": Language.CPP,
    ".c": Language.C,
    ".cs": Language.CSHARP,
    ".swift": Language.SWIFT,
    ".kt": Language.KOTLIN,
    ".scala": Language.SCALA,
    ".php": Language.PHP,
    ".lua": Language.LUA,
    ".sh": Language.SHELL,
    ".bash": Language.SHELL,
    ".zsh": Language.SHELL,
}

# Files that are not "source" but still count as project content
_SKIP_FOR_LANGUAGE: frozenset[str] = frozenset(
    {
        ".md",
        ".txt",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".cfg",
        ".ini",
        ".lock",
    }
)


# ── Public API ──────────────────────────────────────────────────────────────


async def scan(
    repo_root: Path,
    exclude_patterns: list[str] | None = None,
) -> ProjectInfo:
    """Scan a repository and detect its characteristics."""
    exclude = exclude_patterns or list(DEFAULT_EXCLUDE_PATTERNS)

    # All filesystem work runs in the executor
    return await run_sync(_scan_sync, repo_root, exclude)


# ── Sync implementation (runs in executor) ──────────────────────────────────


def _scan_sync(repo_root: Path, exclude: list[str]) -> ProjectInfo:
    """Sync scan — all filesystem I/O happens here, off the event loop."""
    files = _collect_files(repo_root, exclude)
    dirs = {f.parent for f in files}

    languages = _detect_languages(files)
    framework = _detect_framework(repo_root, files)
    package_manager = _detect_package_manager(repo_root)
    test_framework = _detect_test_framework(repo_root, files)
    entry_points = _detect_entry_points(repo_root, files)

    return ProjectInfo(
        name=repo_root.name,
        root_path=repo_root,
        languages=languages,
        framework=framework,
        package_manager=package_manager,
        test_framework=test_framework,
        entry_points=entry_points,
        file_count=len(files),
        directory_count=len(dirs),
    )


# ── Private helpers ─────────────────────────────────────────────────────────


def _collect_files(root: Path, exclude: list[str]) -> list[Path]:
    """Walk the repo, skip excluded paths."""
    result: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if should_exclude(path, exclude):
            continue
        result.append(path)
    return result


def _detect_languages(files: list[Path]) -> list[Language]:
    """Rank languages by file-extension frequency."""
    counts: Counter[Language] = Counter()
    for f in files:
        ext = f.suffix.lower()
        if ext in _SKIP_FOR_LANGUAGE:
            continue
        lang = _EXT_TO_LANG.get(ext)
        if lang:
            counts[lang] += 1
    return [lang for lang, _ in counts.most_common()]


def _detect_framework(root: Path, files: list[Path]) -> Framework | None:
    """Detect the primary framework from config files and dependency lists."""
    file_names = {f.name for f in files}
    deps_text = _read_deps_text(root)

    if "manage.py" in file_names:
        return Framework.DJANGO
    if deps_text and "fastapi" in deps_text:
        return Framework.FASTAPI
    if deps_text and "flask" in deps_text:
        return Framework.FLASK

    pkg = root / "package.json"
    if pkg.exists():
        try:
            content = pkg.read_text(encoding="utf-8", errors="replace")
            if '"next"' in content:
                return Framework.NEXTJS
            if '"react"' in content:
                return Framework.REACT
            if '"vue"' in content:
                return Framework.VUE
            if '"angular"' in content or '"@angular/core"' in content:
                return Framework.ANGULAR
            if '"express"' in content:
                return Framework.EXPRESS
        except OSError:
            pass

    return None


def _detect_package_manager(root: Path) -> PackageManager | None:
    """Detect the package manager from lock files."""
    checks: list[tuple[str, PackageManager]] = [
        ("uv.lock", PackageManager.UV),
        ("poetry.lock", PackageManager.POETRY),
        ("Pipfile.lock", PackageManager.PIPENV),
        ("pnpm-lock.yaml", PackageManager.PNPM),
        ("yarn.lock", PackageManager.YARN),
        ("package-lock.json", PackageManager.NPM),
        ("Cargo.lock", PackageManager.CARGO),
        ("go.sum", PackageManager.GO),
        ("Gemfile.lock", PackageManager.BUNDLER),
    ]
    for filename, manager in checks:
        if (root / filename).exists():
            return manager

    if (root / "pyproject.toml").exists() or (root / "requirements.txt").exists():
        return PackageManager.PIP

    return None


def _detect_test_framework(root: Path, files: list[Path]) -> TestFramework | None:
    """Detect the test framework from config files and directories."""
    file_names = {f.name for f in files}

    if "conftest.py" in file_names or "pytest.ini" in file_names:
        return TestFramework.PYTEST
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        try:
            text = pyproject.read_text(encoding="utf-8", errors="replace")
            if "[tool.pytest" in text:
                return TestFramework.PYTEST
        except OSError:
            pass

    for f in files:
        if f.name.startswith("jest.config"):
            return TestFramework.JEST
        if f.name.startswith(".mocharc"):
            return TestFramework.MOCHA
        if f.name.startswith("karma.conf"):
            return TestFramework.KARMA
        if f.name in ("vitest.config.ts", "vitest.config.js"):
            return TestFramework.VITEST

    if (root / "Cargo.toml").exists():
        return TestFramework.CARGO_TEST

    for f in files:
        if f.name.endswith("_test.go"):
            return TestFramework.GO_TEST

    return None


def _detect_entry_points(root: Path, files: list[Path]) -> list[str]:
    """Detect likely entry points."""
    candidates = {
        "__main__.py",
        "main.py",
        "app.py",
        "cli.py",
        "index.js",
        "index.ts",
        "main.rs",
        "main.go",
        "main.rb",
    }
    found: list[str] = []
    for f in files:
        if f.name in candidates:
            try:
                found.append(str(f.relative_to(root)))
            except ValueError:
                found.append(f.name)
    return found


def _read_deps_text(root: Path) -> str:
    """Read dependency files as a single lowercase string for keyword search."""
    parts: list[str] = []
    for name in ("pyproject.toml", "requirements.txt", "setup.py", "setup.cfg"):
        path = root / name
        if path.exists():
            try:
                parts.append(path.read_text(encoding="utf-8", errors="replace").lower())
            except OSError:
                pass
    return "\n".join(parts)

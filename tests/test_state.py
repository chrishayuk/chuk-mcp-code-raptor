"""Test ServerState lifecycle."""

from __future__ import annotations

from pathlib import Path

import pytest

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.state import ServerState, get_state, initialize_state, set_state


class TestServerState:
    @pytest.mark.asyncio
    async def test_initialize(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        state = ServerState(config=config)
        assert not state.initialized

        await state.initialize()
        assert state.initialized
        assert state.project_info.name == tmp_path.name

    @pytest.mark.asyncio
    async def test_initialize_is_idempotent(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        state = ServerState(config=config)
        await state.initialize()
        await state.initialize()  # second call should be a no-op
        assert state.initialized

    def test_project_info_before_init_raises(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        state = ServerState(config=config)
        with pytest.raises(RuntimeError, match="not initialized"):
            _ = state.project_info


class TestModuleSingleton:
    @pytest.mark.asyncio
    async def test_initialize_state(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        state = await initialize_state(config)
        assert get_state() is state

    def test_set_state(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        state = ServerState(config=config)
        set_state(state)
        assert get_state() is state

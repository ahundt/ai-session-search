# SPDX-FileCopyrightText: 2026 Andrew Hundt
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import importlib.metadata
import subprocess
from pathlib import Path

import pytest

from scripts import verify_installed_distribution as verifier


def test_mcp_smoke_messages_follow_the_required_handshake_order() -> None:
    initialize, initialized, tools_list = verifier._mcp_smoke_messages()

    assert initialize == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "aise-install-verifier", "version": "1"},
        },
    }
    assert initialized == {
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
    }
    assert tools_list == {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {},
    }


def test_source_native_import_accepts_only_module_in_source_package(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    package = tmp_path / "ai_session_search"
    package.mkdir()
    module = package / "_native.abi3.so"
    module.touch()

    monkeypatch.setattr(
        verifier,
        "_run_command",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            args=[], returncode=0, stdout=f"{module}\n", stderr=""
        ),
    )

    assert verifier.verify_source_native_import(tmp_path, 2.0) == module


def test_source_native_import_rejects_module_outside_source_package(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    (tmp_path / "ai_session_search").mkdir()
    outside = tmp_path / "installed" / "_native.abi3.so"
    outside.parent.mkdir()
    outside.touch()
    monkeypatch.setattr(
        verifier,
        "_run_command",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            args=[], returncode=0, stdout=f"{outside}\n", stderr=""
        ),
    )

    with pytest.raises(verifier.InstallVerificationError, match="not imported from"):
        verifier.verify_source_native_import(tmp_path, 2.0)


def test_source_native_import_rejects_nonpositive_timeout(tmp_path: Path) -> None:
    with pytest.raises(verifier.InstallVerificationError, match="greater than zero"):
        verifier.verify_source_native_import(tmp_path, 0)


def test_console_owner_rejects_same_name_from_another_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    metadata = tmp_path / "ai_session_search-1.1.0.dist-info"
    metadata.mkdir()
    (metadata / "RECORD").write_text("bin/aise,,\n", encoding="utf-8")
    distribution = importlib.metadata.Distribution.at(metadata)
    installed = tmp_path / "bin" / "aise"
    installed.parent.mkdir()
    installed.touch()
    other = tmp_path / "aise"
    other.touch()
    isolated = tmp_path / "isolated" / "bin" / "aise"
    isolated.parent.mkdir(parents=True)
    isolated.touch()
    monkeypatch.setattr(verifier.sysconfig, "get_path", lambda _key: str(isolated.parent))
    verifier._verify_console_owner(installed.resolve(), distribution)
    verifier._verify_console_owner(isolated.resolve(), distribution)
    with pytest.raises(verifier.InstallVerificationError, match="does not belong"):
        verifier._verify_console_owner(other.resolve(), distribution)

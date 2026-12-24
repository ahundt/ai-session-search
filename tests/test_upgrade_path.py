# SPDX-FileCopyrightText: 2026 Andrew Hundt
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
import os
import shutil
import signal
import sys
from pathlib import Path

import pytest
from pytest import MonkeyPatch

from scripts import verify_upgrade_path
from scripts.verify_upgrade_path import problems_in_status


@pytest.mark.skipif(os.name == "nt", reason="the documented downgrade uses bash")
@pytest.mark.parametrize("obstacle", ["archive", "wal_archive", "directory", "move_failure", "none"])
def test_documented_downgrade_preserves_every_archive_byte(tmp_path: Path, obstacle: str) -> None:
    database = tmp_path / "index.db"
    originals = {path: path.name.encode() for path in verify_upgrade_path._index_files(database)}
    for path, content in originals.items():
        path.write_bytes(content)
    backup = database.with_name(database.name + ".from-1.1.0")
    sentinels = {}
    if obstacle in {"archive", "wal_archive"}:
        # Both the former flat archives and the directory recipe must remain untouched.
        path = backup if obstacle == "archive" else Path(str(database) + "-wal.from-1.1.0")
        path.write_bytes(b"retained history")
        sentinels[path] = path.read_bytes()
    if obstacle == "directory":
        backup.mkdir()
        path = backup / database.name
        path.write_bytes(b"retained history")
        sentinels[path] = path.read_bytes()
    commands = tmp_path / "bin"
    commands.mkdir()
    aise = commands / "aise"
    aise.write_text('#!/bin/sh\nprintf \'{"database":"%s"}\\n\' "$AI_SESSION_SEARCH_DATABASE"\n')
    aise.chmod(0o755)
    if obstacle == "move_failure":
        move = commands / "mv"
        move.write_text('#!/bin/sh\ncase "$1" in *-wal) exit 42;; esac\nexec /bin/mv "$@"\n')
        move.chmod(0o755)
    environment = verify_upgrade_path._environment(tmp_path / "home", commands)
    environment["AI_SESSION_SEARCH_DATABASE"] = str(database)
    result = verify_upgrade_path._move_index_as_documented(aise, environment, database)
    for path, content in sentinels.items():
        assert path.read_bytes() == content
    assert isinstance(result, dict) == (obstacle == "none"), result
    if isinstance(result, dict):
        assert result == {path: backup / path.name for path in originals}
    for path, content in originals.items():
        retained = backup / path.name
        assert (path.exists() and path.read_bytes() == content) or (retained.exists() and retained.read_bytes() == content)
    if obstacle in {"archive", "wal_archive", "directory"}:
        assert all(path.read_bytes() == content for path, content in originals.items())
    if obstacle == "move_failure":
        assert Path(str(database) + "-shm").read_bytes() == originals[Path(str(database) + "-shm")]


@pytest.mark.skipif(os.name == "nt", reason="historical upgrades require a disposable Windows profile")
def test_upgrade_command_terminates_and_waits_for_background_children(tmp_path: Path) -> None:
    stopped = tmp_path / "stopped"
    child = (
        "import signal,sys,time; from pathlib import Path; "
        "signal.signal(signal.SIGTERM, lambda *_: (Path(sys.argv[1]).write_text('stopped'), sys.exit(0))); "
        "print('ready', flush=True); time.sleep(30)"
    )
    parent = (
        "import subprocess,sys; "
        "p=subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2]], "
        "stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True); "
        "assert p.stdout.readline().strip() == 'ready'; print(p.pid)"
    )
    result = verify_upgrade_path._run(
        [sys.executable, "-c", parent, child, str(stopped)],
        verify_upgrade_path._environment(tmp_path, None),
    )
    assert result.returncode == 0, result.stderr
    pid = int(result.stdout.strip())
    try:
        assert stopped.read_text() == "stopped"
    finally:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


@pytest.mark.parametrize("stuck", [False, True])
def test_upgrade_root_cleanup_depends_on_child_shutdown(tmp_path: Path, monkeypatch: MonkeyPatch, stuck: bool) -> None:
    root = tmp_path / "upgrade"
    monkeypatch.setattr(verify_upgrade_path.tempfile, "mkdtemp", lambda **_: str(root))

    def fail(*_):
        error = verify_upgrade_path.BackgroundChildrenAlive if stuck else verify_upgrade_path.UpgradeCheckUnavailable
        raise error("test failure")

    monkeypatch.setattr(verify_upgrade_path, "_run", fail)
    monkeypatch.setattr(verify_upgrade_path, "check_populated_upgrade", lambda *_: [])
    try:
        with pytest.raises(verify_upgrade_path.UpgradeCheckUnavailable) as caught:
            verify_upgrade_path.check_upgrade("1.0.1", tmp_path / "aise")
        assert root.exists() == stuck
        if stuck:
            assert str(root) in str(caught.value)
    finally:
        if root.exists():
            shutil.rmtree(root)


def test_historical_environment_uses_compatible_vocabulary_and_fake_unix_roots(tmp_path: Path) -> None:
    environment = verify_upgrade_path._environment(tmp_path, None)
    assert Path(environment["AI_SESSION_SEARCH_CONFIG"]).read_text() == "[index]\n"
    assert environment["HOME"] == str(tmp_path)
    assert not (verify_upgrade_path.HARNESS_ENVIRONMENT & environment.keys())


def _status(*entries: dict[str, object]) -> str:
    return json.dumps({"integrations": list(entries)})


SKILL = {
    "component": "skill",
    "client": "app",
    "path": "~/.ai-session-search/skills/ai-session-search",
    "state": "configured",
    "current": True,
}


def test_upgrade_status_accepts_current_integrations_and_skips_aliases() -> None:
    status = _status(
        SKILL,
        {"component": "skill_discovery_link", "client": "app", "path": "~/.claude/skills/ai-session-search",
         "state": "linked -> ~/.ai-session-search/skills/ai-session-search", "current": True},
        {"component": "executable_alias", "client": None, "path": "/build/aisearch", "state": "missing",
         "current": False},
    )

    assert problems_in_status(status) == []


def test_upgrade_status_reports_anything_left_for_the_user_to_fix() -> None:
    # 1.0.0rc1's instruction blocks read "outdated" after upgrading until the refresh learned the
    # text rc1 wrote; every such entry would have needed `aise integrations install`.
    status = _status(
        {"component": "instructions", "client": "claude", "path": "~/.claude/CLAUDE.md", "state": "outdated",
         "current": False},
        {**SKILL, "state": "outdated, untouched", "current": False},
        {"component": "mcp", "client": "codex", "path": "~/.codex/config.toml", "state": "configured", "current": True},
    )

    assert problems_in_status(status) == [
        "claude ~/.claude/CLAUDE.md: outdated",
        "app ~/.ai-session-search/skills/ai-session-search: outdated, untouched",
    ]


def test_upgrade_status_fails_closed_when_it_finds_no_installed_skill() -> None:
    # An earlier release that installed nothing, or a report that changed shape, must not pass.
    assert problems_in_status(_status()) == [
        "integrations status reported no installed ai-session-search skill to check"
    ]
    assert problems_in_status("configured")[0].startswith("integrations status printed no readable JSON")


def test_an_earlier_release_is_asked_only_for_the_harnesses_it_supports() -> None:
    # 1.0.0rc1 predates pi and prime-agent and rejected the whole install when asked for them.
    rc1_help = "[possible values: all, claude, codex, gemini, antigravity, cursor, windsurf, vscode, zed, opencode]"

    assert verify_upgrade_path.supported_clients(rc1_help) == ["claude", "codex", "gemini", "antigravity", "opencode"]
    assert verify_upgrade_path.supported_clients("no list here") == []


def test_upgrade_check_fails_when_it_cannot_learn_what_to_upgrade_from(monkeypatch: MonkeyPatch) -> None:
    # Without --from the check upgrades from every PyPI release since the floor. When that fails,
    # reporting success would be an upgrade check that checked nothing.
    def unreachable() -> dict[str, object]:
        raise OSError("network is unreachable")

    monkeypatch.setattr(verify_upgrade_path, "_published", unreachable)

    # _versions_to_check rather than main(): main() returns 2 on Windows before reaching this, so
    # asserting its exit code there would pass without testing anything.
    assert verify_upgrade_path._versions_to_check(None, "1.0.0rc2") is None


def test_since_checks_every_published_release_from_the_floor(monkeypatch: MonkeyPatch) -> None:
    # A key or file any of these releases wrote must keep working, not only the latest one's.
    published: dict[str, object] = {"releases": {"1.0.0rc1": [], "1.0.0rc10": [], "1.0.0rc2": [], "1.0.0rc3": [], "junk": []}}
    monkeypatch.setattr(verify_upgrade_path, "_published", lambda: published)

    assert verify_upgrade_path.published_versions_since("1.0.0rc2") == ["1.0.0rc2", "1.0.0rc3", "1.0.0rc10"]


def test_upgrade_check_refuses_to_touch_a_real_windows_profile(monkeypatch: MonkeyPatch) -> None:
    # aise finds the Windows home folder through the known-folder API, which HOME and USERPROFILE
    # cannot redirect, so running the earlier release there would install into the real profile.
    monkeypatch.setattr(verify_upgrade_path.os, "name", "nt")

    assert verify_upgrade_path.main(["--executable", "aise", "--from", "1.0.0rc3"]) == 2


def test_a_release_that_cannot_be_downloaded_is_not_reported_as_an_upgrade_failure(
    monkeypatch: MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A PyPI timeout was reported as "upgrading from 1.0.0rc2 needs a manual step".
    def unreachable(previous: str, executable: object) -> list[str]:
        raise verify_upgrade_path.UpgradeCheckUnavailable(f"{previous} could not install: timed out")

    monkeypatch.setattr(verify_upgrade_path, "check_upgrade", unreachable)

    # _check_all rather than main(): main() refuses to run at all on Windows, before this code.
    assert verify_upgrade_path._check_all(["1.0.0rc2"], Path("aise")) == 2
    error = capsys.readouterr().err
    assert "not an upgrade failure" in error and "needs a manual step" not in error


def test_archive_fixture_checks_shrink_rewrite_edits_and_injected_rows() -> None:
    import sqlite3

    with sqlite3.connect(":memory:") as database:
        database.executescript("create table messages(content text); create table file_edits(new_content text);")
        database.executemany("insert into messages values (?)", [("alpha",), ("beta",), ("<turn_aborted>archive",)])
        database.execute("insert into file_edits values ('saved file')")
        assert verify_upgrade_path.archive_evidence(database) == {
            "shrink": True, "rewrite": True, "file_edits": True, "injected_rows": True,
        }


@pytest.mark.parametrize("mutation", [
    "update messages set input_origin='queued' where id=(select min(id) from messages)",
    "update messages set seq=seq+10 where id=(select min(id) from messages)",
    "update messages set content='different' where id=(select min(id) from messages)",
    "update file_edits set new_content='different'",
    "update file_edits set seq=seq+10",
    "update transcripts set transcript_text='different'",
])
def test_populated_comparison_detects_content_order_edits_text_and_provenance(
    tmp_path: Path, mutation: str,
) -> None:
    import sqlite3

    database = tmp_path / "index.db"
    fixture = verify_upgrade_path.UPGRADE_FIXTURES / "v1_0_0_populated.sql"
    with sqlite3.connect(database) as connection:
        connection.executescript(fixture.read_text())
        connection.executescript("alter table messages add column input_origin text; "
                                 "alter table messages add column input_delivery_state text;")
    expected = verify_upgrade_path.populated_index_snapshot(database)
    with sqlite3.connect(database) as connection:
        connection.execute(mutation)
    assert verify_upgrade_path.populated_index_snapshot(database) != expected


def test_populated_sources_include_queue_removal_replay_and_repeated_text(tmp_path: Path) -> None:
    verify_upgrade_path.write_upgrade_sources(tmp_path)
    records = [json.loads(line) for line in (tmp_path / "claude/queue.jsonl").read_text().splitlines()]
    enqueues = [r["content"] for r in records if r.get("operation") == "enqueue"]
    assert len(enqueues) > len(set(enqueues))
    assert any(r.get("operation") == "remove" for r in records)
    assert len([r for r in records if r.get("uuid") == "repeated-delivery"]) == 2


def test_populated_comparison_counts_duplicate_messages_outside_seed_sessions(tmp_path: Path) -> None:
    import sqlite3

    database = tmp_path / "index.db"
    with sqlite3.connect(database) as connection:
        connection.executescript((verify_upgrade_path.UPGRADE_FIXTURES / "v1_0_0_populated.sql").read_text())
        connection.executescript("alter table messages add column input_origin text; "
                                "alter table messages add column input_delivery_state text;")
        connection.execute("insert into messages(session_id,provider,seq,role,kind,content) "
                           "values ('claude:additional','claude',0,'user','harness_notice','<task-notification>synthetic</task-notification>')")
    expected = verify_upgrade_path.populated_index_snapshot(database)
    with sqlite3.connect(database) as connection:
        connection.execute("insert into messages(session_id,provider,seq,role,kind,content) "
                           "select session_id,provider,seq,role,kind,content from messages where session_id='claude:additional'")
    observed = verify_upgrade_path.populated_index_snapshot(database)
    assert observed["messages"] != expected["messages"]


def test_historical_install_uses_verifier_python_for_both_homes(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    commands: list[list[str]] = []

    def populated(command: list[str], executable: Path) -> list[str]:
        commands.append(command)
        return []

    def stop_after_help(command: list[str], environment: dict[str, str]) -> None:
        commands.append(command)
        raise verify_upgrade_path.UpgradeCheckUnavailable("stop after help")

    monkeypatch.setattr(verify_upgrade_path, "check_populated_upgrade", populated)
    monkeypatch.setattr(verify_upgrade_path, "_run", stop_after_help)
    with pytest.raises(verify_upgrade_path.UpgradeCheckUnavailable, match="stop after help"):
        verify_upgrade_path.check_upgrade("1.0.0rc1", tmp_path / "aise")
    expected = ["uvx", "--quiet", "--python", sys.executable, "--from", "ai-session-search==1.0.0rc1", "aise"]
    assert commands == [expected, [*expected, "integrations", "install", "--help"]]

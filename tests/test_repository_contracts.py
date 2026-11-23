# SPDX-FileCopyrightText: 2026 Andrew Hundt
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import fnmatch
import hashlib
import re
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# The provider set every public surface has to agree on. PROVIDER_COUNT_WORD is the spelling the
# README uses in prose; adding a provider changes it, which is what forces the README edit.
PROVIDER_IDS = (
    "claude",
    "claude-desktop",
    "codex",
    "cursor",
    "antigravity",
    "pi",
    "prime-agent",
    "aistudio",
    "gemini-cli",
)
PROVIDER_COUNT_WORD = "nine"
# Reader-facing names, which are friendlier than Provider::display_name; "Codex" alone so the
# README stays free to write "ChatGPT Codex" or "Codex CLI".
README_PROVIDER_NAMES = (
    "Claude Code",
    "Claude Desktop",
    "Codex",
    "Cursor",
    "Antigravity",
    "Pi",
    "Prime Agent",
    "Google AI Studio",
    "Gemini CLI",
)


def test_python_metadata_and_maturin_require_cp312_abi3_through_314() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    classifiers = project["project"]["classifiers"]
    assert project["project"]["requires-python"] == ">=3.12"
    assert "Programming Language :: Python :: 3.12" in classifiers
    assert "Programming Language :: Python :: 3.13" in classifiers
    assert "Programming Language :: Python :: 3.14" in classifiers
    assert project["tool"]["maturin"]["features"] == ["extension-module", "abi3"]


def test_ci_runtime_matrix_covers_supported_python_versions() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "python-version: ['3.12', '3.13', '3.14']" in workflow
    assert "uv run maturin build --release --locked" in workflow


def test_local_ci_is_locked_isolated_and_matches_blocking_quality_gates() -> None:
    script = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")
    for required in [
        "uv lock --check",
        "uv sync --locked --all-extras",
        "AI_SESSION_SEARCH_CONFIG",
        "AI_SESSION_SEARCH_CACHE_DIR",
        "uv run ruff check .",
        "uv run mypy ai_session_search tests",
        "mypy.stubtest ai_session_search --concise --ignore-disjoint-bases",
        "cargo test --workspace --all-targets --all-features --locked",
        "cargo build --release --locked --bin aise",
        "uv run --no-project python scripts/render_message_search_docs.py --check --aise",
        "--summary-items",
        "truncated_evidence",
        "next_offset",
        "verify_python_install_methods.py",
        "--source-native-import",
    ]:
        assert required in script
    assert "hatchling" not in script.lower()
    assert "uv.lock is NOT committed" not in script
    assert "non-blocking" not in script.lower()
    assert 'reject_retired_release_schema "evidence_truncation"' in script
    assert 'reject_retired_release_schema "row_truncated"' in script
    assert 'export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$SCRIPT_DIR/target}"' in script
    assert 'export CARGO_INCREMENTAL="${CARGO_INCREMENTAL:-0}"' in script
    assert "[providers.aistudio]" in script
    assert "[providers.ai-studio]" not in script

    install_verifier = (ROOT / "scripts/verify_python_install_methods.py").read_text(encoding="utf-8")
    assert 'environment["UV_CACHE_DIR"] =' not in install_verifier
    assert 'environment["CARGO_TARGET_DIR"] =' not in install_verifier
    distribution_verifier = (ROOT / "scripts/verify_installed_distribution.py").read_text(encoding="utf-8")
    for namespace in ('("config",)', '("integrations",)', '("mcp",)', '("package",)'):
        assert namespace in distribution_verifier
    assert '("mcp",): {"serve"}' in distribution_verifier
    for tool_name in (
        "search_sessions",
        "get_session",
        "list_sessions",
        "get_resume_command",
        "search_messages",
        "get_index_status",
        "query_session_index",
    ):
        assert f'    "{tool_name}",' in distribution_verifier


def test_local_ci_builds_the_same_dependency_license_inventories_as_hosted_ci() -> None:
    script = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert 'local environment="$STATE_ROOT/licenses-env"' in script
    assert script.count('UV_PROJECT_ENVIRONMENT="$environment"') == 2
    assert "uv sync --locked --no-dev" in script
    assert "uv run --no-sync python scripts/python_license_inventory.py" in script
    assert "cargo deny list" in script
    assert "cargo deny list > rust-dependency-licenses.txt" in workflow
    assert "if-no-files-found: error" in workflow


def test_local_ci_checks_workflow_pins_and_reports_skipped_tools() -> None:
    script = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")

    assert "SKIPPED_COUNT=0" in script
    assert "Skipped: %s" in script
    assert "require_workflow_pin cargo-deny CARGO_DENY_VERSION" in script
    assert "require_workflow_pin actionlint ACTIONLINT_VERSION" in script
    assert "actionlint/cmd/actionlint@latest" not in script
    assert 'zizmor --offline .github' in script
    assert 'zizmor --offline .\n' not in script


def test_every_rust_toolchain_step_names_the_toolchain_it_installs() -> None:
    """`dtolnay/rust-toolchain` takes its default toolchain from the branch the pinned commit sits
    on, so a SHA-pinned step that omits the input is silently coupled to that branch.

    Upstream's README requires a SHA "within the history of the master branch", because "Any commit
    that is not within the history of master will eventually get garbage-collected and your
    workflows will fail" -- and master's `action.yml` declares `toolchain` as `required: true` with
    no default, while the `stable`, `nightly`, and `beta` branches each supply their own. A step
    pinned to master history and relying on the default therefore fails at run time with
    "'toolchain' is a required input", which is a hosted-only failure this checks for locally.
    """
    uses = re.compile(r"^(\s*)- uses: dtolnay/rust-toolchain@")
    offenders = []
    for workflow in sorted((ROOT / ".github/workflows").glob("*.yml")):
        lines = workflow.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            found = uses.match(line)
            if not found:
                continue
            indent = len(found.group(1))
            step = []
            for following in lines[index + 1 :]:
                if following.strip() and len(following) - len(following.lstrip()) <= indent:
                    break
                step.append(following)
            if not any(entry.strip().startswith("toolchain:") for entry in step):
                offenders.append(f"{workflow.name}:{index + 1}")
    assert not offenders, (
        "these dtolnay/rust-toolchain steps install whichever toolchain the pinned commit's branch "
        f"defaults to, and fail outright when it is pinned to master history: {offenders}"
    )


# Sentences that were true only while every version on the registries was a release candidate.
# Each is a flat assertion about the registries rather than a scoped "while only candidates are
# published", which is why `releasing-design-decisions.md` is not among them: its
# sentence carries that scope and stays true.
_CLAIMS_RETIRED_AT_THE_FIRST_STABLE_RELEASE = {
    "README.md": "No stable version is published yet",
    "docs/development/installation.md": "carries only release candidates",
}


def test_the_documentation_does_not_claim_that_no_stable_release_exists() -> None:
    """`RELEASING.md` records that the documented `cargo install ... --version '^1.0.0-rc'`
    survives the 1.0.0 release unedited, verified against `clap`, whose `^4.0.0-rc` requirement
    resolves to a `4.x` stable. The prose around that command did not survive it.

    Nothing else would report this. The identity table in RELEASING.md names eight version
    declarations and `verify_release_metadata` enforces every one, but the README paragraph is not
    a version declaration -- it is a claim about what the registries hold, and the release that
    made it false is the release that published it.

    This is a one-way ratchet, which an earlier form of this test was not. It asserted
    ``present == still_a_candidate`` against the phase suffix in `pyproject.toml`, reading "this
    tree declares a candidate" as "no stable version has ever been published". Those agree exactly
    once. Declaring the next candidate after 1.0.0 ships makes the first true and the second false,
    and the assertion would then demand that `README.md` restore a sentence that 1.0.0 had already
    falsified. A published stable release is not undone by the version a working tree declares
    next, so neither claim may return.

    `test_readme_pre_release_disclosure_matches_the_declared_version` was that earlier form, kept
    as a second copy of this check against the same README sentence, and it is deleted rather than
    repaired: it read the same `pyproject.toml` phase suffix and demanded the sentence back on the
    first candidate after 1.0.0, so the two gates became jointly unsatisfiable the moment one of
    them was corrected.
    """
    for relative, claim in _CLAIMS_RETIRED_AT_THE_FIRST_STABLE_RELEASE.items():
        assert claim not in (ROOT / relative).read_text(encoding="utf-8"), (
            f"{relative} says {claim!r}, which stopped being true when the first stable version "
            "was published. Describe what the registries hold now; the `--version '^1.0.0-rc'` "
            "command itself stays, because that range also matches every later stable."
        )


def test_the_release_check_runs_the_cargo_command_the_readme_gives() -> None:
    """The post-publish check is the only gate that can catch a broken registry install.

    `cargo add` and `cargo install` resolve by different rules, so a check that substitutes the
    easier verb reports success against a registry where the documented command fails. That is
    what happened. RELEASING.md checked `cargo add`; the `rust-install` CI job exercises only
    `--path` and `--git`, which resolve no registry version at all, and the crate is unpublished
    while that job runs. A bare `cargo install ai-session-search --locked` therefore shipped on
    the README while crates.io held nothing but release candidates and the command could only
    fail with "could not find `ai-session-search` in registry `crates-io` with version `*`".

    Assert that the two are the same command rather than that each exists. Either one is
    defensible alone; the defect is the pair disagreeing.
    """
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    releasing = (ROOT / "RELEASING.md").read_text(encoding="utf-8")

    documented = re.search(r"^cargo install ai-session-search[^\n&]*", readme, re.MULTILINE)
    assert documented, "README no longer gives a cargo install command"
    command = documented.group(0).strip()

    # Read the required-results table, which is the only place using this row shape. The
    # measured block under it records what each command did while every published version was a
    # candidate -- the bare `cargo install` failure included -- so parsing that block instead
    # would reject the command a stable release documents on the strength of its own history.
    required = dict(
        re.findall(r"^\| `(cargo install [^`]+)` \| ([^|]+) \|$", releasing, re.MULTILINE)
    )
    assert command in required, (
        f"RELEASING.md's install-check table never runs the README's {command!r}, so a registry "
        f"install can fail for users while the release check reports success. It runs {sorted(required)}"
    )
    assert "installs" in required[command], (
        f"RELEASING.md asks only that the README's {command!r} {required[command].strip()!r}. "
        "Resolving a version is not installing it, which is the distinction `cargo add` hides."
    )


def test_local_gate_guidance_names_the_required_commands_that_remain_ci_owned() -> None:
    guidance = (ROOT / "AGENTS.md").read_text(encoding="utf-8")

    assert "runs every command the required jobs run on a push" not in guidance
    assert "MSRV" in guidance
    assert "registry, path, and Git install pathways" in guidance


def test_local_ci_quarantines_stale_native_modules_and_restores_them() -> None:
    script = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")

    for required in (
        "quarantine_source_native_modules",
        "build_current_python_extension",
        "restore_source_native_modules",
        "FRESH_NATIVE_ARTIFACTS",
        "ORIGINAL_NATIVE_MANIFEST",
        "LOCAL_CI_LOCK",
        "uv run maturin develop --uv",
        "trap cleanup_local_ci EXIT",
    ):
        assert required in script
    assert script.index("quarantine_source_native_modules ||") < script.index('step "Sync locked Python development environment"')
    assert script.index('step "Build current ABI3 Python extension"') < script.index('step "Native runtime/stub parity"')
    assert 'rm -f -- "$NATIVE_MODULE_DIR"/_native*' not in script
    assert 'if [ "$CURRENT_PYTHON_EXTENSION_READY" != true ]' in script
    assert 'cksum <"$artifact"' in script
    assert "another local CI run owns" in script
    assert "restored native module failed checksum verification" in script
    assert "unhandled native-module recovery artifacts remain" in script


def test_demo_uses_current_identity_and_never_offers_fixture_deletion() -> None:
    demo = (ROOT / "tests/test_demo.py").read_text(encoding="utf-8")
    assert "/ar:claude-session-tools" not in demo
    assert "/ar:ai-session-tools" not in demo
    assert "github.com/ahundt/autorun" not in demo
    assert "$ai-session-search" in demo
    assert "installed by aise integrations install" in demo
    assert "uv pip install git+" not in demo
    assert 'parser.add_argument("--cleanup"' not in demo
    assert "cleanup_synthetic_data" not in demo
    assert '"--renderer", "fontdue"' not in demo


# The one place a build machine's home directory is allowed to appear, because the string is the
# input under test: these fixtures feed the sanitizer the exact `path+file://` shape a CI-built
# wheel carries, and the assertion is that the sanitizer rewrites it.
_BUILD_PATH_FIXTURES = frozenset({"tests/test_release_artifacts.py"})


def test_no_tracked_file_names_the_home_directory_it_was_written_on() -> None:
    """A tracked file may name a home directory as `~` or a placeholder user, never a real one.

    `sanitize_sboms.py` strips `path+file://<checkout>` out of wheel SBOMs so a published artifact
    cannot say which machine built it. The repository is published too, so the same rule holds
    here, and nothing enforced it: the measured-evidence table in the MCP client-limits document
    wrote out the maintainer's own absolute `.local/bin/aise` path while every other document
    wrote that same path as `~/.local/bin/aise`.

    The check is against the home directory of whoever runs it, so it protects each contributor's
    own path rather than one hard-coded name. Synthetic users (`/Users/x`, `/home/alice`) are
    untouched by construction: they are nobody's home.
    """
    home = str(Path.home())
    found = subprocess.run(
        [
            "git",
            "grep",
            "-I",
            "--fixed-strings",
            "--line-number",
            home,
            "--",
            ".",
            *(f":!{name}" for name in _BUILD_PATH_FIXTURES),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    # git grep exits 1 for no match and 0 for a match; anything else is the search itself failing,
    # which would otherwise read as a clean repository.
    assert found.returncode in (0, 1), f"git grep failed: {found.stderr}"
    offenders = [":".join(hit.split(":", 2)[:2]) for hit in found.stdout.splitlines()]
    # git grep reads a symlink's destination rather than the link, so the stored target gets its
    # own check: an absolute target would carry the home directory it was created in.
    tracked = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    offenders += [
        name
        for name in filter(None, tracked.split("\0"))
        if (ROOT / name).is_symlink() and home in str((ROOT / name).readlink())
    ]
    assert not offenders, f"tracked content names the home directory {home}: {offenders}"


# Text clap renders itself, in clap's own quoting. A negative assertion about one of these spelled
# with different quote characters cannot match, so it passes while the behavior it forbids happens.
_CLAP_RENDERED_PHRASES = (
    "error: unexpected argument '{arg}' found",
    "tip: a similar argument exists: '{arg}'",
    "tip: a similar subcommand exists: '{arg}'",
    "tip: to pass '{arg}' as a value, use '-- {arg}'",
)
# The three quote characters clap and this codebase actually emit; curly quotes appear in prose,
# never in rendered CLI output, so including them would only trip the ambiguous-character lint.
_QUOTE_CHARACTERS = "`'\""
# `"..."` with escapes, and `r"..."` / `r#"..."#` raw strings, which take no escapes. Both forms
# appear in this codebase, and a check that reads only the first would miss the same defect written
# the other way.
_RUST_STRING = re.compile(
    r"""r(?P<hashes>\#*)"(?P<raw>.*?)"(?P=hashes)|"(?P<plain>(?:[^"\\]|\\.)*)\"""",
    re.DOTALL,
)
_NEGATIVE_CONTAINS = re.compile(r"!\s*[A-Za-z_][\w.()\[\]&*]*\s*\.contains\(\s*&?(?:format!\(\s*)?")


_FORMAT_PLACEHOLDER = re.compile(r"\{[^{}]*\}")


def _placeholder_insensitive(text: str) -> str:
    """Normalize placeholder names but keep quote characters, so quoting still decides a match."""
    return _FORMAT_PLACEHOLDER.sub("\x00", text)


def _quote_and_placeholder_insensitive(text: str) -> str:
    without_quotes = "".join(character for character in text if character not in _QUOTE_CHARACTERS)
    return _FORMAT_PLACEHOLDER.sub("\x00", without_quotes)


def test_no_negative_assertion_names_clap_output_in_the_wrong_quotes() -> None:
    """A negative assertion about clap's own output has to be spelled the way clap renders it.

    `cli.rs` asserted the renamed-flag error does not fall through to clap's pass-as-value tip,
    written as ``use `-- {stale}` `` in backticks. clap renders `use '-- --regex'` in single quotes,
    so the assertion could never match, never fail, and the tip was printed next to the correct
    suggestion for four of the five renamed flags until it was found by reading the real output.

    Scope, deliberately narrow: this decides the case where the assertion keeps clap's placeholder,
    spelled with its own name — `{stale}` against clap's `{arg}` — which is the form the defect took
    and the form that can be decided without guessing. An assertion that spells the value outright,
    `exists: `--role`` against `exists: '--role'`, normalizes to the same text as the correctly
    quoted version, so flagging it would flag the correct spelling too. A wider version of this check
    was written, measured against both, and reverted for exactly that false positive.
    """
    rendered = {
        _quote_and_placeholder_insensitive(phrase): phrase for phrase in _CLAP_RENDERED_PHRASES
    }
    sources = subprocess.run(
        ["git", "ls-files", "-z", "*.rs"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    offenders: list[str] = []
    for name in filter(None, sources.split("\0")):
        text = (ROOT / name).read_text(encoding="utf-8", errors="replace")
        for call in _NEGATIVE_CONTAINS.finditer(text):
            literal = _RUST_STRING.match(text, call.end())
            if literal is None:
                continue
            raw = literal.group("raw")
            needle = raw if raw is not None else literal.group("plain")
            if not any(quote in needle for quote in _QUOTE_CHARACTERS):
                continue
            # Already spelled clap's way. The comparison normalizes placeholder names but keeps
            # quote characters, because an assertion naming its own placeholder — `{stale}` where
            # clap writes `{arg}` — is correct as long as the quotes around it match, and requiring
            # the names to match too reported the correctly quoted spelling as a defect.
            correct = _placeholder_insensitive(needle)
            if any(correct in _placeholder_insensitive(phrase) for phrase in _CLAP_RENDERED_PHRASES):
                continue
            loose = _quote_and_placeholder_insensitive(needle)
            shadowed = [phrase for key, phrase in rendered.items() if loose and loose in key]
            if shadowed:
                line = text[: call.start()].count("\n") + 1
                offenders.append(f"{name}:{line} asserts {needle!r}, clap renders {shadowed[0]!r}")
    assert not offenders, "negative assertions that cannot fail: " + "; ".join(offenders)


def test_every_actions_definition_lives_where_the_local_workflow_scan_looks() -> None:
    """The local and hosted workflow-security scans have to audit the same files.

    Hosted CI runs `zizmor --offline .`; the local gate runs `zizmor --offline .github`, bounded
    that way so a repository-local worktree under `.worktrees/` is not audited as part of this
    checkout. The two agree only while every file zizmor audits sits under `.github`. Workflows are
    there by GitHub's own rule, but a composite action is a plain `action.yml` that can live in any
    directory, and one added outside `.github` would be scanned hosted and skipped locally — the
    exact divergence the gate exists to prevent, and one that would surface as a surprise CI
    failure rather than a local one.
    """
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "action.yml", "action.yaml", "*/action.yml", "*/action.yaml"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    stray = [
        name for name in filter(None, tracked.split("\0")) if not name.startswith(".github/")
    ]
    assert not stray, (
        "these Actions definitions are audited by the hosted `zizmor --offline .` and skipped by "
        f"the local `zizmor --offline .github`: {stray}"
    )


def test_a_repository_local_worktree_leaves_the_release_status_check_clean() -> None:
    """RELEASING.md requires `git status --short` to be clean before tagging, so a second checkout
    placed under `.worktrees/` has to be ignored.

    Tooling creates repository-local worktrees at `.worktrees/<name>`. One sitting there untracked
    reported `?? .worktrees/` at a release tip and blocked that precondition, while shipping
    nothing: the crate, wheel, and sdist built at the time carried no entry from that path.
    `run_ci_local.sh` separately bounds its workflow scan to `.github` so the same directory cannot
    be audited as part of this checkout.
    """
    ignored = subprocess.run(
        ["git", "check-ignore", "--quiet", ".worktrees/example-branch/Cargo.toml"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    # check-ignore exits 0 when the path is ignored, 1 when it is not, and 128 on a usage error.
    assert ignored.returncode == 0, (
        "a worktree under .worktrees/ would show in `git status --short` and block tagging: "
        f"check-ignore exited {ignored.returncode} {ignored.stderr}"
    )

    status = subprocess.run(
        ["git", "status", "--short", "--untracked-files=all", "--", ".worktrees"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert not status.strip(), f"`.worktrees` still reaches git status: {status!r}"


def test_packaged_skill_tree_matches_repository_skill_tree_and_is_forced_to_lf() -> None:
    """Both copies of the bundled skill must hold the same files with the same bytes.

    ``include_str!`` resolves relative to its own source file, so the crate embeds
    ``rust/ai-session-search-core/skills/`` while a human edits the repo-root
    ``skills/``. Nothing in the build compares them: an edit to one alone compiles,
    passes every Rust test, and ships a binary whose embedded policy differs from the
    reviewed file.

    This walks the package tree rather than naming individual files. Message
    classification ships as a side file inside the one ``ai-session-search`` package:
    the Agent Skills specification permits any additional files beside ``SKILL.md``,
    and it requires ``name`` to equal the directory name, so a second package would
    have to claim the generic top-level name ``corrections`` in every flat skill root.
    """

    def tree(root: Path) -> dict[str, bytes]:
        return {
            path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*"))
            if path.is_file()
        }

    package = "ai-session-search"
    repository_files = tree(ROOT / "skills" / package)
    packaged_files = tree(ROOT / "rust/ai-session-search-core/skills" / package)
    assert repository_files.keys() == packaged_files.keys(), (
        f"the two {package} copies hold different files; "
        f"only in repo root: {sorted(repository_files.keys() - packaged_files.keys())}; "
        f"only in crate: {sorted(packaged_files.keys() - repository_files.keys())}"
    )
    differing = [name for name, data in repository_files.items() if packaged_files[name] != data]
    assert not differing, f"these files differ between the two {package} copies: {differing}"

    assert repository_files.keys() == {
        "SKILL.md",
        "aise-capability.toml",
        "references/message-classification.md",
        "references/recover-prior-work-with-evidence.md",
        "references/search-costs-and-receipts.md",
    }, f"unexpected shipped skill files: {sorted(repository_files)}"

    # One shipped package. A second directory here becomes a second top-level skill in every
    # harness skill root, and its description loads at startup whether or not it is ever used.
    assert [path.name for path in sorted((ROOT / "skills").iterdir()) if path.is_dir()] == [package]
    assert not (ROOT / "skills/corrections").exists()
    assert not (ROOT / "rust/ai-session-search-core/skills/corrections").exists()
    delegated_research = ROOT / "skills/ai-session-search/references/recover-prior-work-with-evidence.md"
    assert delegated_research.is_file()
    assert "bounded evidence packet" in delegated_research.read_text(encoding="utf-8")

    manifest = (ROOT / "rust/ai-session-search-core/Cargo.toml").read_text(encoding="utf-8")
    assert '"skills/**"' in manifest

    # Directory globs rather than one line per file: a per-file list silently stops covering
    # the next file added, and CRLF in a policy would change its digest on Windows checkouts.
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    for glob in (
        "skills/** text eol=lf",
        "rust/ai-session-search-core/skills/** text eol=lf",
    ):
        assert glob in attributes, f"missing .gitattributes rule: {glob}"


def test_skill_package_documentation_matches_the_one_shipped_package() -> None:
    """Maintainer and installer docs must not restore the retired sibling package."""
    documented = "\n".join(
        (ROOT / path).read_text(encoding="utf-8")
        for path in (
            "docs/development/configuration.md",
            "docs/development/installation.md",
            "docs/development/maintainer-requirements-and-design-decisions.md",
            "docs/development/maintainer-contracts-for-install-and-config.md",
        )
    )
    for retired_claim in (
        "two sibling skill packages",
        "canonical end-user packages `ai-session-search` and `corrections`",
        "must end in `ai-session-search` or `corrections`",
        "Automatic packages live under",
    ):
        assert retired_claim not in documented


def test_internal_maintainer_skill_is_project_scoped_and_not_packaged() -> None:
    """Developer guidance has one repo-owned copy and never enters user installs."""
    internal = ROOT / ".agents/skills/maintain-ai-session-search"
    claude_link = ROOT / ".claude/skills/maintain-ai-session-search"
    skill = internal / "SKILL.md"
    requirements = ROOT / "docs/development/maintainer-requirements-and-design-decisions.md"

    assert skill.is_file()
    skill_text = skill.read_text(encoding="utf-8")
    assert "repository-internal developer guidance" in skill_text
    assert "not an end-user skill shipped by aise" in skill_text
    assert "maintainer-requirements-and-design-decisions.md" in skill_text
    assert "`REQ037-explore-before-change`" in skill_text
    assert "`REQ038-map-semantic-ownership`" in skill_text
    assert "`REQ039-reuse-or-improve-architecture`" in skill_text
    assert "`REQ040-eliminate-semantic-duplication`" in skill_text
    assert "`REQ041-optimize-multi-objective-outcomes`" in skill_text
    assert "`REQ010-protect-complexity-bounds`" in skill_text
    assert "`REQ027-use-tdd`" in skill_text
    assert "`REQ042-plan-fine-grained-work`" in skill_text
    assert "`REQ001-preserve-user-data`" in skill_text
    assert "`REQ003-preserve-surface-semantics`" in skill_text
    assert "`REQ023-accept-capability-parameters`" in skill_text
    assert "`REQ036-preserve-existing-strengths`" in skill_text
    assert re.search(r"REQ\d{3}(?!-)", skill_text) is None
    assert "exact user wording" not in skill_text
    assert "numbered quote" not in skill_text
    catalog_text = skill_text.split("## Prioritized requirement catalog", 1)[1].split(
        "## Execution sequence", 1
    )[0]
    skill_requirement_ids = re.findall(r"`(REQ\d{3}-[a-z0-9-]+)`", catalog_text)

    assert claude_link.is_symlink()
    assert claude_link.resolve(strict=True) == internal.resolve(strict=True)

    requirements_text = requirements.read_text(encoding="utf-8")
    assert "## P0 — discovery, architecture, correctness, and data safety" in requirements_text
    assert "### REQ037-explore-before-change" in requirements_text
    assert "### REQ041-optimize-multi-objective-outcomes" in requirements_text
    assert "### REQ010-protect-complexity-bounds" in requirements_text
    assert "### REQ042-plan-fine-grained-work" in requirements_text
    assert "### REQ003-preserve-surface-semantics" in requirements_text
    assert "### REQ023-accept-capability-parameters" in requirements_text
    assert "## Verification map" in requirements_text
    assert "~/.gemini/config/mcp_config.json" in requirements_text
    assert "Current measured installation evidence" not in requirements_text
    assert "Cumulative user requirements" not in requirements_text
    assert re.search(r"(?m)^\d+\. > ", requirements_text) is None
    assert re.search(r"REQ\d{3}(?!-)", requirements_text) is None
    documented_requirement_ids = re.findall(
        r"(?m)^### (REQ\d{3}-[a-z0-9-]+)$",
        requirements_text,
    )
    assert skill_requirement_ids
    assert len(set(skill_requirement_ids)) == len(skill_requirement_ids)
    assert skill_requirement_ids == documented_requirement_ids

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    maturin_includes = {entry["path"] for entry in project["tool"]["maturin"].get("include", [])}
    assert not any(path.startswith((".agents/", ".claude/")) for path in maturin_includes)

    crate = tomllib.loads((ROOT / "rust/ai-session-search-core/Cargo.toml").read_text(encoding="utf-8"))
    assert not any(path.startswith(("../../.agents/", "../../.claude/")) for path in crate["package"]["include"])

    integrations = (ROOT / "rust/ai-session-search-core/src/integrations.rs").read_text(encoding="utf-8")
    assert "maintain-ai-session-search" not in integrations


def test_harness_environment_inventory_is_packaged_and_shared() -> None:
    crate = ROOT / "rust/ai-session-search-core"
    manifest = tomllib.loads((crate / "Cargo.toml").read_text(encoding="utf-8"))
    assert "harness-environment.txt" in manifest["package"]["include"]
    names = [line for line in (crate / "harness-environment.txt").read_text(encoding="utf-8").splitlines()
             if line and not line.startswith("#")]
    assert names and len(names) == len(set(names))
    assert all(re.fullmatch(r"[A-Z][A-Z_]+", name) for name in names)
    from scripts.verify_harness_discovery import HARNESS_ENVIRONMENT
    assert HARNESS_ENVIRONMENT == set(names)


def test_rust_crate_packages_the_release_benchmark_driver() -> None:
    """The published crate must retain the benchmark example used for RC comparisons."""
    manifest = tomllib.loads((ROOT / "rust/ai-session-search-core/Cargo.toml").read_text(encoding="utf-8"))

    assert "examples/**" in manifest["package"]["include"]
    assert (ROOT / "rust/ai-session-search-core/examples/benchmark_core.rs").is_file()


def test_python_ci_creates_its_explicit_config_before_running_tests() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    create = workflow.index("Create isolated test configuration")
    tests = workflow.index('uv run pytest -m "not integration" --tb=short')

    assert create < tests
    assert 'path.write_text("", encoding="utf-8")' in workflow


def test_public_docs_match_native_abi_mcp_and_quality_gates() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    releasing = (ROOT / "RELEASING.md").read_text(encoding="utf-8")
    architecture = (ROOT / "docs/migration/rust-python-api-architecture.md").read_text(encoding="utf-8")
    parity = (ROOT / "docs/migration/capability-parity.md").read_text(encoding="utf-8")

    contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "[CONTRIBUTING.md](CONTRIBUTING.md)" in readme
    assert "uv sync --locked --all-extras" in contributing
    assert "mypy.stubtest ai_session_search" in contributing
    assert "closed schemas" in readme
    configuration = (ROOT / "docs/development/configuration.md").read_text(encoding="utf-8")
    # Both line-window scopes stay documented with their shared sign convention.
    assert "--transcript-lines" in readme
    assert "--lines-per-message" in readme
    assert "show_transcript_lines" in configuration
    assert "lines_per_message" in configuration
    assert "get_session_transcript_lines" in configuration
    assert "Per-message windows are presentation-only" in configuration
    assert "do not change matches, ranking, result" in configuration
    assert "skimmable without silently discarding hits" in configuration
    installation = (ROOT / "docs/development/installation.md").read_text(encoding="utf-8")
    assert "~/.config/kilo/kilo.jsonc" in installation and "mcp_settings.json" in installation
    assert "does not install" in installation and "hooks" in installation
    assert "ChatGPT Codex desktop" in installation
    assert "~/.gemini/config/mcp_config.json" in installation
    assert "~/.gemini/antigravity-cli/skills/" in installation
    for native_root in (
        "~/.pi/agent/skills/",
        "~/.prime/agent/skills/",
        "~/.pi/agent/AGENTS.md",
        "~/.prime/agent/AGENTS.md",
    ):
        assert native_root in installation
    assert "~/.pi/agent/mcp.json" in installation and "MCP-first" in installation
    assert "~/.prime/agent/settings.json" in installation and 'type: "stdio"' in installation
    for mcp_path in ("~/.pi/agent/mcp.json", "~/.prime/agent/settings.json"):
        assert mcp_path in readme
    maintainer_contracts = (ROOT / "docs/development/maintainer-contracts-for-install-and-config.md").read_text(
        encoding="utf-8"
    )
    acceptance = maintainer_contracts.split("The integration acceptance matrix", 1)[1]
    assert "Pi" in acceptance and "Prime Agent" in acceptance
    assert "toml_edit::DocumentMut" in maintainer_contracts
    assert "ChatGPT Codex desktop" in configuration
    assert "~/.gemini/config/mcp_config.json" in configuration
    assert "~/.gemini/antigravity-cli/skills/" in configuration
    assert "~/.pi/agent/mcp.json" in configuration and "strict JSON" in configuration
    assert "~/.prime/agent/settings.json" in configuration and 'type: "stdio"' in configuration
    # Pin what a reader can act on, not the Rust idiom's name. Asserting "shared RAII lock" held
    # the README to implementation vocabulary to make a point a user cannot use; the property that
    # matters is that status cannot report a half-applied install.
    normalized_readme = " ".join(readme.split())
    assert "under the installer's own transaction lock" in normalized_readme
    assert "never shows you a half-applied state" in normalized_readme
    assert "CPython 3.12 through 3.14" in releasing
    assert "cp312-abi3" in releasing
    assert "Free-threaded CPython is not supported" in releasing
    assert "rust/ai-session-search-core/" in architecture
    assert "Target `abi3-py312` only after" not in architecture
    assert "additionalProperties=false" in parity
    requirements = (ROOT / "docs/development/maintainer-requirements-and-design-decisions.md").read_text(
        encoding="utf-8"
    )
    assert "peak growth is `O(B_session)`" in requirements


def test_readme_opening_and_format_count_cover_every_provider() -> None:
    # Prime Agent landed as a distinct provider: the session-source table gained a row and the
    # body said "all nine formats", while the heading above it and the one-line summary still
    # said eight and never named Prime Agent. Tie the summary, the count, and the table to one
    # provider set so the next provider cannot land in the table alone.
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    summary = readme.split("\n## ", 1)[0]
    for name in README_PROVIDER_NAMES:
        assert name in summary, f"README summary above the first heading omits {name}"
    # One count-word anchor, in the prose. A second assertion pinned the same word in a heading,
    # which forced the heading to stay a noun phrase; the prose anchor alone still fails when a
    # new provider changes PROVIDER_COUNT_WORD without the README following.
    assert f"Search {PROVIDER_COUNT_WORD} providers from one index" in readme
    for provider_id in PROVIDER_IDS:
        assert f"`{provider_id}`" in readme, f"README has no session-source row for {provider_id}"


def test_message_query_docs_distinguish_query_field_from_tool_filter() -> None:
    models = (ROOT / "rust/ai-session-search-core/src/models.rs").read_text(encoding="utf-8")
    cli = (ROOT / "rust/ai-session-search-core/src/messages.rs").read_text(encoding="utf-8")
    binding = (ROOT / "rust/ai-session-search-python/src/lib.rs").read_text(encoding="utf-8")
    stub = (ROOT / "ai_session_search/_native.pyi").read_text(encoding="utf-8")
    normalized_models = " ".join(models.replace("///", "").split())
    normalized_cli = " ".join(cli.replace("///", "").split())
    normalized_binding = " ".join(binding.replace("///", "").split())
    normalized_stub = " ".join(stub.split())

    for provider_id in PROVIDER_IDS:
        assert provider_id in models
    assert "The query searches only `field`" in normalized_models
    assert "independent of `field`" in normalized_models
    assert "QUERY searches only this field" in normalized_cli
    assert "independent of --field" in normalized_cli
    assert "The query searches only ``field``" in normalized_stub
    assert "independent of ``field``" in normalized_stub
    assert "The query searches only `field`" in normalized_binding
    assert "independent of `field`" in normalized_binding


def test_message_search_default_extent_is_documented_consistently() -> None:
    # Agent guidance lives in AGENTS.md for every tool following that convention, and
    # CLAUDE.md imports it rather than holding a second copy that could drift. Assert the
    # import is intact, otherwise Claude Code silently reads no project guidance at all.
    assert (ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"
    # Normalized because the guidance is wrapped prose, not the single line it used to be.
    guidance = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    assert "Rust, CLI, and Python preserve all literal/regex/no-text matches" in guidance
    assert "MCP alone supplies a bounded default" in guidance
    assert "presentation bounds never change hit membership" in guidance

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    cli = (ROOT / "rust/ai-session-search-core/src/messages.rs").read_text(encoding="utf-8")
    core = (ROOT / "rust/ai-session-search-core/src/message_search.rs").read_text(encoding="utf-8")
    service = (ROOT / "rust/ai-session-search-core/src/service.rs").read_text(encoding="utf-8")
    binding = (ROOT / "rust/ai-session-search-python/src/lib.rs").read_text(encoding="utf-8")
    stub = (ROOT / "ai_session_search/_native.pyi").read_text(encoding="utf-8")

    # Pin the distinction the surfaces actually differ on, in whichever sentence states it: the
    # three native surfaces return every non-fuzzy match when the limit is omitted, MCP pages, and
    # fuzzy always pages. One earlier assertion pinned a single phrasing of the first clause, which
    # fixed the sentence's wording without covering the other two.
    normalized_readme = " ".join(readme.split())
    assert "Rust, CLI, or Python message search" in normalized_readme
    assert "every literal, regex, or no-text match" in normalized_readme
    assert "--all-results" in normalized_readme
    assert "Session-level and MCP searches page by default" in normalized_readme
    assert "Fuzzy search always needs a finite page" in normalized_readme
    assert "every literal, regex, or no-text CLI match" in cli
    assert "Rust, CLI, and Python" in core and "MCP" in core
    assert "Native programmatic/interactive surfaces preserve" in service
    assert "omitting `limit` returns all literal, regex, or no-text matches in Python" in binding
    assert "omitting ``limit`` returns all literal, regex, or no-text Python matches" in stub


def test_elapsed_time_policy_is_optional_and_surface_specific() -> None:
    config_example = (ROOT / "rust/ai-session-search-core/config.example.toml").read_text(encoding="utf-8")
    recovery = (ROOT / "skills/ai-session-search/references/recover-prior-work-with-evidence.md").read_text(encoding="utf-8")

    assert "sqlite_timeout_ms" not in config_example
    assert "query_timeout_ms = 0" in config_example
    assert "MCP raw-SQL execution timeout" in config_example
    assert "max_elapsed_minutes: <optional positive integer>" in recovery
    assert "Every supplied budget must be finite and positive" in recovery


def test_every_surface_that_shows_a_resume_command_discloses_its_policy_boundary() -> None:
    # resume_plan emits the provider's resume verb and the session id and nothing else. A
    # cold-recovery audit found the returned command correct but not behaviorally equivalent: that
    # user's Codex history always carries `-c approval_policy=on-request` and their Claude history
    # always carries `--dangerously-skip-permissions`. Running the bare command reopens the right
    # conversation under different permission behavior, so each surface that shows one must say so
    # before it is run, not after.
    util = (ROOT / "rust/ai-session-search-core/src/util.rs").read_text(encoding="utf-8")
    assert "pub const RESUME_COMMAND_POLICY_NOTE" in util, "one authority for the sentence"

    # The two interactive surfaces print it above their own "Execute resume command?" prompt.
    for surface in ("cli.rs", "tui.rs"):
        source = (ROOT / "rust/ai-session-search-core/src" / surface).read_text(encoding="utf-8")
        assert "RESUME_COMMAND_POLICY_NOTE" in source, surface

    # MCP callers read the published description rather than terminal output, so the boundary
    # belongs in the output schema they already fetch.
    mcp = (ROOT / "rust/ai-session-search-core/src/mcp_server.rs").read_text(encoding="utf-8")
    resume_field = mcp.split('"resume_command": { "type": "string", "description": "', 1)[1]
    resume_field = resume_field.split('" },', 1)[0]
    assert "does not reproduce local permission or approval flags" in resume_field


def test_ci_covers_release_architectures_without_repeating_static_analysis() -> None:
    from pathlib import Path

    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "ubuntu-24.04-arm" in workflow
    assert "macos-15-intel" in workflow
    assert "matrix.os == 'ubuntu-latest' && matrix.python-version == '3.12'" in workflow


def test_ci_runs_rust_portability_tests_on_native_macos_and_windows() -> None:
    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    portability_job = workflow.split("  rust-portability:\n", 1)[1].split("\n  rust-install:", 1)[0]

    assert "os: [macos-latest, windows-latest]" in portability_job
    assert "ubuntu-latest" not in portability_job
    assert "fail-fast: false" in portability_job
    assert "cargo test -p ai-session-search --all-targets --locked" in portability_job
    assert "cargo clippy" not in portability_job
    assert "uv run ruff" not in portability_job


def test_release_uses_trusted_publishing_for_both_package_registries() -> None:
    from pathlib import Path

    workflow = Path(".github/workflows/publish.yml").read_text(encoding="utf-8")
    # Pinned to a full commit SHA, whichever release it is: Dependabot bumps the pin, and
    # repeating one SHA here failed every such bump without protecting anything more.
    assert re.search(r"rust-lang/crates-io-auth-action@[0-9a-f]{40}\b", workflow)
    assert "CARGO_REGISTRY_TOKEN: ${{ steps.crates-io-auth.outputs.token }}" in workflow
    assert "cargo publish --locked -p ai-session-search" in workflow
    assert "pypa/gh-action-pypi-publish@" in workflow
    assert workflow.count("timeout-minutes:") >= 9


def test_release_checksums_validate_beside_downloaded_assets() -> None:
    workflow = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")

    assert "(cd dist && sha256sum -- * > SHA256SUMS)" in workflow
    assert "sha256sum dist/* > dist/SHA256SUMS" not in workflow


def test_wheels_and_native_jobs_pin_the_build_timestamp_to_the_commit() -> None:
    # maturin stamps the wheel's embedded PEP 770 SBOM with metadata.timestamp and a
    # fresh serialNumber. Those two fields were the entire difference between the
    # v1.0.0rc1 production wheels and the TestPyPI rehearsal wheels built from the same
    # commit: 13 of 15 zip entries matched, including the compiled extension, and the
    # RECORD differed only because it hashes the SBOM. Exporting SOURCE_DATE_EPOCH makes
    # the whole wheel byte-identical across builds.
    jobs = _workflow_jobs((ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8"))

    wheels = jobs["wheels"]
    assert 'SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)' in wheels
    # The manylinux targets build inside a container that does not inherit the runner
    # environment, so setting the variable alone would silently not apply to them.
    assert "docker-options: -e SOURCE_DATE_EPOCH" in wheels

    assert "SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)" in jobs["native"]


def test_wheels_job_proves_the_pinned_build_clock_reached_the_build() -> None:
    # Exporting SOURCE_DATE_EPOCH and forwarding it with docker-options are two separate
    # claims, and the second one crosses a container boundary that nothing observes. If
    # the forwarding silently stopped working the wheels would still build, install, and
    # pass every other check; they would just no longer be reproducible from the commit.
    # Passing the epoch to the verifier turns that into a build failure: measured against
    # the real v1.0.0rc1 production wheel, which was built before the pin existed, the
    # check rejects it and names the recorded build time.
    wheels = _workflow_jobs((ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8"))["wheels"]

    assert '--source-date-epoch "$SOURCE_DATE_EPOCH"' in wheels


def test_contributing_lists_the_release_headings_the_gate_enforces() -> None:
    # The metadata gate enforces NOTES_HEADINGS; CONTRIBUTING.md is where authors read them, and
    # RELEASING.md links there instead of keeping a third copy.
    from scripts.verify_release_metadata import NOTES_HEADINGS

    contributing = " ".join((ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8").split())
    listed = ", ".join(f"`{heading}`" for heading in NOTES_HEADINGS[:-1])
    assert f"{listed}, or `{NOTES_HEADINGS[-1]}`, in that order" in contributing


def test_runtime_environment_rejects_poisoned_state(tmp_path, monkeypatch) -> None:
    from scripts.verify_harness_discovery import environment

    production = tmp_path / "production"
    production.mkdir()
    sentinel = production / "sentinel"
    sentinel.write_text("unchanged", encoding="utf-8")
    names = (ROOT / "rust/ai-session-search-core/harness-environment.txt").read_text().splitlines()
    names += ["AI_SESSION_SEARCH_FUTURE_PATH", "OPENCLAW_FUTURE_PATH", "XDG_FUTURE_PATH",
              "AI_SESSION_SEARCH_DATABASE", "AI_SESSION_SEARCH_CONFIG", "AI_SESSION_SEARCH_CACHE_DIR"]
    for name in names:
        if name and not name.startswith("#"):
            monkeypatch.setenv(name, str(production))
    import runpy

    from scripts.benchmark_release import hermetic_environment
    from scripts.verify_upgrade_path import _environment as upgrade_environment
    _demo_environment = runpy.run_path(str(ROOT / "tests/test_demo.py"))["_demo_environment"]
    mcp_environment = runpy.run_path(str(ROOT / "tests/test_mcp_consolidation.py"))["_environment"]
    builders = (environment, hermetic_environment, mcp_environment,
                lambda root: upgrade_environment(root, None),
                lambda root: _demo_environment(ROOT / "tests/aise-demo", root))
    # Indexed roots: a lambda's __name__ is "<lambda>", which Windows rejects in a path.
    for index, builder in enumerate(builders):
        child_env = builder(tmp_path / f"builder-{index}")
        assert str(production) not in child_env.values()
    child_env = environment(tmp_path / "sandbox")
    assert str(production) not in child_env.values()
    config = tomllib.loads(Path(child_env["AI_SESSION_SEARCH_CONFIG"]).read_text())
    assert all(not provider["enabled"] for provider in config["providers"].values())
    assert config["skills"]["search_paths"] == []
    subprocess.run(
        [sys.executable, "-c", "import os; from ai_session_search import native; "
         "s = native.SessionSearch(os.environ['AI_SESSION_SEARCH_DATABASE']); "
         "assert s.list_sessions(native.SessionQuery(limit=1)) == []"],
        env=child_env, check=True, capture_output=True, timeout=30,
    )
    import shutil

    from scripts.verify_installed_distribution import _verify_mcp_lifecycle
    executable = shutil.which("aise")
    assert executable is not None
    _verify_mcp_lifecycle(executable, "aise", tmp_path, child_env, 30)
    assert sentinel.read_text() == "unchanged"
    assert list(production.iterdir()) == [sentinel]


def test_the_upgrade_check_gates_verify_without_signing_rights() -> None:
    # The check runs the previous release downloaded from PyPI. Inside `verify`, which holds
    # `id-token: write` and `attestations: write`, that code could reach the OIDC token and the
    # artifacts about to be attested, so it runs in its own read-only job that `verify` waits for.
    jobs = _workflow_jobs((ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8"))
    upgrade, verify = jobs["upgrade"], jobs["verify"]

    assert "scripts.verify_upgrade_path" in upgrade
    assert "scripts.verify_upgrade_path" not in verify
    assert "permissions:" not in upgrade, "the job keeps the workflow's read-only token"
    verify_needs = next(line for line in verify.splitlines() if "needs:" in line)
    assert "upgrade" in verify_needs


def test_the_github_release_carries_an_explicit_title() -> None:
    # `--generate-notes` set the release title as a side effect. Replacing it with
    # `--notes-file`, so the body is the changelog section, silently dropped the title:
    # v1.0.0rc1 reads "v1.0.0rc1" and v1.0.0rc2's name came back "". Nothing failed, because
    # the web UI falls back to the tag, which is why only an assertion catches it.
    release = _workflow_jobs((ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8"))["release"]

    assert '--title "$GITHUB_REF_NAME"' in release


def test_the_testpypi_rehearsal_gates_the_first_immutable_publication() -> None:
    # A rehearsal that only a separate manual dispatch can reach is one a release can skip, and
    # the 1.0.0rc2 tag push did skip it: `publish-testpypi` reported `skipped` while the crate
    # went to crates.io. Registry versions are immutable, so a wheel problem found afterwards
    # costs a whole new version rather than a re-upload.
    #
    # Two properties make the rehearsal a gate instead of an option, and both are asserted
    # because either alone is satisfiable while the release still publishes unrehearsed bytes:
    # the job runs on a tag push at all, and `publish-crate` waits for its result.
    jobs = _workflow_jobs((ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8"))
    testpypi, crate = jobs["publish-testpypi"], jobs["publish-crate"]

    assert "github.event_name" not in testpypi, (
        "publish-testpypi must run on a tag push as well as a dispatch; an event gate here is "
        f"what let a release publish without rehearsing. Job was:\n{testpypi}"
    )
    assert "needs: [verify, publish-testpypi]" in crate, (
        "publish-crate must wait for publish-testpypi, so a rejected wheel or unrenderable "
        "metadata stops the release while every registry version is still repairable"
    )
    # TestPyPI rejects re-uploading a file it already holds, so without this a tag push fails
    # for any version a dispatch rehearsed first: the check passing would break the release.
    assert "skip-existing: true" in testpypi

    # An accepted upload is a weaker property than an installable wheel. Without this the job
    # would go green on a distribution nothing can install, which is the failure the rehearsal
    # exists to catch.
    assert "--default-index https://test.pypi.org/simple/" in testpypi


def test_build_provenance_is_attested_only_for_a_real_tag_push() -> None:
    # `actions/attest-build-provenance` has no dry-run: `push-to-registry` only controls
    # registry push, `create-storage-record` only controls artifact metadata, and every
    # invocation signs and persists an attestation in the repository's list with no delete
    # API. Running it on the TestPyPI rehearsal therefore leaves a permanent entry for a
    # release that never happened. Because SOURCE_DATE_EPOCH pins the build clock the
    # rehearsal wheels are byte-identical to the release wheels, so those entries duplicate
    # subject digests the real release attests again.
    #
    # Gating on `push` costs no rehearsal coverage that anything else provides: the step
    # right before it verifies the exact release set at the same `subject-path` on every
    # run, and the TestPyPI publish signs PEP 740 attestations through the same OIDC
    # identity onto the disposable test registry. What the gate does hide is a regression in
    # the permissions the attest step needs, which would then first appear during a real
    # release, so this asserts them here instead.
    verify = _workflow_jobs((ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8"))["verify"]

    assert "id-token: write" in verify
    assert "attestations: write" in verify

    attest = verify.index("uses: actions/attest-build-provenance@")
    release_set = verify.index("--release-set")
    assert release_set < attest, (
        "the release-set verification must run before the attestation, so a rehearsal still "
        "proves the subject-path resolves to exactly the expected artifacts"
    )
    # Slice the attestation's own step, from the `- ` that starts it to the next one. Asserting
    # the gate merely appears somewhere before the attestation would also pass if it were moved
    # onto the `sha256sum` step in between, leaving the attestation ungated on every dispatch.
    step_start = verify.rindex("\n      - ", 0, attest)
    step_end = verify.find("\n      - ", attest)
    attest_step = verify[step_start : step_end if step_end != -1 else len(verify)]
    gate = "if: github.event_name == 'push'"
    assert gate in attest_step, (
        f"the attestation step itself must carry {gate!r}: it persists an entry that cannot be "
        f"deleted, so a workflow_dispatch rehearsal must not create one. Step was:\n{attest_step}"
    )


def _workflow_jobs(text: str) -> dict[str, str]:
    """Split a workflow into job name -> job body, keyed on the two-space job indent."""
    body = text.split("\njobs:\n", 1)[1]
    jobs: dict[str, str] = {}
    name: str | None = None
    lines: list[str] = []
    for line in body.splitlines():
        header = re.fullmatch(r"  ([A-Za-z0-9_-]+):\s*", line)
        if header:
            if name is not None:
                jobs[name] = "\n".join(lines)
            name = header.group(1)
            lines = []
        elif name is not None:
            lines.append(line)
    if name is not None:
        jobs[name] = "\n".join(lines)
    return jobs


def test_gh_cli_calls_name_the_repository_when_the_job_has_no_checkout() -> None:
    # `gh` resolves the target repository from the git remote. A job that only downloads
    # artifacts has no working tree, so gh exits 1 with "fatal: not a git repository"
    # before it does anything. That failed the `release` job of the v1.0.0rc1 run after
    # crates.io and PyPI had both published, leaving the tag without a GitHub Release.
    # Every gh operation used here is API-backed, so naming the repository is enough.
    offenders: list[str] = []
    for workflow in sorted((ROOT / ".github/workflows").glob("*.yml")):
        for job_name, job in _workflow_jobs(workflow.read_text(encoding="utf-8")).items():
            if "actions/checkout" in job:
                continue
            calls = [
                line.strip()
                for line in job.splitlines()
                if re.match(r"\s*gh\s+[a-z-]+", line) and not line.lstrip().startswith("#")
            ]
            if calls and "--repo" not in job:
                offenders.append(f"{workflow.name}:{job_name}: {calls[0]}")

    assert not offenders, (
        "gh runs without a checkout and without --repo, so it cannot resolve the "
        f"repository: {offenders}"
    )


_ARTIFACT_STEP = re.compile(r"^(\s*)- uses: actions/(upload|download)-artifact@")
_ARTIFACT_KEY = re.compile(r"^\s*(name|pattern):\s*(\S.*?)\s*$")
_CALLED_WORKFLOW = re.compile(r"^\s*uses:\s*\./(\.github/workflows/[A-Za-z0-9._-]+)\s*$", re.M)


def _artifact_flows(text: str) -> tuple[set[str], set[str]]:
    """Return the artifact names a workflow uploads and the ones it asks to download."""
    uploaded: set[str] = set()
    requested: set[str] = set()
    lines = text.splitlines()
    for index, line in enumerate(lines):
        step = _ARTIFACT_STEP.match(line)
        if step is None:
            continue
        indent, direction = step.group(1), step.group(2)
        for follower in lines[index + 1 :]:
            # The next step starts at the same indent, which ends this step's `with:`.
            if follower.strip() and len(follower) - len(follower.lstrip()) <= len(indent):
                break
            key = _ARTIFACT_KEY.match(follower)
            if key is None:
                continue
            value = key.group(2).strip("'\"")
            if direction == "upload":
                if key.group(1) == "name":
                    # A matrix name is one template standing for many real artifacts.
                    uploaded.add(re.sub(r"\$\{\{[^}]*\}\}", "*", value))
            else:
                requested.add(value)
    return uploaded, requested


def test_every_downloaded_artifact_is_uploaded_by_the_same_run() -> None:
    # download-artifact fails the job when no artifact carries the name, and the jobs that
    # download are the last ones in the pipeline: `release` runs after crates.io and PyPI
    # have both published, where a failure is unrecoverable for that version. Renaming an
    # upload is a one-line edit whose only consequence appears at that point. The `test`
    # job calls ci.yml as a reusable workflow, so its uploads are in the same run and
    # count here; that is how `dependency-license-inventories` reaches `verify`.
    offenders: list[str] = []
    for workflow in sorted((ROOT / ".github/workflows").glob("*.yml")):
        text = workflow.read_text(encoding="utf-8")
        uploaded, requested = _artifact_flows(text)
        for called in _CALLED_WORKFLOW.findall(text):
            uploaded |= _artifact_flows((ROOT / called).read_text(encoding="utf-8"))[0]
        for name in sorted(requested):
            if not any(fnmatch.fnmatchcase(candidate, name) for candidate in uploaded):
                offenders.append(f"{workflow.name}: downloads {name!r}, uploaded={sorted(uploaded)}")

    assert not offenders, (
        "a job downloads an artifact name that no job in the same run uploads: " f"{offenders}"
    )


def test_maturin_action_pins_the_maturin_version_the_project_pins() -> None:
    # maturin-action's `maturin-version` input defaults to `latest`, and none of the
    # workflows set it, so the wheels a release publishes are built by whatever maturin
    # was newest that day. ci.yml's `uv run maturin` and every local test use the version
    # pyproject pins instead. That splits the pipeline two ways: the same commit stops
    # rebuilding to the same bytes as soon as upstream releases, which is the property the
    # SOURCE_DATE_EPOCH pin exists to provide, and the release path runs a build tool no
    # test ever exercised. Deriving the expected pin from pyproject keeps one source of
    # truth, so bumping the dependency without bumping the workflows fails here.
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pins = [
        requirement
        for requirement in project["project"]["optional-dependencies"]["dev"]
        if requirement.startswith("maturin==")
    ]
    assert len(pins) == 1, f"expected exactly one pinned maturin requirement, found {pins}"
    expected = f"maturin-version: v{pins[0].removeprefix('maturin==')}"

    offenders: list[str] = []
    for workflow in sorted((ROOT / ".github/workflows").glob("*.yml")):
        text = workflow.read_text(encoding="utf-8")
        steps = text.count("uses: PyO3/maturin-action@")
        pinned = text.count(expected)
        if steps != pinned:
            offenders.append(f"{workflow.name}: {steps} maturin-action steps, {pinned} pinned")

    assert not offenders, (
        f"every maturin-action step must set {expected!r}, or the release builds with a "
        f"different maturin than the tests do: {offenders}"
    )


def test_msrv_job_compiles_library_tests() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    msrv_job = workflow.split("  rust-msrv:\n", 1)[1].split("\n  rust-portability:", 1)[0]

    assert "cargo test -p ai-session-search --lib --locked --no-run" in msrv_job


def test_local_gate_msrv_commands_match_the_required_ci_job() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    job = workflow.split("  rust-msrv:\n", 1)[1].split("\n  rust-portability:", 1)[0]
    script = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")
    assert "run_rust_msrv_checks() {" in script, "the local gate omits rust-msrv"
    body = script.split("run_rust_msrv_checks() {\n", 1)[1].split("\n}\n", 1)[0]
    hosted = re.findall(r"^      - run: (cargo .+)$", job, re.MULTILINE)
    local = re.findall(r'cargo \+"\$msrv" (.+)$', body, re.MULTILINE)
    assert [f"cargo {command}" for command in local] == hosted
    workspace = tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))
    version = workspace["workspace"]["package"]["rust-version"]
    toolchain = version if version.count(".") == 2 else f"{version}.0"
    assert f"toolchain: {toolchain}\n" in job
    assert "\nrun_rust_msrv_checks\n" in script
    assert "CARGO_TARGET_DIR" not in body


@pytest.mark.parametrize("version", ["1.77", "1.77.0"])
@pytest.mark.parametrize("installed,failed_command", [(False, ""), (True, ""), (True, "test"), (True, "check")])
@pytest.mark.skipif(sys.platform == "win32", reason="the shell-function harness uses POSIX executable paths")
def test_local_gate_msrv_runs_or_reports_an_actionable_skip(tmp_path: Path, version: str, installed: bool, failed_command: str) -> None:
    script = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")
    functions = "\n".join(f"{name}() {{\n" + script.split(f"{name}() {{\n", 1)[1].split("\n}\n", 1)[0] + "\n}" for name in ("step", "run_rust_msrv_checks"))
    (tmp_path / "Cargo.toml").write_text(f'[workspace.package]\nrust-version = "{version}"\n', encoding="utf-8")
    completed = subprocess.run(
        [
            "bash",
            "-c",
            f"""
set -uo pipefail
RED= GREEN= YELLOW= BOLD= NC= FAILED_COUNT=0 PASSED_COUNT=0 SKIPPED_COUNT=0 FAILED_NAMES=
uv() {{ shift 3; {shlex.quote(sys.executable)} "$@"; }}
rustup() {{ [ "$*" = 'run 1.77.0 rustc --version' ] && {str(installed).lower()}; }}
cargo() {{ printf 'cargo %s\n' "$*"; [ "${{2:-}}" != '{failed_command}' ]; }}
{functions}
run_rust_msrv_checks
printf 'counts=%s,%s,%s\n' "$PASSED_COUNT" "$FAILED_COUNT" "$SKIPPED_COUNT"
""",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    if installed:
        assert "cargo +1.77.0 test -p ai-session-search --lib --locked --no-run" in completed.stdout
        assert "cargo +1.77.0 check -p ai-session-search-api-consumer --lib --locked" in completed.stdout
        assert f"counts={1 if failed_command else 2},{1 if failed_command else 0},0" in completed.stdout
    else:
        assert "SKIPPED: Rust MSRV 1.77.0" in completed.stdout
        assert "rustup toolchain install 1.77.0 --profile minimal" in completed.stdout
        assert "cargo +" not in completed.stdout
        assert "counts=0,0,2" in completed.stdout


# These three scripts import `scripts.release_versions`, so the repository root must be on
# sys.path. `python -m scripts.<name>` puts the working directory there; `python scripts/<name>.py`
# puts `scripts/` there instead and raises ModuleNotFoundError. The file-path spelling only appears
# to work under an editable install whose .pth file happens to add the root, which is not present in
# the isolated interpreters the release jobs use.
RELEASE_PIPELINE_MODULES = ("prepare_packages", "verify_release_artifacts", "verify_release_metadata")
RELEASE_PIPELINE_CALLERS = (
    ".github/workflows/ci.yml",
    ".github/workflows/prepare-packages.yml",
    ".github/workflows/publish.yml",
    "run_ci_local.sh",
    "RELEASING.md",
    "docs/development/releasing-design-decisions.md",
)


def test_release_pipeline_scripts_run_without_an_editable_install_on_sys_path() -> None:
    for module in RELEASE_PIPELINE_MODULES:
        # -S skips site-packages .pth processing, reproducing the isolated interpreter the
        # release jobs run without depending on this checkout's virtual environment layout.
        completed = subprocess.run(
            [sys.executable, "-S", "-m", f"scripts.{module}", "--help"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert completed.returncode == 0, f"scripts.{module} is not runnable: {completed.stderr}"


def test_release_pipeline_callers_run_release_scripts_as_modules() -> None:
    for relative in RELEASE_PIPELINE_CALLERS:
        text = (ROOT / relative).read_text(encoding="utf-8")
        for module in RELEASE_PIPELINE_MODULES:
            assert f"scripts/{module}.py" not in text, (
                f"{relative} runs scripts/{module}.py by path; use -m scripts.{module} so the "
                "repository root stays on sys.path in isolated interpreters"
            )


def test_manual_package_preparation_defaults_to_all_without_publish_credentials() -> None:
    workflow = Path(".github/workflows/prepare-packages.yml").read_text(encoding="utf-8")
    assert "default: all" in workflow
    assert "options: [all, rust, python]" in workflow
    assert "cargo package --locked -p ai-session-search" in workflow
    # Both prepared Python artifacts come from the maturin the release uses, one
    # maturin-action step each. `uv build --sdist` calls maturin as the PEP 517 backend but
    # resolves it from the `maturin>=1.14.1,<2.0` range in pyproject.toml, so a rehearsal
    # could package its sdist with a different maturin than the release packages the real
    # one — which is the property this rehearsal exists to check.
    assert "run: uv build" not in workflow
    assert workflow.count("maturin-action@e83996d129638aa358a18fbd1dfb82f0b0fb5d3b") == 2
    assert "id-token: write" not in workflow
    assert "cargo publish" not in workflow
    assert "gh-action-pypi-publish" not in workflow


def test_local_gate_smoke_tests_the_exact_source_distribution() -> None:
    local_gate = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")
    artifact_step = local_gate.split("build_and_verify_python_artifacts() {", 1)[1].split(
        "\nbuild_current_python_extension() {", 1
    )[0]
    assert "*.tar.gz" in artifact_step
    assert 'uv run --isolated --no-project --with "$sdist"' in artifact_step
    assert "scripts/verify_installed_distribution.py" in artifact_step


def test_linux_gate_describes_the_scanner_it_actually_runs() -> None:
    local_gate = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")
    assert 'step "Workflow security scan" scan_workflow_security' in local_gate
    wrapper = (ROOT / "scripts/linux_container_gate.sh").read_text(encoding="utf-8")
    image = (ROOT / "docker/linux-gate.Dockerfile").read_text(encoding="utf-8")
    for source in (wrapper, image):
        normalized = " ".join(source.replace("#", "").split())
        assert "zizmor is resolved by run_ci_local.sh through pinned uv tool" in normalized


def test_every_workflow_file_is_syntax_checked_by_a_blocking_ci_job() -> None:
    # actionlint with no file arguments checks every file under .github/workflows, so a workflow
    # added later cannot escape the check by not appearing in an argument list.
    local_gate = (ROOT / "run_ci_local.sh").read_text(encoding="utf-8")
    assert 'step "GitHub workflow syntax" actionlint\n' in local_gate

    # The local gate prints SKIPPED rather than failing when actionlint is absent, so the check
    # only blocks a merge if a required CI job also runs it. workflow-security is a required
    # status check on main; slice that job so the step cannot drift into an optional one.
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    security_job = workflow.split("\n  workflow-security:\n", 1)[1].split("\n  rust:\n", 1)[0]
    assert "\n        run: actionlint\n" in security_job
    # Pinned by version rather than tracking a moving tag, matching cargo-deny and zizmor.
    assert "actionlint/cmd/actionlint@v${ACTIONLINT_VERSION}" in security_job
    assert re.search(r"^  ACTIONLINT_VERSION: \d+\.\d+\.\d+$", workflow, re.MULTILINE)


# SHA-256 of https://www.apache.org/licenses/LICENSE-2.0.txt. Every manifest declares the
# SPDX expression Apache-2.0, and each LICENSE copy is shipped inside the wheel, sdist, crate,
# and native archives, so the bytes must be the unmodified upstream text rather than a re-wrapped
# or summarized paraphrase of it.
APACHE_2_0_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
LICENSE_COPIES = ("LICENSE", "rust/ai-session-search-core/LICENSE")


def test_every_shipped_license_copy_is_the_verbatim_apache_2_0_text() -> None:
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    for relative in LICENSE_COPIES:
        digest = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
        assert digest == APACHE_2_0_SHA256, (
            f"{relative} is not the verbatim Apache-2.0 text; every manifest declares the "
            "Apache-2.0 SPDX expression, so altered wording would misdeclare the published license"
        )
        rule = f"{relative} text eol=lf"
        assert rule in attributes, f"missing .gitattributes rule: {rule}"


def test_manifests_and_notice_declare_one_consistent_license_and_copyright_holder() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    core = tomllib.loads((ROOT / "rust/ai-session-search-core/Cargo.toml").read_text(encoding="utf-8"))
    workspace = tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))
    assert project["project"]["license"] == "Apache-2.0"
    assert workspace["workspace"]["package"]["license"] == "Apache-2.0"
    assert core["package"]["license"]["workspace"] is True

    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    # Apache-2.0 section 4(d) puts the attribution notice in NOTICE, so the copyright holder
    # named there must match the distribution authors rather than an unrelated entity.
    authors = {author["name"] for author in project["project"]["authors"]}
    assert any(f"Copyright 2026 {name}" in notice for name in authors), notice


def test_published_crate_declares_every_field_cargo_asks_for_before_publishing() -> None:
    # https://doc.rust-lang.org/cargo/reference/publishing.html lists these as the fields to fill
    # in before a first crates.io publication. A missing one is accepted by `cargo publish` and
    # only shows up as a gap on the rendered crate page. homepage is left out: the project has no
    # site apart from its repository, and Cargo's redundant_homepage lint warns on every build when
    # homepage repeats repository.
    core = tomllib.loads((ROOT / "rust/ai-session-search-core/Cargo.toml").read_text(encoding="utf-8"))
    workspace = tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))["workspace"]["package"]
    package = core["package"]
    for field in ("description", "license", "repository", "readme", "keywords", "categories"):
        value = package.get(field)
        if isinstance(value, dict) and value.get("workspace") is True:
            value = workspace.get(field)
        assert value, f"rust/ai-session-search-core/Cargo.toml declares no {field}"
    # crates.io caps keywords at five, each at most twenty characters.
    assert len(package["keywords"]) <= 5
    assert all(len(keyword) <= 20 for keyword in package["keywords"])


def test_ci_checks_rust_security_advisories_with_individually_recorded_exceptions() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "cargo deny --locked check advisories licenses sources bans" in workflow

    policy = tomllib.loads((ROOT / "deny.toml").read_text(encoding="utf-8"))
    # An empty [advisories] table silently accepts every future advisory once the check runs,
    # so require the exception list to exist and to name each identifier it waives.
    ignored = policy["advisories"].get("ignore", [])
    assert all(str(entry).startswith("RUSTSEC-") for entry in ignored), ignored
    for identifier in ignored:
        assert identifier in (ROOT / "deny.toml").read_text(encoding="utf-8")


def test_dependency_automation_covers_each_locked_ecosystem() -> None:
    from pathlib import Path

    policy = Path(".github/dependabot.yml").read_text(encoding="utf-8")
    for ecosystem in ("uv", "cargo", "github-actions"):
        assert f'package-ecosystem: "{ecosystem}"' in policy
    assert policy.count('interval: "weekly"') == 3


def test_release_guide_names_the_tools_used_by_the_workflow() -> None:
    guide = (ROOT / "docs/development/releasing-design-decisions.md").read_text(encoding="utf-8")
    for tool in ("uv", "maturin-action", "cargo-deny", "actionlint", "zizmor", "Dependabot"):
        assert tool in guide
    assert "Planned after the first public baseline" not in guide


def test_temporal_complexity_contracts_are_kept_with_their_owners() -> None:
    owners: dict[str, tuple[str, ...]] = {
        "rust/ai-session-search-core/src/db.rs": ("fn push_session_time_window", "O(S)", "O(1)` application memory"),
        "rust/ai-session-search-core/src/service.rs": ("pub fn list_sessions", "O(S log S + O + K)", "pub fn search_sessions"),
        "rust/ai-session-search-python/src/lib.rs": ("fn list_sessions", "O(K + D_K)", "fn search_sessions"),
        "scripts/benchmark_release.py": ("def temporal_overlap_oracle", "in O(S)"),
    }
    for path, contracts in owners.items():
        source = (ROOT / path).read_text(encoding="utf-8")
        for contract in contracts:
            assert contract in source, f"{path} lacks {contract!r}"


def test_readme_and_packaged_skill_explain_temporal_and_recent_directory_retrieval() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    skill = (ROOT / "skills/ai-session-search/SKILL.md").read_text(encoding="utf-8")

    for text in (readme, skill):
        assert "aise list --path ~/source/project --limit 1" in text
    for phrase in (
        "known indexed span",
        "`since` tests the span end",
        "`until` tests the span start",
        "may contain gaps",
        "component-boundary descendant",
        "excluding siblings such as `project-other`",
    ):
        assert phrase in skill


def test_documentation_has_conventional_names_and_task_navigation() -> None:
    docs = Path("docs")
    markdown_paths = sorted(path.relative_to(docs) for path in docs.rglob("*.md"))
    assert markdown_paths
    assert all(path.name == "README.md" or path.name == path.name.lower() for path in markdown_paths)
    index = (docs / "README.md").read_text(encoding="utf-8")
    for path in (
        "development/installation.md",
        "development/configuration.md",
        "development/releasing-design-decisions.md",
        "migration/ai-session-search-major-migration.md",
    ):
        assert f"]({path})" in index


def test_no_rust_source_writes_the_process_environment() -> None:
    """A write to the environment races every concurrent read of it in the same process.

    That is why `std::env::set_var` is unsafe. The reads are not all ours to see: spawning a
    `std::process::Command` copies the whole environment block, and this crate re-runs its own
    test binary as a child from `fts.rs` and `text_file_transaction.rs`, on `cargo test`'s
    worker threads, beside whatever else is running. A test that needs a different `PATH`
    installs `util::tests::with_stub_binary_on_path`; a child that needs a different variable
    gets it from `Command::env`, which leaves this process alone.
    """
    offenders = []
    for path in sorted((ROOT / "rust").rglob("*.rs")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            # Comments are skipped so the rule can name the call it forbids.
            if line.lstrip().startswith("//"):
                continue
            if re.search(r"\benv::(set_var|remove_var)\b", line):
                offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert not offenders, "process-environment writes race concurrent reads:\n" + "\n".join(
        offenders
    )


# Each public module of the TUI vocabulary, and the only name in it a caller outside the crate
# has any way to use: the type of a `[ui]` configuration field.
TUI_VOCABULARY_MODULES = {
    "rust/ai-session-search-core/src/keymap.rs": {"KeyBindings"},
    "rust/ai-session-search-core/src/terminal_style.rs": {"CapabilityMode"},
}
# `pub fn`, `pub struct`, `pub const`, a `pub` field — anything but `pub(crate)`, which this
# deliberately does not match.
_PUBLISHED_ITEM = re.compile(
    r"^\s*pub\s+(?:fn|struct|enum|const|static|type|trait|mod)\s+(\w+)"
    r"|^\s*pub\s+(\w+)\s*:"
)


def test_the_tui_vocabulary_publishes_only_the_two_config_field_types() -> None:
    """These two modules are public only because `UiConfig` names two of their types.

    Everything else in them speaks `crossterm` and `ratatui`, which this crate does not
    re-export, so a caller outside it cannot construct an argument or name a result: an
    external consumer compiling `KeyChord::new(KeyCode::Char('q'), KeyModifiers::NONE)`
    fails with "cannot find module or crate `crossterm`", and `tui` is a private module so
    nothing out there can draw a frame either. Publishing any of it would make a `crossterm`
    or `ratatui` major bump a breaking change to *this* crate's 1.0.0 API in exchange for an
    audience that has no use for it.

    Widening one of these later is not a breaking change. Narrowing it after 1.0.0 is, which
    is why the check is here rather than in a note.
    """
    offenders = []
    for relative, allowed in TUI_VOCABULARY_MODULES.items():
        for number, line in enumerate(
            (ROOT / relative).read_text(encoding="utf-8").splitlines(), start=1
        ):
            if line.lstrip().startswith("//"):
                continue
            found = _PUBLISHED_ITEM.match(line)
            if found and (found.group(1) or found.group(2)) not in allowed:
                offenders.append(f"{relative}:{number}: {line.strip()}")
    assert not offenders, (
        "these items would ship in the 1.0.0 public API built on foreign 0.x types; make them "
        "`pub(crate)` unless an external caller can genuinely use them:\n" + "\n".join(offenders)
    )


def test_ci_runs_one_pinned_offline_workflow_security_audit() -> None:
    from pathlib import Path

    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "ZIZMOR_VERSION: 1.26.1" in workflow
    assert workflow.count("zizmor --offline .") == 1
    assert "zizmor==${{ env.ZIZMOR_VERSION }}" in workflow

# Installation and source-build guide

The `ai-session-search` Python distribution, Rust crate, and `aise` executable all install from a
package registry, which is what to use normally. Install from Git only when testing an unreleased
change or when you need a specific commit.

## Install in five steps

1. Choose exactly one owner for the global `aise` executable: `uv tool`
   (recommended), Cargo, pip, or a verified native archive.
2. Run one command from [Registry installation](#registry-installation), or use
   [an immutable Git revision](#install-an-immutable-git-revision) when testing
   unreleased code.
3. Run `aise --version`, `aise package status`, and `aise config paths` to
   confirm which executable and state directories are active. If the shell
   reports no such command, the installer's bin directory is not on your `PATH`:
   `uv tool update-shell` adds uv's, and the native archive installs to
   `$XDG_BIN_HOME` or `~/.local/bin`.
4. Run `aise integrations install` and `aise integrations status` to create the `aisearch` and
   `ai_session_search` aliases, register the same executable with detected MCP clients,
   and install managed agent instructions. Use
   `aise integrations install --dry-run` first when targeting existing custom files.
5. Run `aise doctor` to check the background index preparation started by integration
   installation. When it reports a usable index, run `aise list` and
   `aise search "QUERY"` to verify the search path end to end. When `aise doctor`
   reports that explicit recovery is required it names the exact command; that is
   `aise reindex --full` for a stale schema or stale sessions, and `aise reindex`
   for files that are merely unindexed.

To update or remove the product later, follow [Update and
uninstall](#update-and-uninstall) in order. Integration removal must happen
before removing the executable that performs it.

## Registry installation

Choose one global `aise` command owner. Installing both uv and Cargo/native
global commands can select different builds based on PATH order. Install the
standalone command in uv's isolated tool environment:

```bash
uv tool install ai-session-search
aise --help
```

Run it without a persistent installation:

```bash
uvx --from ai-session-search aise --help
```

Add the Python API to a uv-managed project:

```bash
uv add ai-session-search
```

Install the Python API and command with pip:

```bash
python -m pip install ai-session-search
```

Install the native Rust command from crates.io:

```bash
cargo install ai-session-search --locked
```

Every command above takes the newest stable release. `uv` and `pip` reach a pre-release only
when it is pinned or is the only version that satisfies the requirement, per
[PEP 440](https://peps.python.org/pep-0440/#handling-of-pre-releases); `cargo install` reaches
one only when a `--version` requirement asks for it. You never need to name a version to avoid a
pre-release; name one to install a specific release.

None of these commands creates aliases, registers MCP servers, writes managed Markdown or skills,
or reads transcripts. `aise integrations install` creates the integrations and starts indexing, and it points at the
package-owned executable rather than copying it.

After any installation method, register the same `aise` executable with detected
MCP clients:

```bash
aise integrations install
aise integrations status
```

To register a development executable with isolated state, launch it with the environment builder
in [Contributing](../../CONTRIBUTING.md#development-setup) and pass `--no-aliases --binary PATH`.
The builder selects an isolated harness home as well as application state. To deliberately use a
real harness, select its home with `--harness-home PATH` or pass an exact destination flag while
keeping the separate application config, database, and cache. This changes that harness's named
`ai-session-search` entry. Reinstall preserves its environment and unknown fields, and refuses
conflicting state selections before writing. A bare development binary without the builder or
explicit paths uses normal defaults.

`aise integrations install` returns as soon as it has committed its own files; indexing continues
in a separate background `aise` process, so you never wait on transcript discovery or parsing.
Run `aise doctor` to check snapshot readiness, refresh progress, or exact recovery guidance. A dry
run, or an invocation with no selected integration components, starts no index work. If
configuration resolution or process launch prevents preparation, the valid integration files
remain installed and the command prints the exact configuration path plus `aise reindex` and
`aise doctor` recovery steps.

`aise integrations install --no-index-preparation` commits integration files without starting an
indexer. Use this flag for temporary verification roots; run `aise reindex` synchronously with the
same selected state when the check needs an index. Package-update skill refreshes retain the
selected config, database, cache, and harness home when they launch the replacement executable.

To install the executable and configure detected clients in one go, chain them with `&&`:

```bash
uv tool install ai-session-search && aise integrations install
cargo install ai-session-search --locked && aise integrations install
```

The two commands stay separate so `aise integrations install` runs only if the package install
succeeded. A failing package manager edits no client files. The separate integration command
provides dry-run, status, per-client selection, durable recovery, and ownership-safe uninstall.

### Which executable the installer registers

The default stored command is the absolute path of the first `aise` on the installer's PATH. This
prevents a desktop client or harness from selecting a shadowed installation through a different
PATH order. Use `--binary PATH` to select another installation deliberately.

### Clients and selectors

Supported selectors are `claude`, `codex`, `gemini`, `antigravity`, `pi`, `prime-agent`,
`cursor`, `windsurf`, `vscode`, `zed`, `opencode`, `openclaw`, and `kilocode`; omission or `all`
updates detected clients. Repeat `--client CLIENT` to include several explicit clients, or repeat
`--exclude-client CLIENT` to remove clients from that set. Explicit custom paths are always
included and are not client aliases, so exclusions do not discard them.

The Kilo selector writes `mcp.ai-session-search` into `~/.config/kilo/kilo.jsonc`, which Kilo 7
reads in VS Code, JetBrains and the CLI, and keeps the entry in the VS Code extension's
`mcp_settings.json`, which only older extensions and Kilo 7 inside VS Code read. Both name the
same server, so Kilo loads it once.

Claude Code receives its user MCP registration in `~/.claude.json`. The installer no longer
writes `~/.claude/.mcp.json`: [Claude documents `.mcp.json` at the project root only](https://code.claude.com/docs/en/mcp#mcp-installation-scopes).
Install and uninstall remove aise entries from that former global target while preserving
comments, other servers, and other settings. The post-upgrade refresh moves an existing entry
to `~/.claude.json`, keeping its executable path.

Cursor receives `type: "stdio"` under `mcpServers` in `~/.cursor/mcp.json`, as required by
[its STDIO field reference](https://cursor.com/docs/mcp#stdio-server-configuration). The
post-upgrade refresh adds the field to earlier untyped aise registrations, keeping their
executable path and file comments. Other clients using `mcpServers` keep their own entry format.

Antigravity App/IDE and CLI share the current
`~/.gemini/config/mcp_config.json` while the installer also maintains the two legacy Antigravity
MCP locations for older harness versions; they use distinct skill roots and share managed
`~/.gemini/GEMINI.md` instructions with Gemini. OpenCode uses `mcp.servers.ai-session-search`
with `type: "local"` in `~/.config/opencode/opencode.json`, the layout
[OpenCode 2 reads](https://opencode.ai/docs/mcp-servers/), and a managed block in
`~/.config/opencode/AGENTS.md`. Reinstall moves an entry an earlier aise wrote directly under
`mcp`, which OpenCode 2 ignores.

### Instruction files and hooks

The installer adds managed instruction guidance for Claude, Codex, OpenCode, Gemini, Antigravity,
Pi, and Prime Agent; Gemini and Antigravity share `~/.gemini/GEMINI.md`, while Pi and Prime use
`~/.pi/agent/AGENTS.md` and `~/.prime/agent/AGENTS.md`. It does not install hooks.

Pi 0.99.0 and newer load the local stdio server from `mcpServers` in
`~/.pi/agent/mcp.json` (strict JSON) and receive MCP-first guidance. Existing untouched CLI-only
Pi integrations gain the registration during the post-upgrade refresh. Prime Agent reads
`mcpServers` in `~/.prime/agent/settings.json` (strict JSON), with `type: "stdio"` required for
local servers. It also receives MCP-first guidance and upgrades untouched CLI-only integrations.

### The skill package and its discovery links

The installer installs one `ai-session-search` skill package for detected or explicitly selected
Claude, Codex, Gemini, Antigravity, Pi, and Prime Agent harnesses. `aise` owns the canonical
package under `~/.ai-session-search/skills/`, beside `~/.ai-session-search/config.toml`. That
directory sits beside `~/.claude` and inside no harness, so removing a harness never takes the
package with it.

The `ai-session-search/` package contains general harness guidance in `SKILL.md`, adjacent
`aise-capability.toml` with the deterministic `message-classification` rules executed by
`aise skills corrections`, and three `references/` files: `message-classification.md`,
`recover-prior-work-with-evidence.md`, and `search-costs-and-receipts.md`.

Harness-native discovery links point to the canonical package from `~/.claude/skills/` (Claude
Code CLI/Desktop), `~/.agents/skills/` (ChatGPT Codex desktop, Codex CLI/IDE, and Gemini CLI),
`~/.gemini/config/skills/` (Antigravity App/IDE),
`~/.gemini/antigravity-cli/skills/` (Antigravity CLI), `~/.pi/agent/skills/` (Pi), and
`~/.prime/agent/skills/` (Prime Agent). Pi and Prime also read `~/.agents/skills/`, but their
native entries make explicit installs and lifecycle status independent of Codex detection.

On Windows without symbolic-link privilege, discovery uses real, manifest-owned copies at those
same destinations, on local volumes and network drives. No junction is created. The manifest
records each copy's canonical source in `discovery_copy_source`, its installed harness users,
and every file's byte count and SHA-256. Copies refresh on upgrade, and status reports
`owned copy: configured`, missing files, or modifications. Existing real directories without a
copy record and links pointing elsewhere are preserved; inspect or move them before reinstalling.
A recorded copy stays a copy when Developer Mode is later enabled, so reinstall never leaves a
second skill root. To switch it to a symbolic link, uninstall the skill, enable Developer Mode,
then run `aise integrations install`. Modified copies are preserved on uninstall; inspect or
move them yourself before switching. macOS and Linux keep symbolic-link discovery.

Gemini CLI has read `~/.agents/skills/` since [v0.28.0](https://github.com/google-gemini/gemini-cli/releases/tag/v0.28.0)
([upstream change](https://github.com/google-gemini/gemini-cli/commit/ad8796b02db3cbb34c8318b53b7b0fc5113e264b)).
Its loader retains alias paths and warns when the same name appears at different paths, even
when both links point to one package. Install and the post-upgrade refresh retire an untouched,
aise-owned `~/.gemini/skills/ai-session-search` link or copy; foreign or modified entries stay
in place and are reported. The shared discovery entry, whether a link or an owned Windows copy,
remains until its last installed harness is uninstalled. Older Gemini versions do not discover the
shared skill; their MCP and `GEMINI.md` integrations remain available. Automatic skill installation targets Gemini CLI v0.28.0 and newer.

Pi's and Prime's own CLIs accept a repeatable `--skill PATH`, and their `--no-skills` only
disables discovery, so an explicit path stays active. Selecting several harnesses keeps every
selected discovery directory; shared destinations are deduplicated. Use repeatable
`--skill-root DIR` for one or more exact additional package destinations. Each custom directory
must end in `ai-session-search`; it names a package directory, not a file inside one.

For skill, marketplace, and instruction content, a modified file, an extra user file, an unmanaged
directory, or a retargeted link is preserved and reported. An explicit `aise integrations install`
rewrites the named MCP entry, including customized launch arguments. Pass `--dry-run` to see every
planned write and removal before anything changes.

When symbolic links are available, reinstall replaces a prerelease copied harness package with a
discovery link only when the old copy is provably app-managed and untouched. Recorded Windows
fallback copies retain their mechanism. Uninstall removes a discovery
entry only while it is still the exact link created by `aise`, and retains the canonical package
while another supported harness still links to it. Install, `aise skills update`, and normal
uninstall retire the earlier sibling `corrections` package and its discovery links only when the
ownership manifest, file digests, and exact link targets still match.

Generated guidance introduces the product as **AI Session Search (`aise`)** and walks the
four-step workflow with the MCP tool for each: `list_sessions` for recent sessions by directory or
period, `search_sessions` for a topic, `search_messages` for the exact turn, and `get_session` to
read it. It names the installed skill and the CLI fallback, and the same wording is the MCP
server's `initialize` instructions, including Pi's and Prime Agent's managed blocks.

Claude's imported `AI_SESSION_SEARCH.md` carries an explicit whole-file ownership sentinel, so an
upgrade can replace older aise-owned wording while refusing to overwrite user-owned content.

Published wheels support GIL-enabled CPython 3.12 through 3.14 on
manylinux2014 x86_64/aarch64, macOS x86_64/arm64, and Windows x86_64; they do
not require a local Rust compiler. Git, sdist, and Cargo installations build
native code from source and require Git, Rust 1.89 or newer, and a C compiler
for the target platform, because SQLite is built from bundled C.

## Update and uninstall

Before upgrading an index 1.0.0 uses, **stop running aise processes (restart harnesses)**. 1.1.0
moves the index to generation 6 on first writable open. A newly started 1.0.0 refuses it, but a
1.0.0 process that already has it open can delete the history 1.1.0 keeps from shrunk, rewritten, or
deleted transcripts.

To downgrade, stop every aise process, then:

```bash
set -euo pipefail
# The index 1.1.0 uses, before anything moves.
DB="$(aise config paths --format json | python3 -c 'import json, sys; print(json.load(sys.stdin)["database"])')"
# Refuse every old archive name before moving any file, including dangling symlinks.
for f in "$DB" "$DB-wal" "$DB-shm"; do
  if [ -e "$f.from-1.1.0" ] || [ -L "$f.from-1.1.0" ]; then
    echo "Archive already exists: $f.from-1.1.0" >&2; exit 1
  fi
done
BACKUP="$DB.from-1.1.0"
mkdir "$BACKUP" || exit 1
# A failed move stops the downgrade; keep both locations until it is resolved.
for f in "$DB" "$DB-wal" "$DB-shm"; do
  if [ -e "$f" ]; then mv "$f" "$BACKUP/" || exit 1; fi
done
uv tool install --force 'ai-session-search==1.0.0'   # or your package manager's command below
aise --database "$DB" reindex --full                 # rebuild at the same path from the transcripts
```

Name the path for the rebuild: with the file moved, 1.0.0 could otherwise resolve its default to a
different directory. 1.0.0 loads the config and integration state 1.1.0 leaves. History that only
1.1.0 kept stays in the `$BACKUP` directory. The recipe refuses existing archives before moving
anything; choose a new backup name or preserve the earlier archive elsewhere before retrying.
If a move fails, stop and inspect both locations before proceeding. After upgrading again and
stopping every aise process, move the rebuilt index and its WAL files to a separate backup before
restoring the retained files to their original paths.

Use the same owner for installation, update, and removal. Before removing a
global command, remove its MCP registrations while the command is still
available:

```bash
# Detect the owner, show evidence, and ask before invoking its update command.
aise package update
# Check without invoking a package manager.
aise package check

aise integrations uninstall

# Choose only the commands matching the installation owner or project use.
uv tool upgrade ai-session-search
uv tool uninstall ai-session-search
uv remove ai-session-search
python -m pip uninstall ai-session-search
cargo install ai-session-search --locked   # Cargo upgrades by reinstalling.
cargo uninstall ai-session-search
```

`aise package update --yes` skips the confirmation prompt but still requires
authoritative ownership evidence. The command delegates the replacement to uv, pip, pipx,
Cargo, or Homebrew, so the package manager is what swaps the executable, and then, if that
manager succeeded, runs the new executable's conservative `skills update`. That first runs the
post-upgrade
refresh described below, then visits the detected client roots and any roots recorded in the
install manifest that still exist, custom roots included. It rewrites only unedited aise-owned
files, so a skill you deleted stays deleted, and it configures no new clients and replaces no
executable.

`aise package update` declines to act automatically on a direct URL or source checkout, including
a maintainer checkout installed into a uv tool environment or with `cargo install --path` or
`cargo install --git`, and on an unknown executable. Update a recorded source with its original
workflow.

Upgrading is one command whichever manager owns `aise`, and nothing else needs rerunning: MCP
registrations and aliases name the executable path, not its version. The first command after the
version changes, `aise integrations status` and `aise mcp serve` included, runs a conservative
refresh once. An empty check is also recorded beside the install manifest, so later commands
skip harness discovery until the next version. If the marker cannot be written or a power loss
clears it, the next command repeats the check. The refresh rewrites owned skill files that still
match what aise recorded,
visiting only roots in the install manifest, and replaces an aise instruction block in a harness's CLAUDE.md,
AGENTS.md, or GEMINI.md in place, as long as that block still holds text some release wrote. An
edited file or block is left alone and reported on stderr.

Recognized MCP launch registrations refresh even for OpenCode-only or `--no-skill` installs,
preserving their executable and launch arguments without installing a skill. Automatic migration
leaves a client's configuration unchanged if a duplicate aise server key has an unrecognized
launch contract; `aise integrations status` reports it as stale. Skill and instruction
refresh still require a recorded skill installation. Instruction files added with `--claude-md`,
`--agents-md`, or `--gemini-md` are not visited;
rerun `aise integrations install` for those. Commands that install or remove integrations
themselves skip the refresh. `aise integrations status --format json` reports each integration
with a `current` field for scripts. Turn the automatic refresh off with:

```toml
[integrations]
refresh_after_upgrade = false
```

Stable-release notifications are a separate read-only CLI convenience.
Disable them per invocation with `--skip-release-notification`, by setting
`AI_SESSION_SEARCH_SKIP_RELEASE_NOTIFICATION=1`, or persistently with:

```toml
[release_notifications]
enabled = false
minimum_check_interval_hours = 24
request_timeout_ms = 1000
```

Explicit `aise package check` and `aise package update` remain available when
notifications are disabled. MCP stdio, noninteractive output, and Rust/Python
library calls never perform notification checks.

`aise integrations uninstall` removes owned MCP entries, executable aliases, managed guidance, and managed
skills by default while preserving the `aise` executable. Use `--keep-mcp`, `--keep-aliases`,
`--keep-instructions`, or `--keep-skill` to retain one integration component.
Neither MCP nor package-manager uninstall deletes the index, configuration, or
source session files.

Integration lifecycle operations are `aise integrations install`, `status`,
`uninstall`, and `recover`. The `aise mcp` namespace has one user-facing command, `serve`
(`aise mcp schema-budget` is a hidden maintainer measurement).
`aise integrations install` requires that the running CLI already come from uv, Cargo, pip, or a
verified native archive, and verifies `aise` is on `PATH` before it installs or refreshes MCP
registrations and managed instructions. That keeps an ephemeral `uvx`, source-tree, or Python
interpreter process from being copied and mislabeled as a package-managed installation.

`aise integrations install` is idempotent: rerunning it changes no bytes already current, and
repairs the owned relative `aisearch` and `ai_session_search` symlinks to `aise`, MCP entries,
instruction text, and index freshness. Upgrades do not need it; run it to connect a client
installed since, or to repair what `aise integrations status` reports. It refuses to replace
either alias path when that path is not an owned symbolic link, and `--no-mcp`,
`--no-instructions`, `--no-skill`, or `--no-aliases` omits one integration component.

An ownership marker in `SKILL.md` gates the whole skill directory, so a tree is never left half
overwritten and half refused.
Codex marketplace files and the named marketplace registration have a separate
`codex-marketplace.install-manifest.json` ownership record beside the aise config. Reinstall refuses
to replace edited or unrecorded marketplace content; uninstall preserves that marketplace and its
registration together. Inspect or move the conflicting content before reinstalling.
An unmanaged file at a selected destination stops the entire preflight before MCP, instruction, or
skill files are published, and the error names the conflicting path and the `--skill-root`
alternative.

Install also writes `skill-install-manifest.json` beside your config, recording the path, byte
count, and SHA-256 of every file it wrote, which is how `status` tells an untouched older install
apart from a file you changed. Skill status is one of `configured`,
`outdated, untouched`, `modified or damaged`, `missing`, or `legacy, ownership uncertain`. It never
claims to know whether a change was an intentional edit or corruption, because nothing on disk
carries that intent.

Uninstall removes a skill directory only when every managed file is exactly what install recorded
and nothing else lives in it. Any other state preserves the whole directory and reports each
reason: removing an unchanged `SKILL.md` while leaving your edited `aise-capability.toml` would orphan
your file behind a skill that no longer declares itself. `--force-full-cleanup` deletes everything
under one exact `--skill-root`, including files you wrote; it requires that root, refuses
`--keep-skill`, and never touches your index, cache, or configuration.

Skills participate in the same durable receipt as MCP and instruction edits, and the manifest is
published by that same transaction, so it cannot survive a rollback and claim an install that never
happened.

The `aisearch` and `ai_session_search` links are relative, so moving an intact bin directory
keeps them valid. Unix supports them directly. Windows requires symbolic-link permission (normally Developer Mode or an
elevated process). Install probes that capability before persistent writes. Without it, the
installer skips executable aliases with Developer Mode guidance, while MCP, instructions, and
manifest-owned skill copies remain available. The installer never substitutes copied binaries,
hard links, `.cmd` wrappers, or extra Python console scripts because those create divergent
ownership and update behavior.

For a pip-owned global installation, update with:

```bash
python -m pip install --upgrade ai-session-search
```

For a verified native archive, run its rollback-preserving installer. The installer publishes
`aise-native-install.json` beside the executable; its archive identity and
SHA-256 digest let `aise package status` distinguish this owner from an unknown
standalone binary. Replacement still requires a newly downloaded archive whose
checksums and provenance were verified, `--replace`, and an explicit rollback
backup. If an older ownership receipt exists, its rollback copy is written at
`BACKUP.aise-native-install.json`; restore it together with `BACKUP` so
`aise package status` continues to recognize the prior archive. Do not mix
uv-, Cargo-, pip-, and native-owned executables on one
`PATH`; `aise package status` reports the active executable and every matching
candidate when ownership is unclear.

Keep the managers' bin directories distinct as well. In particular, do not point
`UV_TOOL_BIN_DIR` at a Cargo installation root's `bin` directory or a native
archive destination. Cargo refuses an existing unknown `aise` unless
`--force` is explicit, but `uv tool install --force` can replace an existing
file in its configured bin directory without identifying the previous package
manager. Distinct directories preserve each manager's ownership metadata;
`aise package status` reports every executable on `PATH` and warns that the first one
wins.

## Custom installation locations

Keep executable ownership separate from client configuration. Use the package
manager's supported destination controls, then pass the resulting executable to
`aise integrations install` only when a graphical client cannot resolve it from `PATH`:

```bash
# uv tool environment and executable directory
UV_TOOL_DIR=/custom/uv/tools UV_TOOL_BIN_DIR=/custom/bin \
  uv tool install ai-session-search

# Cargo installation root; the executable is /custom/cargo/bin/aise
cargo install --root /custom/cargo ai-session-search --locked

# Extracted verified native archive (the packaged script is named install.sh)
sh install.sh --bin-dir /custom/bin

# Register that executable with detected clients
/custom/bin/aise integrations install --binary /custom/bin/aise
```

Use the same uv environment variables or Cargo `--root` when upgrading or
uninstalling so the package manager edits the installation it owns. Integration
removal remains `/custom/bin/aise integrations uninstall` and must run before
executable removal. `aise integrations install --help` exposes typed paths for common JSON, VS Code,
Zed, OpenCode, Codex TOML, Claude Markdown, Gemini/Antigravity Markdown,
`AGENTS.md`, and recovery receipt locations; those flags configure
integrations, not package ownership.

Integration destinations follow the harness's environment automatically, including `CODEX_HOME`,
`CLAUDE_CONFIG_DIR`, `GEMINI_CLI_HOME`, the Pi/Prime agent directories, XDG roots, and OpenClaw's
config/state/profile variables. For a persistent unusual location, set a concrete surface's paths
in the aise config:

```toml
[integrations.paths.codex]
mcp_config = "profiles/work/config.toml"
instruction_file = "profiles/work/AGENTS.md"
skill_discovery_roots = ["shared/skills"]

[integrations.paths.openclaw]
mcp_config = "/srv/openclaw/team.json5"
```

Pi and Prime Agent accept `mcp_config` overrides for their strict-JSON MCP files.
Config paths replace automatic endpoints; the existing repeatable CLI path flags add extra targets.
Relative config paths resolve beside the aise config, and skill roots are parent directories under
which aise creates an `ai-session-search` link, or an owned copy on Windows without link
privilege. Install, status, uninstall, and post-upgrade refresh
share these settings. See
[configuration](configuration.md#integration-installer-destinations-and-selectors) for precedence,
supported fields, pinned upstream evidence, and historical-destination limits.

Managed client configurations and MCP initialization use the descriptive
`ai-session-search` server identity and the human-readable title **AI Session Search**, while the
single executable remains `aise`. Reinstall atomically replaces the historical
`ai_session_search` and `aise` registration keys so clients do not load duplicate servers;
uninstall recognizes and removes all three owned keys during migration.

## Install an immutable Git revision

Use a full commit object ID rather than `main`, another branch, a tag, or an
abbreviated hash. A full hash makes the selected source unambiguous and lets pip
avoid extra network work. Replace the example revision below with the commit to
test:

```bash
REPOSITORY_URL=https://github.com/ahundt/ai-session-search
REV=0123456789abcdef0123456789abcdef01234567
```

Install the standalone command with uv:

```bash
uv tool install "ai-session-search @ git+$REPOSITORY_URL@$REV"
```

Run the command ephemerally:

```bash
uvx --from "ai-session-search @ git+$REPOSITORY_URL@$REV" aise --help
```

Add the pinned source to a uv project:

```bash
uv add "ai-session-search @ git+$REPOSITORY_URL@$REV"
```

Install the Python API and command with pip:

```bash
python -m pip install "ai-session-search @ git+$REPOSITORY_URL@$REV"
```

Install the native Rust command:

```bash
cargo install ai-session-search \
  --git "$REPOSITORY_URL" \
  --rev "$REV" \
  --locked
```

Rules for changing the installer, its acceptance tests, and the install documentation are in
[installer and configuration maintainer contracts](maintainer-contracts-for-install-and-config.md).

## Primary references

- uv defines isolated tool ownership, updates, and uninstall in
  [Tools](https://docs.astral.sh/uv/concepts/tools/).
- uv defines `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` in
  [The uv tool directory](https://docs.astral.sh/uv/concepts/tools/#the-uv-tool-directory).
- uv documents Git sources, commit revisions, and `uv add --rev` in
  [Managing dependencies](https://docs.astral.sh/uv/concepts/projects/dependencies/).
- pip documents supported VCS URL forms and recommends full commit hashes in
  [VCS Support](https://pip.pypa.io/en/stable/topics/vcs-support/).
- Cargo defines `cargo install --git` and `--rev` in the
  [`cargo install` reference](https://doc.rust-lang.org/cargo/commands/cargo-install.html).
- Cargo defines package-owned executable removal in
  [`cargo uninstall`](https://doc.rust-lang.org/cargo/commands/cargo-uninstall.html).
- PyPA specifies direct URL requirements such as `name @ URL` in
  [Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/).
- Maturin documents mixed Rust/Python layouts, wheel/sdist builds, and manylinux
  compatibility in the [Maturin user guide](https://www.maturin.rs/).
- PyO3 documents extension-module and stable-ABI distribution in
  [Building and distribution](https://pyo3.rs/latest/building-and-distribution.html).
- RTK documents binary installation followed by its explicit recommended
  integration command in the [RTK README](https://github.com/rtk-ai/rtk#installation).
- Claude Code documents persistent `CLAUDE.md` instructions and imports in
  [How Claude remembers your project](https://code.claude.com/docs/en/memory).
- Codex documents global `~/.codex/AGENTS.md` loading in
  [Custom instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md.md).
- Gemini CLI documents global and hierarchical context loading in
  [Provide context with GEMINI.md files](https://geminicli.com/docs/cli/gemini-md/).
- The MCP lifecycle defines initialization in
  [Lifecycle](https://modelcontextprotocol.io/specification/2024-11-05/basic/lifecycle),
  while Codex documents its use of returned server `instructions` in
  [Model Context Protocol](https://learn.chatgpt.com/docs/extend/mcp.md).
- OpenCode documents its cross-platform global configuration at
  [`~/.config/opencode/opencode.json`](https://dev.opencode.ai/docs/config).
- Kilo documents its MCP configuration in
  [`~/.config/kilo/kilo.jsonc`](https://kilo.ai/docs/automate/mcp/using-in-kilo-code), and its
  [config loader](https://github.com/Kilo-Org/kilocode/blob/b6a49d01c10d7e26c42a8a14b3441b7a1856c04c/packages/opencode/src/kilocode/config/config.ts)
  merges the legacy `mcp_settings.json` only inside VS Code or its daemon.

<!--
SPDX-FileCopyrightText: 2026 Andrew Hundt
SPDX-License-Identifier: Apache-2.0
-->

# Changelog

Notable changes to AI Session Search, newest first.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.1.0] - 2026-12-30

AI Session Search (`aise`) searches and recovers the local history of Claude Code, Claude Desktop,
ChatGPT Codex, Cursor, Antigravity, Pi, Prime Agent, Google AI Studio, and Gemini CLI. 1.1.0 keeps
that history searchable after an agent shortens or rewrites a transcript, returns common searches
sooner, and finds what you typed, including queued prompts and answers. Quit your AI tools before
you upgrade; the first refresh afterwards rereads every transcript.

### Upgrade notes

1. Quit the AI tools that use aise, stop any other `aise` process, then run `aise package update`. A
   1.0.0 process left running can delete history that 1.1.0 keeps. The first command that writes to
   the index converts it to a format that 1.0.0 cannot open.
2. The first refresh rereads every transcript. Other `aise` processes cannot write to the index
   until it finishes.
3. The first `aise` command after the upgrade also moves the MCP entries that aise wrote to where
   each AI tool now reads them. To keep them where they are, set
   `[integrations] refresh_after_upgrade = false` first.
4. If you install with `cargo install`, use Rust 1.89 or newer; 1.0.0 needed 1.88. The prebuilt
   packages need no Rust compiler.
5. If a script reads `aise repeats` output, uses `--role user`, `--path`, or `aise files history`,
   or redirects `aise resume`, check Changed 1 to 5.
6. If an MCP client validates responses against a saved copy of the 1.0.0 output schemas, refresh
   that copy. `search_messages`, `get_session`, `run_skill_capability`, and `get_index_status`
   return new fields that the 1.0.0 schemas reject.
7. If you call the Python or Rust API, check Changed 12 to 16. Both APIs are beta and can change in
   a minor release; the CLI and MCP server are stable.
8. If you ran `aise integrations install` more than once with 1.0.0, it may have set up AI tools you
   do not use. Fixed 5 gives the cleanup steps.
9. To return to 1.0.0, follow the [downgrade
   steps](docs/development/installation.md#update-and-uninstall): stop every `aise` process, move
   the 1.1.0 index files aside, and rebuild a 1.0.0 index from your transcripts. History that only
   1.1.0 kept stays in the files you moved.
10. Optional: run `aise compact` to reclaim unused space in the upgraded index. It needs up to twice
    the index size in temporary disk space, and blocks other writes while it runs.
11. If you ran a 1.1.0 release candidate, see the [release-candidate
    notes](docs/history/changelog-1.1.0-release-candidates.md).

### Highlights

1. Keep your history when an agent rewrites a transcript. After a transcript is shortened,
   rewritten, or replaced, the messages and file edits already in the index stay searchable.
2. Get common searches back sooner. On an index of 250,000 messages,
   `aise messages search error --limit 50` takes 25 ms, down from 956 ms in 1.0.0.
3. Find what you typed. `aise messages search "deploy" --role user` includes prompts you queued
   while the agent worked and answers you gave to its questions, and leaves out text the AI tool
   added.
4. Recover file versions by date. `aise files history src/app.py --since 7d` lists the versions from
   the last seven days. Edits from Gemini CLI, Codex shell `apply_patch` calls, and Prime Agent
   `ipython` calls now appear too.
5. Search sessions that 1.0.0 could not read: Gemini CLI's `.jsonl` sessions, including subagent
   runs, and the `.jsonl.zst` files that Codex compresses sessions into.
6. Connect more AI tools. `aise integrations install` now registers the MCP server with Pi and Prime
   Agent, adds aise to Codex's Plugins list, and writes MCP entries where OpenCode, Zed on macOS,
   Kilo Code, OpenClaw, Claude Code, and Cursor read them.

### Added

1. aise indexes Gemini CLI `.jsonl` sessions and links subagent runs to their parent session; 1.0.0
   read only `.json` files. When Gemini CLI moves a session from `.json` to `.jsonl`, aise keeps one
   session, or warns if it cannot match the two files. `aise resume` prints a `gemini --resume`
   command for a main session when `gemini` is on `PATH` and the recorded project directory exists.
2. aise indexes Codex `.jsonl.zst` sessions, and a session keeps its ID when Codex compresses it. If
   a file fails to decompress, its indexed messages stay and the next refresh tries again.
3. More of each session is searchable: Claude Code attached files, edited snippets, memory and plan
   text, and the contents of invoked skills; files referenced in Gemini CLI prompts; Codex
   compaction summaries; and Pi and Prime Agent branch summaries and compaction prompts.
4. aise indexes more harness notices, the text an AI tool adds to a conversation: Codex instruction
   snapshots and abort notices, and Claude Agent SDK system text. Search them with
   `aise messages search "" --kinds harness-notice`.
5. `aise messages search --session-kinds subagent` searches only subagent sessions, and
   `--parent-session ID` searches only the subagents that one session started. MCP and Python call
   these `session_kinds` and `parent_session_id`. The singular `--kind` and `--session-kind`, and
   Python `kind=` and `session_kind=`, combine with the plural forms.
6. `aise messages get` accepts `--context-before` and `--context-after` around a message, and
   `--kinds` for a range. MCP `get_session` accepts `context_before`, `context_after`, and `kinds`;
   its range reads also accept `role`, `limit`, `offset`, `order`, `since`, `until`, and `when`. Its
   session metadata adds `parent_session_id` and `agent_label`.
7. `aise files history` and `aise files extract` accept `--since`, `--until`, and `--when`.
   `aise files extract --all` accepts `--limit` and `--offset`.
8. `aise list` and `aise search` accept `--offset`. `aise files`, `aise skills corrections`,
   `aise stats`, and `aise repeats` accept `--exclude-session` and `--exclude-path`, and MCP
   classification accepts the same exclusions. MCP `list_sessions` and `search_sessions` accept
   `warnings_only`.
9. An empty message search suggests where else to look: harness notices, tool arguments, or
   recoverable files.
10. `aise show --format json|jsonl|csv|plain` returns transcript text with line counts and states
    whether the text is complete.
11. Each structured message-search hit has a `timestamp`, which is null when unknown. The response
    version stays at 1, so a client that also reads 1.0.0 output must accept a missing `timestamp`.
12. Older Claude Code transcripts do not record who sent a queued message. `--role user` searches
    include those messages. `aise skills corrections` and `aise repeats` leave them out, count them
    in `unattributed_input_count`, and include them with `--include-unattributed-input`. MCP
    `run_skill_capability` and the libraries accept the same option, and SQL rows expose input
    origin and delivery state.
13. `aise doctor` and index-status reports name the record types aise does not recognize, for every
    provider, and the unrecognized attachment types in Claude Code sessions.
14. `aise config check` validates settings without opening the index. `aise doctor` names the config
    file in use, any other config file it found and did not read, and ignored keys with spelling
    suggestions.
15. `aise integrations install` accepts `--harness-home`, `AI_SESSION_SEARCH_HARNESS_HOME`, and
    `[integrations.paths]` destinations. `--no-index-preparation` skips background indexing. For
    Codex, aise installs a local plugin marketplace; reinstalling and uninstalling keep any of its
    files you modified.
16. On Windows without the symbolic-link privilege, install copies the skill instead of linking it,
    and skips the `aisearch` and `ai_session_search` command aliases. Reinstalling refuses to
    overwrite a copy you modified, and uninstalling removes only what aise installed and you did not
    change.
17. Date options accept ISO 8601, compound, and spelled-out durations, open ranges, and a trailing
    named time zone, such as `2026-01-15[Europe/Berlin]`. `aise dates` lists the forms. Structured
    timestamps use UTC `Z`, and human-readable output shows the local offset.
18. Python adds `repeats()`, `vocabulary()`, `query_sql()`, `resume_command()`, `transcript()`,
    `doctor()`, `schema()`, and `run_skill(...)` for classification. Lookup failures and argument
    failures raise different named exceptions. Results support equality and `to_dict()`, paths
    accept `os.PathLike`, and dates accept Python dates and datetimes. See the [library
    guide](docs/development/library-api.md).
19. Python `SessionSearch(index_refresh=...)` sets the refresh policy. With it set, reading an index
    that was never refreshed raises `IndexNotRefreshedError` until you call `prepare_for_read()`.
    `MessageSearchRequest` accepts `query_mode`, which must agree with the method's `query_mode`
    when both are set. Session queries accept offsets and the same scopes as the CLI.
20. Rust adds typed errors and services for read-only SQL, repeat and vocabulary reports, session
    ranking, transcript windows, and resume-command arguments, plus constructors and setters for the
    `#[non_exhaustive]` types. `MessageService::context_resolved` accepts an ID prefix and reports a
    missing session; `context` still takes an exact ID and returns an empty result.
21. Rust `open_strict()` and `open_strict_with_access_inputs()` return `IndexNotRefreshed` on reads
    until the index holds sessions or has completed a refresh. Call `app.index().prepare_for_read()`
    to apply the refresh policy. The existing open methods still read an empty index.

### Changed

1. `--role user`, `aise skills corrections`, and default `aise repeats` select input a person typed,
   as the transcript attributes it. Compared with 1.0.0, results gain queued prompts and interactive
   answers, and lose skill expansions, attached context, and parent history copied into Codex, Pi,
   and Prime Agent forks. For rows by stored role, run `aise db query` with `WHERE role = 'user'`.
2. `aise files history FILE` returns every version; 1.0.0 stopped at 50. Pass `--limit 50` for the
   earlier result.
3. `aise repeats --format json` now returns one report object with the groups under `groups`, and
   `--format jsonl` returns that object on one line. For one group per line, pipe the JSON through
   `jq -c '.groups[]'`.
4. Path filters, exclusions, and access scopes match a directory and everything under it, and treat
   `%` and `_` literally. Windows drive and network-share paths accept either separator and ignore
   ASCII case, and macOS paths ignore ASCII case. On Linux, paths under a directory are now
   case-sensitive, so use the recorded case.
5. `aise resume ID` prints the native resume command without running it when stdin or stdout is
   redirected, even with `--yes`, or when you pass `--dry-run`. To resume, run the printed command,
   from the `cwd` directory if one is shown.
6. Default discovery also reads `~/.gemini/antigravity-ide/brain` and, on macOS,
   `~/.cache/.gemini/tmp`. To keep the 1.0.0 locations, set these in your config file:

   ```toml
   [providers.antigravity]
   paths = ["~/.gemini/antigravity-cli/brain", "~/.gemini/antigravity/brain"]

   [providers.gemini-cli]
   paths = ["~/.gemini/tmp"]
   ```

7. aise ignores most unknown configuration keys; in 1.0.0 one unknown key stopped the config from
   loading. Terminal commands and `aise doctor` name the ignored keys. Tables that restrict access
   or set search policy still reject unknown keys, and `aise config check` rejects them everywhere.
8. Cursor messages take the time of the turn they belong to; 1.0.0 used the file's modification
   time. Date filters can select different Cursor messages after the first refresh. Messages before
   the first recorded time take that first time, or the file's creation time if the transcript
   records none when first indexed.
9. The Gemini CLI skill link moves from `~/.gemini/skills` to the shared `~/.agents/skills`.
   Upgrading moves the link that aise installed; update any script that names the old path.
10. MCP integer arguments with the wrong type or an out-of-range value return an error; 1.0.0
    replaced or dropped them. `null` still means omitted. `get_session` accepts `summary_items` and
    `include` only with `summary=true`.
11. Files that Codex created with Add File are now recovered with a line feed after the last line;
    1.0.0 left it out. Remove it if a script expects the earlier text.
12. Python file queries return every match; 1.0.0 stopped at 50. Pass `request=FileQuery(limit=50)`
    for the earlier page.
13. Python session lists and ranked searches with no limit follow `[search].default_limit`. Pass
    `request=SessionQuery(limit=50)` for the earlier default, or zero for every session.
14. Python and Rust date bounds on file history and reconstruction select edits by time; 1.0.0
    ignored them. Version numbers stay the same. To read the full history as before, omit the date
    bounds. Reading one version returns the last version in the period, requires a zero `limit` and
    `offset`, and rejects an explicit version outside the period.
15. More public Rust structs and enums are `#[non_exhaustive]`. Build them with constructors, or
    with `T::default()` followed by field assignment or `with_*` setters, and add wildcard arms to
    matches. For example, replace a `SearchFilters { ... }` literal with
    `SearchFilters::default().with_path_prefix(dir)`.
16. The Rust crate moves rusqlite from 0.40 to 0.43. Callers of the deprecated `trigram_index`
    helpers must pass a rusqlite 0.43 `Connection`, which the crate re-exports as
    `ai_session_search::rusqlite`.

### Deprecated

Each spelling below still works.

1. `aise planning`: use `aise slash-commands`.
2. `aise repeats --limit N`: use `--max-candidates N` to bound the messages examined, and
   `--max-groups N` to bound the groups returned.
3. `aise repeats --regex`: use `--query-mode regex`.
4. `aise messages timeline --regex PATTERN`: use `--grep PATTERN --query-mode regex`.
5. `aise files cross-ref --pattern PATTERN`: use `aise files cross-ref PATTERN`.
6. `aise show --summary`, `--summary-items`, and `--preview-chars`: use `aise messages evidence ID`
   with `--summary-items` or `--preview-chars`.
7. `aise messages search --include raw_provider_metadata`: use `--include raw-metadata`.
8. `aise skills corrections --limit 0` and `aise skills run --limit 0`: use `--all-results`.
9. MCP `get_session.message_seq`: use `seq`. `response_format=concise|detailed`: use
   `detail=compact|full`. Passing an old name and its replacement with different values fails.
10. Python `search_sessions("")`: use `list_sessions(request)`. `diagnostics()`: use `doctor()`.
    Both emit `DeprecationWarning`.
11. Rust low-level helpers, command-printing functions, compatibility search methods, and selector
    aliases compile with warnings. The library guide lists [each
    replacement](docs/development/library-api.md#deprecated-rust-entry-points).

### Fixed

1. Refresh could lose indexed history, or keep outdated rows, after an AI tool shortened, rewrote,
   or replaced a transcript. It now updates the rows that changed and keeps the rest. While a
   transcript grows, refresh detects a rewrite at the start or in the last 1 MiB already read. After
   a rewrite anywhere else in a growing transcript, run `aise reindex --full`.
2. Claude Code sessions could show the same turn or edit more than once, because aise also indexed
   saved API request copies and repeated records. Each turn now appears once, and a queued prompt
   that was delivered appears once, even if you had cancelled or cleared an earlier copy. Separate
   prompts with the same text stay separate. Tool arguments no longer appear as the assistant's
   words. `aise reindex --full` keeps local-command output and Codex context and abort notices,
   which 1.0.0 deleted, and marks them as harness notices.
3. File history missed file writes and replacements in Gemini CLI sessions, Codex shell
   `apply_patch` calls that succeeded, and Prime Agent `ipython` diffs. It now lists them. An
   `ipython` diff that records only positions appears in the history but cannot be rebuilt into a
   file.
4. `aise integrations install` could write an MCP entry where the AI tool did not read it. It now
   uses the locations and formats that OpenCode, Zed on macOS, Kilo Code, OpenClaw, Claude Code, and
   Cursor read, and keeps your comments and other settings. Entries moved after an upgrade keep
   their executable paths and launch arguments; running the install command yourself resets the
   launch arguments. An entry with the same name that aise does not recognize stays unchanged.
5. Running `aise integrations install` a second time linked the skill into `~/.gemini`, `~/.pi`, and
   `~/.prime` on machines without Gemini, Antigravity, Pi, or Prime Agent. A third run then treated
   those tools as installed, wrote `GEMINI.md` and `AGENTS.md` instructions for them, and registered
   the MCP server for Gemini and Antigravity. Install no longer treats its own skill files as a sign
   that a tool is installed.

   To remove what 1.0.0 set up for tools you do not use:

   ```bash
   aise integrations uninstall --keep-aliases --client gemini --client antigravity --client pi --client prime-agent
   ```

   Leave out the `--client` of any tool you do use. If you do not use Codex, add `--client codex` even
   if it was never installed, because 1.0.0 could record Codex as a user of the shared
   `~/.agents/skills` link and keep the link in place. Uninstalling leaves empty `GEMINI.md` and
   `AGENTS.md` files and settings files that hold only `{"mcpServers": {}}`. Look inside
   `~/.gemini`, `~/.pi`, and `~/.prime`, including hidden files, and remove one only if it holds
   nothing else. Gemini keeps your history and sign-in data in `~/.gemini`, and Antigravity uses
   `~/.gemini/config` and `~/.gemini/antigravity-cli`.
6. MCP entries could omit the `--config`, `--database`, `--cache-dir`, or `--harness-home` you
   installed with, so a restarted MCP server used the default paths. They now keep all four.
   `aise config init`, the refresh after an upgrade, and `aise migrate config --cache-dir` also keep
   the database and cache paths you selected.
7. Rollback of a failed `aise integrations install`, and `aise integrations recover`, could follow a
   parent directory that had been replaced by a link. Both now refuse, and keep the recovery
   receipt. Receipts written by 1.0.0 do not record parent directories, so the check does not cover
   them.
8. A failed file recovery now names the version that blocks it and what is missing.
   `aise files extract FILE --all` still extracts the versions that can be rebuilt. With a date
   filter, sessions with no edit in the period no longer make the file name ambiguous. An edit
   copied into a Codex fork counts once when the fork's parent history is indexed; otherwise the
   copy stays recoverable.
9. Cursor sessions could lose their project directory when its name contained dashes, dots, or
   underscores. They could also drop text around query tags and list file edits from tool calls that
   failed or had no answer. aise now finds those directories, keeps the whole text, and records an
   edit only after the tool call succeeds. If aise cannot tell which directory a session used, it
   leaves the directory unset.
10. `aise doctor` reported all but one file of a Codex thread rewound with `thread/revert` as
    producing no session, and recommended an `aise reindex` that changed nothing. It now counts
    every file of the thread. Refresh also reread the thread's newest file in full after every
    append; it now rereads at most 1 MiB of earlier text and skips unchanged files.
11. aise indexed Antigravity checkpoints, system messages, and error messages as tool results. It
    now indexes checkpoints as compaction records, and the messages as harness notices.
12. Literal and regex searches could miss text in scripts whose letter case SQLite's text index
    handles differently, such as Cherokee, Georgian Mtavruli, Osage, Adlam, and dotted capital `İ`.
    Searches now find it.
13. Results with the same sequence number or timestamp could change order between searches. Their
    order is now stable, and context keeps separate messages that share a sequence number.
14. When two transcript paths normalized to the same stored path, aise skipped one without saying
    so. It now warns and asks you to rename one.

### Performance

1. Literal and regex searches of message text with `--limit` stop as soon as the page is full when
   many messages could match. On an index of 250,000 messages on an Apple silicon Mac, with the same
   results as 1.0.0, `aise messages search error --limit 50` went from 956 ms to 25 ms, and
   `aise messages search "permission denied" --limit 50` from 293 ms to 96 ms. Searches do not stop
   early when they filter by role, `--kinds`, provider, tool, or path, exclude sessions, or use
   `--match-window latest`.
2. Fuzzy message search from the CLI takes about 30% less time on a small index: 19 to 21 ms with
   4,096 messages, down from 27 to 30 ms. With 250,000 messages it takes about as long as in 1.0.0.
   The ranking is unchanged.

### Security

1. `serde_json` 1.0.157 fixes RUSTSEC-2026-0650: a crafted transcript record could overflow the
   stack while aise indexed it. The update also covers RUSTSEC-2026-0649 and RUSTSEC-2026-0659,
   which need code paths aise does not use.
2. Bundled SQLite 3.54.1 fixes RUSTSEC-2026-0459, which could expose process memory when a database
   was opened beside a crafted write-ahead-log file with a different page size.
3. `rmcp` 3.10.0 includes the fix for RUSTSEC-2026-0462, unlimited memory use in an HTTP client.
   aise does not build that client, so 1.0.0 was not exposed.
4. `url` 2.5.9 fixes RUSTSEC-2026-0592, a stack overflow in `Url::origin()` on nested `blob:` URLs.
   aise never calls `origin()`, so 1.0.0 was not exposed.
5. The prebuilt packages and `cargo install ai-session-search --locked` include these versions. A
   Rust project that depends on the crate keeps the versions in its own `Cargo.lock` until you run
   `cargo update -p serde_json -p rmcp -p url`.

### For contributors

1. `deny.toml` records RUSTSEC-2026-0543, which reports `chrono` as unmaintained. The advisory lists
   no vulnerability and no patched version, and aise, `rmcp`, `rusqlite`, `schemars`, and `edtf` use
   `chrono`.
2. The Rust crates no longer declare `package.homepage`, which repeated `package.repository` and
   makes Cargo 1.100 warn on every build.
3. `Cargo.lock` moves `serde`, `serde_core`, and `serde_derive` to 1.0.230 and `pin-project-lite` to
   0.2.19, because their earlier versions were yanked and `cargo install ai-session-search --locked`
   warned about them.

## [1.0.0] - 2026-11-05

1.0.0 is the first stable release of AI Session Search. `aise` parses nine AI coding-agent session
formats into one index and searches it from the command line, a Rust crate, a Python package, or
an MCP server.

Stable release based on 1.0.0rc4, with the dependency updates under Security below. The notes for
the four release candidates, 1.0.0rc1 to 1.0.0rc4, are in
[docs/history/changelog-1.0.0-release-candidates.md](docs/history/changelog-1.0.0-release-candidates.md).

### Highlights

1. Search every agent's history from one index: Claude Code, Claude Desktop, ChatGPT Codex,
   Cursor, Antigravity, Pi, Prime Agent, Google AI Studio, and Gemini CLI, on macOS, Linux, and
   Windows. `aise messages search "permission denied"` finds the turn across all of them.
2. Get back a file an agent overwrote. `aise files history src/app.py` lists every version in the
   index, and `aise files extract src/app.py --restore` writes one to a collision-safe
   `.recovered` sibling.
3. See why a run stopped. Stop-hook feedback, PreToolUse blocks, local-command caveats and task
   notifications stay out of ordinary results, so `aise messages search "" --kinds harness-notice`
   asks for them.
4. Let your coding agent do the searching. `aise integrations install` registers an MCP server
   with every harness it finds, so Claude Code can answer "which version of this file did you
   write before the refactor?" mid-conversation.

### Changed

1. `cargo install ai-session-search --locked` installs a published stable version, and the
   documented command drops `--version '^1.0.0-rc'`. While crates.io held only candidates a bare
   install reported ``could not find `ai-session-search` in registry `crates-io` with version
   `*` ``, because `cargo install` takes a pre-release only when a requirement asks for one.

### Security

1. Update the TLS stack behind the `release-check` feature: `rustls` 0.23.45 to 0.23.46
   (RUSTSEC-2026-0346, RUSTSEC-2026-0347, RUSTSEC-2026-0348), `rustls-webpki` 0.103.14 to 0.103.16
   (RUSTSEC-2026-0382), and `webpki-roots` 1.0.9 to 1.0.10 (RUSTSEC-2026-0381). The two webpki
   advisories concern certificate paths through distrusted emSign intermediates. These crates
   reach aise only through `ureq`, which reads the released version for `aise package check` and
   for the once-a-day notification that follows ordinary interactive CLI output. MCP servers and
   library calls never make that request, and `[release_notifications] enabled = false` stops it.
2. Update `tokio` 1.53.1 to 1.53.3 for RUSTSEC-2026-0386, which reports that `AsyncFd::new` and
   its related constructors violate I/O safety. `AsyncFd` lives behind tokio's `net` feature,
   which this crate does not enable, so the unsound constructors were not reachable here.

### For contributors

1. A release starts at the "Before tagging, confirm" list in `RELEASING.md` rather than at the
   tag, and the maintainer skill works through that list item by item and records each result.
2. CI now also runs on a daily schedule. Its `licenses` job runs `cargo deny check advisories`,
   whose verdict depends on the advisory database rather than on this repository, so a new entry
   against an unchanged lockfile used to be noticed only when someone pushed.
3. The `rust-portability` job builds with `-D warnings`, so a `#[cfg(unix)]`-only item that sits
   unused on Windows now fails the job. Clippy runs on Linux alone, where every such item is
   live, so this job is the only place the class appears.
4. Fix nine Windows-only findings under that enforcement, in `integrations.rs`,
   `update.rs`, `executable_alias.rs`, `durable_path.rs`, `analysis_publication.rs`, and the
   process-lifecycle tests: four unused imports, an unused match binding, a misplaced test
   binding, and two helpers now gated to match their unix-only callers. The ninth, the Windows
   `create_directory_symlink`, is marked `#[expect(dead_code)]`, which records that no Windows test
   exercises a symlinked skill root and fails the build if one is added.
5. The public Rust API no longer carries command-line plumbing. `analytics::run_vocab`,
   `run_repeats`, `run_stats`, `run_planning`, `mcp_schema_budget::run`, and
   `sql_query::schema_path`, with the five argument structs the first five take, are now
   `pub(crate)` — eleven items. Each took clap-derived arguments and returned `Result<()>` after
   printing to stdout, so none was usable from a library, and none had a caller outside the crate.
6. The argument structs that stay reachable, `DateRange` and `DbSchemaArgs` among them,
   carry `#[non_exhaustive]`, so adding a command-line flag stays additive instead of breaking a
   crate that constructs one. The configuration structs were frozen this way before 1.0.0rc3 and
   this class was missed then. `DateRange` keeps its `Default`, which is how the Python binding
   and any other caller build one.

[Unreleased]: https://github.com/ahundt/ai-session-search/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/ahundt/ai-session-search/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ahundt/ai-session-search/compare/v1.0.0rc4...v1.0.0

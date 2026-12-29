<!--
SPDX-FileCopyrightText: 2026 Andrew Hundt
SPDX-License-Identifier: Apache-2.0
-->

# Changelog

Notable changes to AI Session Search, newest first.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.1.0] - 2026-12-29

1.1.0 keeps indexed history when an agent shortens or rewrites a transcript, finds what a person
typed whichever role the harness stored it under, and recovers file versions by date. It indexes the
`.jsonl` sessions that Gemini CLI writes and the rollouts that Codex compresses, and it registers
its MCP server with Pi and Prime Agent. The first refresh after upgrading reparses every transcript.

If you used a release candidate, see [what changed in
each](docs/history/changelog-1.1.0-release-candidates.md).

### Upgrade notes

1. Stop every running aise process, including MCP servers, before upgrading. The first writable open
   promotes the index to generation 6. A 1.0.0 process started afterwards refuses that index, but a
   1.0.0 process already running can still delete archived history.
2. The first refresh after upgrading reparses every transcript and holds the index writer lock while
   it runs.
3. Update scripts that read `aise repeats` output: JSON and JSONL now return one report object with
   the groups under `groups`. Changed 1 to 5 also affect scripts: which messages `--role user`
   selects, the default extent of `aise files history`, path matching, and `aise resume` without a
   terminal.
4. If an MCP client validates responses against a saved copy of the 1.0.0 output schemas, refresh
   that copy. `search_messages`, `get_session`, `run_skill_capability`, and `get_index_status`
   return new fields that the 1.0.0 schemas reject.
5. The CLI and MCP server are stable. The Rust and Python APIs are beta and can change in a minor
   release; Changed 3 and 12 to 15 list what callers need to edit.
6. If you ran `aise integrations install` more than once with 1.0.0 or a 1.1.0 release candidate, it
   may have set up harnesses you do not use. Fixed 11 gives the cleanup steps.
7. To downgrade, stop every aise process, move the index and its `-wal` and `-shm` files aside,
   reinstall 1.0.0, and rebuild the index from the source transcripts. History that only 1.1.0 kept
   stays in the files you moved. Follow the
   [downgrade steps](docs/development/installation.md#update-and-uninstall), which name the index
   path so that 1.0.0 rebuilds in the same place.
8. Optional: an upgraded index can keep unused pages. `aise compact` reclaims them by rewriting the
   database under the writer lock, and needs up to twice the index size in temporary disk space.

### Highlights

1. History survives a rewritten transcript. When a harness shortens, rewrites, or replaces a
   transcript file, refresh keeps the messages and file edits already in the index. Fixed 1 states
   the limits.
2. Search sessions that 1.0.0 could not read: Gemini CLI's `.jsonl` sessions, including its subagent
   runs, and the `.jsonl.zst` rollouts that Codex compresses.
3. Get common searches back sooner. On an index of 250,000 messages,
   `aise messages search error --limit 50` takes 25 ms where 1.0.0 took 956 ms. Performance 1 has
   the details.
4. Find what you typed. `aise messages search "deploy" --role user` and `aise skills corrections`
   return input a person typed, including queued prompts and interactive answers that a harness
   stored under another role. Skill expansions, attached context, and history copied into Codex, Pi,
   and Prime Agent forks are left out.
5. Recover file versions by date. `aise files history src/app.py --since 7d` lists the versions
   edited in the last seven days. Without `--limit` it lists every version, where 1.0.0 stopped at
   50 versions. Gemini CLI file writes, Codex shell `apply_patch` calls, and Prime Agent `ipython`
   diffs now appear in file history.
6. Use aise from more agents. `aise integrations install` now registers the MCP server with Pi and
   Prime Agent, where 1.0.0 installed only the skill and instructions, and adds aise to Codex's
   Plugins list. It also writes MCP entries where OpenCode, Zed on macOS, Kilo Code, OpenClaw,
   Claude Code, and Cursor read them.

### Added

1. Gemini CLI `.jsonl` sessions are indexed; 1.0.0 read only `.json` files. When Gemini CLI moves a
   session from JSON to JSONL, aise keeps it as one session with its edits and original input, or
   warns if it cannot match the two files. Subagent runs link to their parent session. `aise resume`
   prints a `gemini --resume` command for a main session when `gemini` is on `PATH` and the recorded
   project directory exists.
2. Codex's compressed `.jsonl.zst` rollouts are indexed, and a session keeps its identity when Codex
   compresses its transcript. If a rollout fails to decompress, its indexed messages stay and the
   next refresh retries it.
3. More of each session is searchable: Claude Code attached files, edited snippets, memory and plan
   text, and the contents of invoked skills; files referenced in Gemini CLI prompts; Codex
   compaction summaries; and Pi and Prime Agent branch summaries and compaction prompt state.
4. More harness notices, the text a harness injects into a conversation, are indexed: Codex
   instruction snapshots and abort notices, and Claude Agent SDK system text. Find them with
   `--kinds harness-notice`.
5. `aise doctor` and index-status reports name the record types aise does not recognize, for all
   nine providers. Claude Code reports also name attachment types.
6. Older Claude Code transcripts do not record who sent a queued message. `--role user` searches
   include those messages. `aise skills corrections` and `aise repeats` leave them out, report how
   many in `unattributed_input_count`, and include them with `--include-unattributed-input`. MCP
   `run_skill_capability` and the libraries accept the same option, and SQL rows expose input origin
   and delivery state.
7. `aise list` and `aise search` accept `--offset`. `aise files history` and `aise files extract`
   accept `--since`, `--until`, and `--when`, and `aise files extract --all` accepts `--limit` and
   `--offset`. File commands, corrections, stats, repeats, and MCP classification accept session and
   path exclusions.
8. Message search accepts `--session-kinds` (alias `--session-kind`) and `--parent-session`; MCP and
   Python call them `session_kinds` and `parent_session_id`. A parent selects its direct children,
   even when the parent's own row is absent. `--kind` and `--session-kind` combine their values with
   those of the plural spellings, and Python `kind=` and `session_kind=` combine with `kinds=` and
   `session_kinds=` the same way.
9. `aise show --format json|jsonl|csv|plain` returns transcript text with line counts and
   completeness. Each structured message-search hit adds `timestamp`, which is null when unknown;
   the response version stays at 1, so a client that also reads 1.0.0 output must accept its
   absence.
10. `aise messages get` accepts `--context-before` and `--context-after` around a message, and
    `--kinds` for a range. MCP `get_session` accepts the same as `context_before`, `context_after`,
    and `kinds`, and its range reads also accept `role`, `limit`, `offset`, `order`, `since`,
    `until`, and `when`. Its session metadata includes `parent_session_id` and `agent_label`. MCP
    `list_sessions` and `search_sessions` accept `warnings_only`.
11. The Rust crate adds typed errors and services for read-only SQL, repeat and vocabulary reports,
    configured session ranking, transcript windows, and resume-command arguments, with request
    constructors and setters for the non-exhaustive types. With `open_strict()` or
    `open_strict_with_access_inputs()`, reads return `IndexNotRefreshed` until the index holds
    sessions or has completed a refresh; call `app.index().prepare_for_read()` to apply the refresh
    policy. The existing open methods still read an empty index. `MessageService::context_resolved`
    adds prefix lookup and a missing-session error, while `context` keeps exact-ID lookup and an
    empty result for a missing session.
12. The Python package adds `repeats()`, `vocabulary()`, `query_sql()`, `resume_command()`,
    `transcript()`, `doctor()`, `prepare_for_read()`, `SessionSearch.schema()`, and `run_skill(...)`
    for classification. `SessionSearch(index_refresh=...)` sets the refresh policy; with it set,
    reading an index that has never been refreshed raises `IndexNotRefreshedError` until you call
    `prepare_for_read()`. `MessageSearchRequest` accepts `query_mode`, which must agree with the
    method's `query_mode` when both are set. Named exceptions distinguish lookup failures from
    argument failures, and typed values support equality, representations, and `to_dict()`. Paths
    accept `os.PathLike`, dates accept Python dates and datetimes, and session queries accept
    offsets and shared scopes. See the [library guide](docs/development/library-api.md).
13. `aise integrations install` accepts `--harness-home`, `AI_SESSION_SEARCH_HARNESS_HOME`, and
    `[integrations.paths]` destinations, and `--no-index-preparation` skips background indexing. The
    Codex plugin comes from a marketplace that aise installs; reinstalling and uninstalling keep any
    marketplace file you modified.
14. On Windows without the symbolic-link privilege, install copies the skill instead of linking it
    and skips executable aliases. Reinstalling refuses to overwrite a copy you modified, and
    uninstalling removes only unmodified copies and links that aise owns.
15. `aise config check` validates settings without opening the index. Doctor and index status report
    ignored keys with spelling suggestions, and doctor names the config file it selected and any
    config files in discovery locations that it did not read.
16. Durations accept ISO 8601, compound, and spelled-out forms. Date ranges accept open intervals
    and a trailing named time zone, such as `2026-01-15[Europe/Berlin]`. Structured timestamps use
    UTC `Z`, and human-readable output shows the local offset.

### Changed

1. `aise repeats --format json` returns one report object with the groups under `groups`, and
   `--format jsonl` returns that object on one line. To read groups as before, select `.groups` from
   JSON, or pipe JSON through `jq -c '.groups[]'` for one group per line.
2. `--role user`, `aise skills corrections`, and default `aise repeats` select input a person typed,
   as the transcript attributes it, including input stored under another role, and exclude generated
   text and mirrors (provider-recorded copies of an earlier input). Compared with 1.0.0, results can
   gain queued prompts and interactive answers and lose skill expansions, attached context, and
   parent history copied into Codex, Pi, and Prime Agent forks. Omit `--role` to search stored text
   from every role except harness notices, which need `--kinds harness-notice`, or run
   `aise db query` with `WHERE role = 'user'` for rows by stored role.
3. `aise files history FILE` returns every version by default; 1.0.0 stopped at 50. Pass
   `--limit 50` for the earlier extent. Python file queries also default to every match instead of
   50; pass `request=FileQuery(limit=50)` for the earlier page.
4. Path filters, exclusions, and access scopes match a directory and its descendants at path
   component boundaries, and treat `%` and `_` literally. Windows drive and UNC (network share)
   paths accept either separator and ignore ASCII case. macOS also ignores ASCII case for Unix-style
   paths, including the directory itself. On other systems Unix-style paths are case-sensitive,
   unlike 1.0.0 descendant matching, so use the recorded case there.
5. When stdin or stdout is redirected, `aise resume ID` prints the native resume command and exits
   without running it, even with `--yes`. `--dry-run` does the same in a terminal. To resume, run
   the printed command, from the `cwd` directory if one is shown.
6. Default discovery also reads `~/.gemini/antigravity-ide/brain` and, on macOS,
   `~/.cache/.gemini/tmp`. To keep the 1.0.0 roots, set `[providers.antigravity]`
   `paths = ["~/.gemini/antigravity-cli/brain", "~/.gemini/antigravity/brain"]` and
   `[providers.gemini-cli]` `paths = ["~/.gemini/tmp"]`.
7. Cursor messages take the time of the turn they belong to instead of the file modification time.
   Messages before the first recorded time take that first time, or the file's time if the
   transcript records none when it is first indexed. Date filters can select different rows after
   the first refresh.
8. Codex Add File extraction keeps the final line feed on each added line, converts Windows line
   endings to line feeds, and leaves a zero-line addition empty. Remove the final line feed if an
   older consumer requires it to be absent.
9. Unknown ordinary configuration keys are reported and ignored instead of stopping the config from
   loading; tables that restrict access or set search policy stay strict. Run `aise config check` to
   reject unknown keys. Upgrading keeps an existing config without adding active keys, install
   records keep unknown fields, and migration recovery rejects receipt formats it does not support.
10. MCP integer arguments that 1.0.0 defaulted or discarded when they had the wrong type or were out
    of range now return an argument error. `null` still means omitted. `get_session` rejects
    `summary_items` and `include` on focused or range reads; omit those summary-only options there.
11. The Gemini CLI skill link moves from `~/.gemini/skills` to the shared `~/.agents/skills`.
    Upgrading moves the link that aise installed; update any script that names the old path.
12. Library date bounds on file history and reconstruction select edits by timestamp; 1.0.0 ignored
    them. Reconstruction replays earlier edits before selecting versions, so version numbers stay
    the same. Reading one version returns the last version in the period, requires a zero `limit`
    and `offset`, and rejects an explicit version outside the period. Reading several versions pages
    after replay. Omit the date bounds and pass zero `limit` and `offset` for the earlier unfiltered
    extent.
13. Python session lists and ranked searches with no limit follow `[search].default_limit`. Pass
    `request=SessionQuery(limit=50)` for the earlier default, or zero for every session.
14. More public Rust structs and enums are `#[non_exhaustive]`. Build them with constructors, or
    with `T::default()` followed by field assignment or `with_*` setters, and add wildcard arms to
    matches on the enums. For example, replace a `SearchFilters { ... }` literal with
    `SearchFilters::default().with_path_prefix(dir)`.
15. The rusqlite binding moves from 0.40 to 0.43. Rust callers of the deprecated `trigram_index`
    helpers must pass a rusqlite 0.43 `Connection`, which the crate re-exports as
    `ai_session_search::rusqlite`.

### Deprecated

Each deprecated spelling still works. Use the replacement named in each item.

1. `aise planning`: use `aise slash-commands`.
2. `aise repeats --limit N`: use `--max-candidates N` to bound the messages examined, and
   `--max-groups N` to bound the groups returned. `aise repeats --regex`: use `--query-mode regex`.
3. `aise messages timeline --regex PATTERN`: use `--grep PATTERN --query-mode regex`.
4. `aise files cross-ref --pattern PATTERN`: use `aise files cross-ref PATTERN`.
5. `aise show --summary`, `--summary-items`, and `--preview-chars`: use `aise messages evidence ID`
   with `--summary-items` or `--preview-chars`.
6. `aise messages search --include raw_provider_metadata`: use `--include raw-metadata`.
   Classification `--limit 0`: use `--all-results`.
7. MCP `get_session.message_seq`: use `seq`. `response_format=concise|detailed`: use
   `detail=compact|full`. Passing an alias and its replacement with different values fails.
8. Python `search_sessions("")`: use `list_sessions(request)`. `diagnostics()`: use `doctor()`. Both
   emit `DeprecationWarning`.
9. Rust low-level helpers, command-printing functions, compatibility search methods, and selector
   aliases compile with warnings; the library guide's
   [replacement table](docs/development/library-api.md#deprecated-rust-entry-points) names each
   replacement.

### Fixed

1. A transcript that a harness shortened, rewrote, or replaced could lose indexed history or leave
   stale rows. Refresh now reconciles the matching rows and keeps archived messages and file edits,
   including when a replacement has the same size and time but a different file identity. While a
   transcript grows, refresh notices a rewrite at its start or in the last 1 MiB it had read. After
   a rewrite anywhere else in a growing transcript, run `aise reindex --full`.
2. When two source file names normalized to the same stored path, discovery skipped one silently. It
   now warns, and says to rename the files so that both can be indexed.
3. Saved Claude Code API request copies and repeated record identities could add duplicate turns and
   edits; they no longer do. A queued submission delivered by attachment or after dequeue appears
   once, including after it is cancelled or cleared, while separate submissions of the same text
   stay distinct. Tool arguments no longer also appear as assistant prose, and a full reindex
   reclassifies harness notices instead of deleting them.
4. Cursor could miss project directories whose names contain dashes, dots, or underscores, drop text
   around query tags, and list file edits from failed or unanswered tool calls. It now resolves the
   existing directory entries, keeps the whole text, and records an edit only after a correlated
   result without `is_error: true`. A query wrapper around a whole turn marks human input; a literal
   query tag does not. When workspace resolution is ambiguous, unreadable, or over budget, the
   directory stays unset.
5. File writes and replacements in Gemini CLI sessions, successful Codex shell `apply_patch` calls,
   and Prime Agent `ipython` diffs were missing from file history; they are recorded now. Positional
   `ipython` diffs stay non-replayable.
6. Antigravity checkpoints were indexed as tool results, as were its system and error messages.
   Checkpoints are now compaction records, and the messages are harness notices.
7. Literal and regex search could miss messages containing letters whose case SQLite's text index
   folds differently, such as Cherokee, Georgian Mtavruli, Osage, Adlam, and dotted capital `İ`.
   They are found now. Rows with tied sequence or timestamp keys keep a stable order, merged context
   keeps distinct rows that share a sequence number, and appends continue after the highest stored
   sequence.
8. A failed file recovery now names the version that blocks it and the information that is missing.
   `aise files extract FILE --all` still extracts the versions that can be rebuilt. Extraction
   scoped by date ignores sessions with no edit in the period before checking for ambiguity. An edit
   copied into a Codex fork counts once only when an equivalent edit is kept in its indexed
   ancestry; otherwise the copy stays recoverable.
9. MCP registrations could be written where a client did not read them. Install now uses the
   locations and formats that OpenCode, Zed on macOS, Kilo Code, OpenClaw, Claude Code, and Cursor
   read, keeping JSONC and JSON5 comments and unrelated settings. The first ordinary command after
   upgrading moves the entries it recognizes as its own, keeping executable paths and launch
   arguments; `[integrations] refresh_after_upgrade = false` turns this off. An explicit install
   regenerates launch arguments, and an entry with the same name that aise does not recognize stays
   unchanged.
10. A restarted MCP client could lose explicit app or harness paths; registrations now keep them.
    Config initialization, the refresh after a package update, and `aise migrate config --cache-dir`
    keep the selected database and cache paths. Install rollback and recovery refuse to follow a
    parent directory replaced by a link and keep the recovery receipt; receipts from earlier
    releases do not record parent locations, so they cannot detect that replacement.
11. A second `aise integrations install` linked the skill into `~/.gemini`, `~/.pi`, and `~/.prime`
    on machines without Gemini, Antigravity, Pi, or Prime Agent, creating those directories. A third
    run then treated those harnesses as installed: it wrote `GEMINI.md` and `AGENTS.md` instructions
    for them and registered the MCP server for Gemini and Antigravity, and in the 1.1.0 release
    candidates also for Pi and Prime Agent. Install no longer treats the skill files it placed as a
    sign that a harness is present, so running it again does not add harnesses you do not have.
    Status, uninstall, and `aise skills update` still find the skill links that earlier releases
    placed.

    To remove what an earlier release set up for harnesses you do not use, run
    `aise integrations uninstall --keep-aliases` with a `--client` for each of them (`codex`,
    `gemini`, `antigravity`, `pi`, `prime-agent`). Pass `codex` if you do not use Codex, even if it
    was never installed: earlier releases could record it as a user of the shared `~/.agents/skills`
    link, which keeps that link in place. Inspect any remaining directories, including hidden files,
    and back up anything you want to keep. Remove only empty directories you no longer use. Pi and
    Prime Agent use `~/.pi` and `~/.prime`. Gemini keeps history, sign-in data, settings and skills
    in `~/.gemini`. Antigravity also uses `~/.gemini/config` and `~/.gemini/antigravity-cli`. Leave
    shared directories in place.
12. A Codex thread rewound with `thread/revert` is kept in several
    `rollout-<time>-<thread>_<rollout>.jsonl` files. `aise doctor` reported all but one of them as
    producing no session, said their content was missing from search results, and recommended an
    `aise reindex` that left the count unchanged; it now counts every rollout of the thread as
    indexed. Refresh reread the whole newest rollout of such a thread after every append; an
    ordinary append now rereads at most 1 MiB of earlier text, and refresh skips the thread's
    unchanged rollouts.
13. Empty message-search results suggest other places to look: harness notices, tool arguments, and
    recoverable files.

### Performance

1. Oldest-first literal and regex searches with a limit stop once the page is full when many
   messages could match, and literal matching skips text that cannot begin a match. On an index of
   250,000 messages on an Apple silicon Mac, with the same results,
   `aise messages search error --limit 50` went from 956 ms to 25 ms, and
   `aise messages search "permission denied" --limit 50` from 293 ms to 96 ms. Searches that filter
   by role, message class, provider, tool, or path do not stop early.
2. Fuzzy message search from the CLI takes about 30% less time on a small index: 27 to 30 ms before
   and 19 to 21 ms now with 4,096 messages. With 250,000 messages it takes about as long as before.
   It still scores every eligible message and ranks by the same rules.

### Security

1. `serde_json` moves from 1.0.151 to 1.0.157 for RUSTSEC-2026-0650, RUSTSEC-2026-0649, and
   RUSTSEC-2026-0659. aise enables serde_json's `raw_value` feature and parses transcripts it did
   not write, so a crafted record could bypass the 128-level nesting limit and overflow the
   indexer's stack (RUSTSEC-2026-0650). RUSTSEC-2026-0649, invalid JSON in a `RawValue` taken from a
   `serde_json::Map`, needs a deserialization path aise does not use. RUSTSEC-2026-0659, undefined
   behavior when JSON text is deserialized into a map with `bool` keys, needs a type aise does not
   deserialize.
2. Bundled SQLite 3.54.1 fixes RUSTSEC-2026-0459, which could expose process memory when a database
   was opened beside a crafted write-ahead-log file with a different page size.
3. `rmcp` moves from 3.4.0 to 3.10.0, which includes the fix for RUSTSEC-2026-0462. Building from
   source now requires Rust 1.89 or newer, up from 1.88; prebuilt CLI and MCP installations need no
   Rust compiler.
4. `url` moves from 2.5.8 to 2.5.9 for RUSTSEC-2026-0592, a stack overflow in `Url::origin()` on
   nested `blob:` URLs. aise parses URLs in transcripts and MCP root URIs but never calls
   `origin()`, so earlier releases were not exposed.

### For contributors

1. `deny.toml` records RUSTSEC-2026-0543, which reports `chrono` as unmaintained. The advisory lists
   no vulnerability and no patched version, and `chrono` stays a dependency of aise's date handling,
   `rmcp`, `rusqlite`, `schemars`, and `edtf`.
2. The Rust crates no longer declare `package.homepage`, which repeated `package.repository` and
   makes Cargo 1.100 warn on every build.
3. `Cargo.lock` moves `serde`, `serde_core`, and `serde_derive` from the yanked 1.0.229 to 1.0.230,
   and `pin-project-lite` from the yanked 0.2.17 to 0.2.19, so
   `cargo install ai-session-search --locked` prints no yanked-package warnings.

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

# Releasing AI Session Search

This is the complete release procedure and the only document a release has to follow.
Work down it in order: set the version, pass the gate, finish
["Before tagging, confirm"](#local-gate), tag, then approve each protected environment.

| Document | When |
| --- | --- |
| **This file** | Running a release. Every step and pre-tag obligation is here. |
| [Releasing: design decisions behind the machinery](docs/development/releasing-design-decisions.md) | Changing how packaging or publishing works, or asking why a rule here exists. Never required to run a release. |

Nothing in this file authorizes a tag, push, registry publication, trusted-publisher
registration, or GitHub release: those are maintainer actions taken through the protected
environments named below.

Run every command from the monorepo root. The Rust workspace is canonical; the Python
distribution contains the typed PyO3 adapter and compatibility API. Never rebuild between
verification and publication.

## Release identity

One release has one identity, spelled the way each ecosystem requires:

| Release | Python and Git tag (PEP 440) | Cargo (SemVer) |
| --- | --- | --- |
| Release candidate N of X.Y.Z | `X.Y.ZrcN`, tag `vX.Y.ZrcN` | `X.Y.Z-rc.N` |
| Final X.Y.Z (including patch releases) | `X.Y.Z`, tag `vX.Y.Z` | `X.Y.Z` |

`rust/ai-session-search-core/src/release-phases.txt` lists how each pre-release phase (alpha, beta,
rc) is spelled in the Cargo and Python forms; `scripts/release_versions.py` and `update.rs` both
read it. Preparing a
release means setting all nine declarations to the new version, then running
`cargo update --workspace` and `uv lock` so both lockfiles record it (the gate's lockfile checks
fail otherwise), in one commit, and tagging that commit. The consumer crate stays unpublished at `0.0.0`; only its requirement on the released
core crate carries the release version:

| Location | Field |
| --- | --- |
| `pyproject.toml` | `project.version` |
| `server.json` | server and package versions (Cargo/SemVer spelling) |
| `rust/ai-session-search-core/Cargo.toml` | `package.version` |
| `rust/ai-session-search-python/Cargo.toml` | `package.version` |
| `rust/ai-session-search-python/Cargo.toml` | `dependencies.ai-session-search.version` |
| `tests/rust-api-consumer/Cargo.toml` | `dependencies.ai-session-search.version` |
| `skills/ai-session-search/SKILL.md` | `metadata.version` |
| `rust/ai-session-search-core/skills/ai-session-search/SKILL.md` | `metadata.version` |
| `docs/development/library-api.md` | the `ai-session-search = { version = "…" }` snippet |

Cargo resolves a stale `X.Y.Z-rc.N` requirement against a newer core crate without complaint,
so `cargo check --locked` cannot report either dependency drifting. The metadata gate is the
only check that does; run it before creating a tag:

```bash
uv run python -m scripts.verify_release_metadata --tag vX.Y.ZrcN
```

What is published is recorded by the registries and by `git tag`, never by this file: `git tag
--list 'v*'`, `https://crates.io/crates/ai-session-search`, and
`https://pypi.org/project/ai-session-search/`. The working tree declares the next release in
the nine locations above.

## Toolchain and compatibility

Releases require Rust at or above the workspace `rust-version` (1.89 at the time of writing;
`Cargo.toml` is authoritative) and CPython 3.12 through 3.14 with the standard GIL enabled. Wheels use `cp312-abi3`.
Free-threaded CPython is not supported. The distribution exposes one executable, `aise`, and
MCP clients run `aise mcp serve`.

1.0.0 is the published stable compatibility baseline. Release tools (uv, cargo-cyclonedx, cargo-deny)
are pinned by version in `.github/workflows/ci.yml`, `prepare-packages.yml`, and `publish.yml`;
change them only in a separate reviewed toolchain change.

Behavior changes that ship in a release are described in [CHANGELOG.md](CHANGELOG.md), not here.
Accumulate them under `## [Unreleased]` as they land, so the section is written by the people who
made the changes rather than reconstructed from history at tag time. The release notes for a
version are that version's changelog section: the metadata gate refuses a tag the changelog does
not describe, and publishes the section it validated as the GitHub Release body.

## Release blockers

Registration is done once and holds for every later release. Confirm rather than redo:

- The crates.io crate exists and its trusted publisher is registered for repository
  `ahundt/ai-session-search`, workflow `publish.yml`, environment `crates-io`:
  `https://crates.io/crates/ai-session-search/settings`.
- The PyPI trusted publisher is registered for the same repository, workflow, and environment
  `pypi` (a pending publisher until the first upload creates the project, an ordinary project
  publisher afterwards). The settings page re-prompts for the account password. Once a version
  exists, the registry serves the identity it accepted and reading that needs no password:
  `https://pypi.org/integrity/ai-session-search/<version>/<file>/provenance` returns the recorded
  `repository`, `workflow`, and `environment`.
- GitHub environments `crates-io`, `pypi`, and `release` have the intended maintainers and
  approval rules.
- The `release-tags` ruleset is active over `refs/tags/v*`:
  `gh api repos/ahundt/ai-session-search/rulesets`.

Do not create a tag until these are also true of the specific release:

- The exact release commit passes the local gate and package preparation below.
- Every declaration in the identity table is the new version, and the metadata gate passes
  against the tag you are about to create.
- The install documentation gives stable-release commands and does not claim that the registries
  hold only release candidates. The repository contract tests guard that guidance.
- The message-search response shape is the one you intend to publish. Once any version is on a
  registry, removing a field, renaming one, changing a type, or changing what a value means
  requires incrementing `MESSAGE_SEARCH_RESPONSE_SCHEMA_VERSION` across the serializer, the
  closed MCP `outputSchema`, the Python stubs, and every fixture; see
  `REQ006-report-extent-honestly` in
  `docs/development/maintainer-requirements-and-design-decisions.md`.

These block the tag because the workflow publishes in the order TestPyPI, crates.io, PyPI, then GitHub
Release, and registry versions are immutable.

## One-time account and publisher setup

Both registries are set up; this section records how, for recovery and for anyone reproducing
the project elsewhere.

### crates.io

1. Sign in to crates.io with GitHub, provide and verify the account email, and create a
   short-lived API token.
2. Run `cargo login` and enter that token. Cargo stores it in `~/.cargo/credentials.toml`.
3. Use the token only for the manual publish that creates the crate.
4. After the trusted publisher is registered, revoke the token and run `cargo logout`.

Crate names are first-come-first-served and published versions cannot be overwritten. See the
[Cargo publishing guide](https://doc.rust-lang.org/cargo/reference/publishing.html).

### PyPI

1. Create and verify the PyPI account and enable its required two-factor authentication.
2. Register a pending GitHub Actions trusted publisher with the exact project, repository,
   workflow, and environment values listed above.

A pending publisher creates the project on first publication and does not reserve the name. No
long-lived PyPI upload token is needed. See
[PyPI pending publishers](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).

The earlier `ai-session-tools` project and its history cannot be renamed or merged into
`ai-session-search`. Publish a final deprecation pointer there only as a separate maintainer
decision.

## Manual crate publish: bootstrap once, fallback afterwards

crates.io requires the crate to exist before its trusted publisher can be registered, and it
has no pending-publisher equivalent to PyPI's, so the very first version of a crate is published
by hand ([RFC 3691](https://rust-lang.github.io/rfcs/3691-trusted-publishing-cratesio.html)).
Once the trusted publisher is registered, `publish-crate` publishes through the workflow, and
this procedure remains only for a workflow that cannot obtain credentials.

The `publish-crate` job compares the registry's recorded sha256 against the attested crate: a
matching checksum sets `published=true` and skips both the credential request and `cargo
publish`, so `publish` and `release` still run; differing bytes fail the job instead of
replacing an immutable version. That skip means a manually published version never exercises
the workflow's own publish step; the first version the workflow publishes on its own is the
first proof that trusted publishing works. Enable "Require trusted publishing for all new
versions" in the crate settings only after such a publish has succeeded, because it also blocks
this manual procedure.

The version published by hand is the release version itself, never a placeholder such as
`X.Y.Z-rc.0`: a placeholder consumes a version number nobody installs and invites a yank that
is not warranted, and it is unnecessary because the `crate` job builds the crate twice and
requires `cmp` to pass, so `cargo package` output is deterministic and reproduces the
workflow's attested crate byte for byte. Verify the match. Because the
comparison needs the attested artifact, this happens after the tag, between the workflow
parking at `crates-io` and approving that environment:

1. From the clean tagged checkout, reproduce the crate and confirm it matches what the
   workflow attested:

   ```bash
   git checkout --detach vX.Y.ZrcN
   gh run download <run-id> --name verified-crate-distribution --dir attested
   cargo package --locked --no-verify -p ai-session-search
   cmp attested/*.crate target/package/ai-session-search-X.Y.Z-rc.N.crate
   ```

   The detached checkout is load-bearing. `cargo package` writes `.cargo_vcs_info.json` into
   the crate recording the commit it was built from, so building from `main` after even a
   docs-only commit produces a different sha256 while every packaged file is identical.
   Publishing that crate consumes the version with bytes the attestation does not cover,
   `publish-crate` then fails the checksum comparison on every retry, and because registry
   versions are immutable and `cargo yank` does not free the number, the only exits are a new
   version or shipping unattested bytes. `cmp` catches this; run it.

2. Only if `cmp` is silent, explicitly authorize and run:

   ```bash
   cargo publish --locked -p ai-session-search
   ```

3. Confirm the crates.io trusted publisher still matches repository `ahundt/ai-session-search`,
   workflow `publish.yml`, and environment `crates-io`; this is a check, not a re-registration.
4. Revoke any token created for this publish and run `cargo logout`. A token minted for a
   one-off publish should not outlive it; while a token with `publish-new` or `publish-update`
   survives, the crate can be published outside the workflow and its approvals.
5. Approve `crates-io`, and confirm the job logs the skip rather than publishing a second time.

## Pre-release semantics

Verify pre-release status on all three surfaces; two express it implicitly:

| Surface | How it is expressed | Verify |
| --- | --- | --- |
| GitHub Release | Explicit `--prerelease`, chosen by the `case` on the tag in the `release` job | `gh release view vX.Y.ZrcN --json isPrerelease` |
| PyPI | Implicit in the PEP 440 spelling `X.Y.ZrcN` | `curl -s https://pypi.org/pypi/ai-session-search/json` and read `info.version` |
| crates.io | Implicit in the SemVer spelling `X.Y.Z-rc.N` | the command below, reading `max_stable_version` |

crates.io answers its API with HTTP 403 and a [data access policy](https://crates.io/data-access)
error unless the request identifies its caller, and curl's default `User-Agent` does not, so name
the caller:

```bash
curl -s -H 'User-Agent: ai-session-search release check (https://github.com/ahundt/ai-session-search)' \
  https://crates.io/api/v1/crates/ai-session-search
```

The GitHub flag is the only one a release can get wrong on its own; the other two follow from
the version string the metadata gate already pins. crates.io reporting
`"max_stable_version": null` is the positive signal that it classified the version as a
pre-release. A final `X.Y.Z` tag takes the non-prerelease branch of the same `case`.

### Run every install command the documentation gives, against the registry

Nothing upstream of this point can catch a broken registry install. The `rust-install` CI job
exercises the `--path` and `--git` shapes, which resolve no registry version at all, and the
crate is still unpublished while that job runs.

Run each of these one at a time against a throwaway destination, and require each to reach the
version just published:

| Command | Required result |
| --- | --- |
| `uv tool install ai-session-search` | resolves the new version |
| `uv pip install ai-session-search` | resolves the new version |
| `uv add ai-session-search` | resolves the new version |
| `python -m pip install ai-session-search` | resolves the new version |
| `cargo add ai-session-search` | resolves the new version |
| `cargo install ai-session-search --locked` | installs the new version |

Run the Cargo row exactly as written, because it is the command the README gives. `cargo add`
and `cargo install` resolve by different rules, so checking the one that is easier to run
reports success against a registry where the documented command fails. That is how a Cargo
command that could not install once shipped on the README, and it is why
`test_the_release_check_runs_the_cargo_command_the_readme_gives` ties this table to the README's
install block.

#### Pre-release selection

`cargo install` selects a candidate only when its version requirement asks for one. Stable
installation uses the unqualified command in the table above. Test the documented invocation.

Do not "fix" Python's pre-release selection.
[PEP 440](https://peps.python.org/pep-0440/#handling-of-pre-releases) excludes pre-releases
from version specifiers "unless they are already present on the system, explicitly requested by
the user, or if the only available version that satisfies the version specifier is a
pre-release." Once any stable version exists those resolvers prefer it and a release candidate
is reachable only by an explicit pin. Do not publish a stable version merely to change this, and
do not yank a candidate to hide it; if plain installs must not reach a pre-release, the only
real options are to keep release candidates off the public registries or to say so in the README.

## Local gate

The authoritative local gate creates isolated config, cache, and database state. It quarantines
and checksum-restores any source-tree native extension, so it does not use a real user database:

```bash
./run_ci_local.sh
```

Run it this way. The gate inherits whatever compiler wrapper Cargo is configured to use, so an
installed `sccache` reuses its cache across runs and checkouts, and it prints the wrapper it
resolved before the first step. Only when an inherited wrapper is broken in the current
environment, override it:

```bash
AI_SESSION_SEARCH_RUSTC_WRAPPER= ./run_ci_local.sh
```

That form exports an empty `RUSTC_WRAPPER`, which turns the wrapper off. The gate defaults
`CARGO_INCREMENTAL=0` when unset or empty. With no wrapper, a full rebuild of the large workspace
takes far longer than a cached one.

The gate checks both lockfiles, builds the current ABI3 extension, runs Ruff, mypy, stub parity,
Python tests, Rust formatting/check/Clippy/tests/doctests, the release executable and MCP
schema, exact wheel and sdist install pathways, and workflow syntax when `actionlint` is
installed. CI runs `actionlint` in the required `workflow-security` job, so a workflow syntax
error blocks the merge whether or not it was caught locally.

That division holds for platforms too: the gate runs on one machine and proves that machine.
macOS, Windows, and Linux, on x86_64 and arm64 across CPython 3.12 to 3.14, are exercised only by
the required CI matrix. A green local gate is the precondition for pushing; the green CI run on
the exact commit being released is the precondition for tagging.

Run the release policy check with the pinned cargo-deny version, the same four checks CI runs:

```bash
cargo deny --locked check advisories licenses sources bans
```

Prepare a fresh, complete package directory. The destination must not exist:

```bash
uv run python -m scripts.prepare_packages
```

Use `--package rust` or `--package python` only for diagnosis. Never merge package directories
from different attempts or rebuild between verification and publication.

Before tagging, confirm:

- The release branch started from a green `main` commit and contains only reviewed version or
  release corrections. Do not rewrite shared history or force-push.
- `CHANGELOG.md` carries this version: rename `## [Unreleased]` to `## [X.Y.ZrcN] - YYYY-MM-DD`
  with the tag's date in New York time, the zone every earlier release used, wherever you are
  (`TZ=America/New_York date +%F`), add a fresh empty `## [Unreleased]` above it, and point the link
  definitions at the new tag. Recheck this date immediately before tagging. It goes stale at New
  York midnight, every metadata check still passes with a date that is merely a day old because
  nothing can tell a wrong date from a deliberate one, and it is published on the release page.
  Open the section with a short summary of what the release means for a user, then follow the
  headings and item rules in [CONTRIBUTING.md](CONTRIBUTING.md#changelog). The metadata gate rejects a missing,
  duplicate, undated, impossible-date, empty, or misshapen section, and `--notes-out FILE` writes
  the exact body it would publish: the section plus a generated footer with the upgrade command,
  install commands, download guide, and diff link.
- Upgrading from each published release since the script's `UPGRADE_FLOOR` needs nothing but the
  new executable. CI and `./run_ci_local.sh` check this on every change, and the publish `upgrade`
  job repeats it on the release executable; to run it alone on Linux or macOS:
  `cargo build --release --locked --bin aise && uv run --no-project python -m scripts.verify_upgrade_path --executable target/release/aise`.
- Every public text matches this build and is as short as its facts allow. Read each file below as a
  first-time reader, from the checkout you will tag:

  | File | Where readers see it |
  | --- | --- |
  | Release body from `--notes-out`, built from `CHANGELOG.md` | GitHub release page |
  | `README.md` | Repository front page, and the PyPI project page, which cannot be edited after publishing |
  | `rust/ai-session-search-core/README.md` | crates.io and docs.rs |
  | `skills/ai-session-search/SKILL.md` with its `references/`, and the identical copy in the crate | Users' AI tools |
  | `description`, `keywords`, `classifiers`, `categories`, and URLs in `pyproject.toml` and `rust/ai-session-search-core/Cargo.toml` | PyPI and crates.io sidebars |
  | `server.json` | MCP registry listing |
  | `docs/README.md` and every guide under `docs/` the release touches | Links from the README |

  Check each command, flag, key, setting, and default these texts name against
  `aise <command> --help`, `aise config example`, and the source, and check the texts against each
  other. Fix wrong, stale, contradictory, or hard-to-follow text; leave working prose alone. A
  reviewer or agent that has not seen the change catches what its author reads past. A fix is a new
  commit, so recheck the items above against it.
- `git diff vLAST_STABLE..HEAD -- README.md` removes nothing by accident. For each deleted sentence or
  table, find the commit that says why it went, or restore it.
- The release body puts first what matters to the people who read the release page:
  1. It compares this version with the last stable release. Release candidates get one link.
  2. The opening paragraph says what aise does, what the reader gains, and what upgrading requires.
  3. Within each heading, the items that affect the most readers come first.
  4. Each item holds one change, starts with what the reader sees or does, and makes sense alone.
  5. An item that mentions a risk says whether the reader must act, and gives the command.
  6. No sentence describes how the text was written, or lists what the release does not contain.
- The CI run on the release commit has no new warnings. A green run can still carry them, and
  deprecations surface there first. List warnings and annotations with
  `gh run view <run-id> --log | grep -iE 'warning|deprecat'` and `gh run view <run-id>`.
- `git status --short` is clean.
- The staged release diff was inspected before its version commit.
- `python -m scripts.verify_release_metadata --tag vX.Y.ZrcN` passes.
- The local wheel, sdist, and crate prepared above pass artifact verification.
- The wheel contains the extension, typed stubs, `py.typed`, `LICENSE`, and `NOTICE`; the sdist
  carries `Cargo.lock` and both build manifests. `uv.lock` is deliberately absent, because it
  locks the development extras and no install path from the sdist reads it. `python -m
  scripts.verify_release_artifacts` holds the enforced list.
- Archives contain no demo media, absolute or traversal paths, legacy Python package
  directories, symlinks, or hard links.
- The wheel's embedded SBOM (`.dist-info/sboms/*.cyclonedx.json`, written by maturin) names
  the workspace crates as `workspace:<relative path>`. maturin records them as
  `path+file://<checkout>/...`, so an unrewritten wheel carries the directory it was built in
  (the runner's checkout in the first published release, the maintainer's home locally).
  `scripts/sanitize_sboms.py` rewrites the wheel in place, both from `scripts.prepare_packages`
  and in the `wheels` job of `publish.yml`, and refuses a path outside the checkout;
  `scripts.verify_release_artifacts` then rejects any wheel that still holds `path+file://`.
- The supported Python versions, Rust MSRV, uv, PyO3, maturin, hosted runner labels, and action
  pins still match their primary documentation. A copied workflow is not evidence that it is
  still current.
- Dependency licenses, SBOMs, crate contents, wheel contents, executable startup behavior, MCP
  initialization, and each exact install pathway were reviewed, not just confirmed green. The gate
  asserts these; this item is the read of what it asserted.
- Every published target has pre-merge or tag-gated native execution evidence. Compare the CI
  matrix against the release matrix rather than assuming they agree; a wheel target with no job
  that runs on it ships untested.
- Failure injection was run for interrupted config and index writes, stale locks, read-only state
  directories, full disks, malformed config, and terminated subprocesses, and scoped resources and
  temporary files were cleaned up in each case.
- Latency and memory were measured against the prior release and any regression is understood.
  Use `scripts/benchmark_release.py` with `--fixture generated`, then compare the baseline and
  candidate JSONL with `scripts/render_benchmark_report.py`. Cross-version comparison requires
  equal result digests or an exact baseline/candidate digest pair in that case's `accepted_results`
  manifest declaration. Each declaration names an added field or documented change, its exact
  difference, and the changelog reference. The checked pairs use the default generated fixture
  (seed 20260716, 128 sessions, 32 messages per session). Review a new pair when outputs change;
  `require_equal=false` and `baseline_allow_failure=true` are deprecated and no longer bypass
  comparison or process failures. A release whose diff cannot change a
  hot path can record that reasoning instead of a measurement, naming the diff.

### Reproducing held-out fuzzy relevance

Ordinary tests use synthetic data. The optional private evaluation requires a matching
frozen corpus and independently reviewed judgments. Keep both outside the checkout in
owner-only storage. Set `AISE_RELEVANCE_CASES` to a private JSON file with two arrays,
`development` and `held_out`, each containing eight cases. Each case has a unique nonempty
`query`, a nonempty array of case-folded `required_stems`, and optionally an
`expected_prefix` array of [session ID, message sequence] pairs for historical parity.
Freeze these inputs before testing. The renderer checks aggregate metrics and cannot
authenticate the corpus or the independence of the judgments.

Set `AISE_SQLITE_MIGRATION_BENCH_COPY` to an independent disposable SQLite backup with
`bench` in its filename. Never use a live index, symlink or hard link. The first command
rewrites its input and is only needed for the historical SQL probe on a generation-two
backup. Skip migration for a generation-four copy. For production alone, run only the
third command on a compatible read-only copy.

```bash
cargo test --locked --release -p ai-session-search --lib copied_current_corpus_migration_benchmark -- --ignored --nocapture
cargo test --locked --release -p ai-session-search --lib copied_current_corpus_fuzzy_query_benchmark -- --ignored --nocapture
cargo test --locked --release -p ai-session-search --lib copied_corpus_production_fuzzy_relevance -- --ignored --nocapture
```

Check each exit status. The second command checks historical SQL and frozen message identities.
The third scores all eligible messages through the current Rust API. Only the production
scorer can pass the gate. Save the third command’s single
`AISE_BENCHMARK_JSON=` line as a durable local artifact with the candidate revision and pass
that file to the renderer with `--relevance-log`. Keep the database and full logs private.
All eight cases must run. Require Recall@10 of 1.0 and mean reciprocal rank of at least 0.5.
If the corpus is unavailable, report the missing evidence and leave the gate closed.

Choose held-out cases only after freezing the corpus, and never reuse a set whose queries have been
read or discussed in an indexed session: the index then contains the query text itself, which counts
as a match. Also search the same cases with the prior release's executable. Identical pages and
scores show that the candidate did not regress; they do not open a gate that both versions fail.

## TestPyPI rehearsal

crates.io has no test registry, so only the Python half can be rehearsed. The tag push rehearses
it automatically: `publish-testpypi` runs on both triggers and `publish-crate` waits for it, so a
rejected wheel tag or unrenderable metadata stops the release while every registry version is
still repairable.

The job uploads the verified wheels and sdist, then installs the release from TestPyPI alone and
runs `aise --version`, because an accepted upload is a weaker property than an installable wheel.
`skip-existing` keeps a tag push working after a dispatch already rehearsed that version.

TestPyPI is a separate account from PyPI and needs its own publisher, carrying the same project,
owner, and workflow values but environment `testpypi`. It follows the same lifecycle as PyPI's:
pending until the first upload creates the project, an ordinary project publisher afterwards.
Once a version exists, confirm it by reading the identity TestPyPI recorded, which needs no
password: `https://test.pypi.org/integrity/ai-session-search/<version>/<file>/provenance`.

To register one the first time: TestPyPI re-prompts for the account password before accepting
publisher changes, and a submission made after that window lapses is discarded without an error,
so confirm the publisher appears under **Pending publishers** before continuing.

To rehearse before tagging, or to rehearse a ref on its own,
`gh workflow run publish.yml --ref <ref>` reuses the same build and verification pipeline and
stops after TestPyPI. The same install check runs inside the job; to repeat it by hand:

```bash
uv run --isolated --no-project --default-index https://test.pypi.org/simple/ \
  --with ai-session-search==X.Y.ZrcN aise --version
```

`--default-index` replaces PyPI rather than adding to it, so the command fails if anything has
to come from the production index. That is the stronger check and it holds here because every
`Requires-Dist` entry in the wheel is gated behind `extra == 'dev'`, leaving no runtime
dependency to resolve. A project with runtime dependencies absent from TestPyPI needs `--index`
and `--index-strategy unsafe-best-match` instead. `--no-project` keeps this checkout's own
`pyproject.toml` out of the resolution.

`publish-crate`, `publish`, and `release` are gated on `github.event_name == 'push'`, and those
are the only triggers, so a dispatch stops at TestPyPI and can never reach a production registry.
`publish-testpypi` carries no event gate, so every release rehearses.

The GitHub provenance attestation in the `verify` job stays gated on `push`, unlike the rehearsal.
`actions/attest-build-provenance` has no dry-run — `push-to-registry` only controls registry
push and `create-storage-record` only controls artifact metadata — so every invocation signs an
attestation into the repository's list, and there is no API to remove one. A rehearsal would
leave a permanent entry for a release that never happened, and because `SOURCE_DATE_EPOCH` pins
the build clock, it would name the same subject digests the real release attests later.

The rehearsal still covers what that step depends on. `verify_release_artifacts --release-set`
runs on every trigger against the same `dist/*` the attestation would take as its subject, so a
missing or unexpected artifact fails the dispatch. The TestPyPI publish keeps `attestations:
true`, so PEP 740 attestations are signed through the same OIDC identity and land on the
disposable test registry. A repository-contract test asserts the `verify` job still declares
`id-token: write` and `attestations: write`, which is the one precondition the gate would
otherwise hide until a real tag push.

## Tag workflow

Create the annotated tag only after reviewing the exact commit. The tag must be `v` plus the
PEP 440 version from `pyproject.toml`.

The `release-tags` repository ruleset restricts creating, moving, and deleting `refs/tags/v*`
to the repository admin role, so write access alone cannot fire this workflow, and a tag that
named a published artifact cannot later be repointed at a different commit. The maintainer
holds that role and is unaffected.

`publish.yml` then:

1. reruns the reusable CI and metadata gates;
2. builds each wheel, native archive, sdist, and crate once, pinning the build clock to the
   commit, rewriting each wheel's embedded SBOM to `workspace:` references, and then requiring
   that SBOM to record the exact pinned clock and no `path+file://` path, so a manylinux
   container that never received the pin, or a wheel that skipped the rewrite, fails the job
   instead of shipping;
3. installs and tests the exact artifacts on their target runners;
4. in a separate read-only `upgrade` job, installs each published release's integrations and
   config from PyPI and runs one command with the new Linux executable, failing if the upgrade would need
   any manual step (`scripts/verify_upgrade_path.py`); then `verify` checks the complete artifact
   set, writes `SHA256SUMS`, and creates GitHub build-provenance attestations;
5. uploads the verified wheels and sdist to TestPyPI and installs the release from that index
   alone, so an unusable distribution stops the release before any immutable version exists.
   The `testpypi` environment has no approval rule, so this adds no pause;
6. reproduces the attested crate, then compares the registry's recorded sha256 for this
   version before requesting short-lived crates.io credentials. An absent version publishes; a
   version already carrying the attested checksum is skipped so a retry reaches the remaining
   jobs; a version carrying different bytes fails, because the tag would otherwise try to
   replace an immutable release;
7. pauses at `crates-io`, publishes through OIDC, then pauses at `pypi` and publishes the
   verified wheel/sdist set with PyPI attestations;
8. pauses at `release` and creates the GitHub release (marked pre-release for an `rcN` tag)
   from the same verified artifacts.

Approve protected environments only in that order. The `needs` chain enforces it, so an
out-of-order approval is impossible, but the order still decides what has already been published
when you inspect a later pause. Do not rebuild or replace an artifact between stages. Every
third-party Action must remain pinned to a reviewed commit SHA. Attestations supplement artifact
inspection; they do not prove an artifact safe.

## Running a release, step by step

Each step gives both paths. The browser suits an irreversible step you want to look at first; the
commands suit inspection and repetition. They do the same thing.

**0. Finish every item under "Before tagging, confirm" in [Local gate](#local-gate) on the exact
commit you will tag,** including `scripts.prepare_packages` with artifact verification, the warning
check on that commit's CI run, and reading the rendered release body. A green gate and green CI do
not cover them, and a tag starts the publish workflow at once.

**1. Create and push the tag.** Only the repository admin role can, per the `release-tags` ruleset.

```bash
git tag -a vX.Y.ZrcN -m "AI Session Search X.Y.ZrcN"
git push origin vX.Y.ZrcN
git rev-list -n1 vX.Y.ZrcN   # must equal the commit CI passed on
```

**2. Find the run and watch it.**

Select the run by the tag and its commit. The newest run can belong to another tag or to a manual
dispatch started in the meantime.

- Browser: `https://github.com/<owner>/<repo>/actions/workflows/publish.yml`, the push run for
  the tag, whose commit is the one `git rev-list -n1 vX.Y.ZrcN` printed.
- Commands:

```bash
TAG_SHA=$(git rev-list -n1 vX.Y.ZrcN)
RID=$(gh run list --workflow publish.yml --event push --branch vX.Y.ZrcN \
  --json databaseId,headSha --jq ".[] | select(.headSha == \"$TAG_SHA\") | .databaseId" | head -n1)
test -n "$RID"   # empty means the run has not started yet; wait and repeat
gh run watch "$RID"
gh run view "$RID" --json status,jobs \
  --jq '{status, waiting:[.jobs[]|select(.status=="waiting")|.name],
         failed:[.jobs[]|select(.conclusion!="" and .conclusion!="success" and .conclusion!="skipped")|.name]}'
```

**3. Inspect the artifacts before the first approval.** The `verify` job already enforced the
complete set and `publish-testpypi` already installed the wheel from TestPyPI, so this is a second
pair of eyes. Expect five wheels, one sdist, one crate, five native archives, `SHA256SUMS`, three
CycloneDX SBOMs, and separate Python and Rust license inventories.

- Browser: the run summary lists them, and the `verify` job log shows the `--release-set` result.
  Attestations are at `https://github.com/<owner>/<repo>/attestations`.
- Commands, which re-run the same check on the downloaded bytes:

```bash
CHECKOUT=$PWD
# One --name per call. Passing several to one call makes gh create a directory per artifact,
# which separates SHA256SUMS from the files it lists.
for a in verified-python-distributions verified-native-distributions \
         verified-crate-distribution verified-release-metadata; do
  gh run download "$RID" --name "$a" --dir /tmp/release
done
cd /tmp/release && shasum -a 256 -c SHA256SUMS
# Absolute paths: --directory runs the verifier from the checkout, where a relative path
# resolves against the wrong root.
find "$PWD" -maxdepth 1 -type f ! -name SHA256SUMS -print0 \
  | xargs -0 uv run --directory "$CHECKOUT" python -m scripts.verify_release_artifacts \
      --release-set --version X.Y.ZrcN
```

**4. Approve `crates-io`, then `pypi`, then `release`.** Each pause appears only after the
previous job finishes, so approve one at a time.

- Browser: the yellow **Review deployments** banner on the run page, tick one environment,
  **Approve and deploy**.
- Commands, which need a token carrying `repo` and `workflow` scope:

```bash
gh api "repos/<owner>/<repo>/actions/runs/$RID/pending_deployments" \
  --jq '.[] | "\(.environment.id) \(.environment.name) can_approve=\(.current_user_can_approve)"'
gh api -X POST "repos/<owner>/<repo>/actions/runs/$RID/pending_deployments" \
  -F 'environment_ids[]=<id>' -f state=approved -f comment='<version> <environment>'
```

Before each approval, check what the comment claims, then paste it. The comment is the permanent
record of what was verified. `<tag>` is the tag, `<sha>` the first eight characters of its commit, and
`<kind>` is `release` or `release candidate`.

1. `crates-io`: every job before it is `success` or `skipped`, and the step 3 inspection passed.

   ```text
   <tag> @ <sha> | <kind> is APPROVED for crates.io

   CI, the upgrade check, and the TestPyPI install passed in this run. The artifacts match SHA256SUMS and pass release-set verification when re-checked locally.

   Approving crates-io! 🎉
   ```

2. `pypi`: crates.io serves the new version with the checksum of the verified crate. crates.io rejects
   requests without a `User-Agent`. `<crate-version>` is the Cargo spelling, such as `X.Y.Z-rc.N`.

   ```bash
   curl -s -A "release-check" "https://crates.io/api/v1/crates/ai-session-search/<crate-version>" \
     | jq -r '.version | "\(.num) yanked=\(.yanked) \(.checksum)"'
   shasum -a 256 /tmp/release/ai-session-search-<crate-version>.crate   # must equal the checksum
   ```

   ```text
   <tag> @ <sha> | <kind> is APPROVED for PyPI

   crates.io serves <crate-version> with the verified checksum. The wheels and sdist match the verified release set, and the Linux wheel installed from TestPyPI earlier in this run.

   Approving pypi! 🎉
   ```

3. `release`: PyPI serves the wheels and sdist this run verified. The two listings must be identical.

   ```bash
   curl -s "https://pypi.org/pypi/ai-session-search/X.Y.ZrcN/json" \
     | jq -r '.urls[] | "\(.digests.sha256)  \(.filename)"' | sort
   grep '  ai_session_search-' /tmp/release/SHA256SUMS | sort
   ```

   ```text
   <tag> @ <sha> | <kind> is APPROVED for the GitHub Release

   crates.io and PyPI both serve this version with the files this run verified. The release notes are the reviewed changelog section.

   Approving release! 🎉
   ```

**5. Demo media needs nothing per release.** The demo is one GIF in `README.md`, uploaded once by
dragging it into the GitHub web editor, which stores it under `user-attachments` and leaves an
`<img>` tag behind. Every release shows that same recording, and no published release carries
demo media as a release asset. Re-record it only when the CLI it shows has changed:
`uv run python tests/test_demo.py --record`, then replace the image through the web editor. The
recording stays untracked, and `verify_release_artifacts` rejects an archive that contains one.

**6. Verify the pre-release status on all three surfaces**, per [Pre-release semantics](#pre-release-semantics).
`gh release view vX.Y.Z --json isPrerelease` must be false for a stable tag and true for an `rcN`
tag. It is the only one a release can get wrong on its own.

## Revising a published release body

The body is generated from `CHANGELOG.md`, so fix the section there first and commit it, then
render and publish the same bytes. `--notes-only` skips the version checks, which reject any tag
but the current version once the manifests have moved on:

```bash
uv run python -m scripts.verify_release_metadata --tag vX.Y.ZrcN --notes-only --notes-out notes.md
gh release edit vX.Y.ZrcN --notes-file notes.md
```

Editing a release body changes a public page; it does not change the tag or any artifact.

## Post-release and recovery

Install the published version into clean Cargo and Python environments, then run the checks
below from a checkout of the tagged commit. `PYTHON` is the interpreter of the environment the
package was installed into and `AISE` is the installed executable.

```bash
"$AISE" --version          # must print the released version
"$AISE" package status     # must name the manager that installed it
# The installed Python package, not the checkout: help, configuration contract, import, and
# MCP initialize, tools/list and exit on EOF.
PATH="$(dirname "$PYTHON"):$PATH" "$PYTHON" -I scripts/verify_installed_distribution.py \
  --source-root "$PWD"
# The same command-line contract for a Cargo or native-archive executable, with isolated state.
"$PYTHON" -I scripts/verify_native_executable.py --executable "$AISE"
# An index written by each published release opens, refreshes, and equals a fresh build.
uv run --no-project python -m scripts.verify_upgrade_path --executable "$AISE"
```

Then upgrade your own installation, run one typed search against your own index, such as
`aise messages search --query-mode regex 'fn \w+' --limit 3`, and confirm that a harness with the
MCP server registered lists its tools. MCP cancellation is tested at the tagged commit by
`cargo test -p ai-session-search --lib official_rmcp`; no script cancels a request against an
installed executable.

If a stage fails:

- Before any registry publication, fix the cause, rerun the full gate, and create a new tag only
  if the immutable tag or artifacts changed. An `upgrade` job that says it "could not check"
  a release failed to reach PyPI or run that release, not the upgrade: rerun the failed jobs.
- If crates.io succeeded and PyPI failed, rerun only the failed jobs from the same workflow when
  the verified artifacts are unchanged.
- If both registries succeeded and GitHub Release failed, rerun only the release job from the
  same workflow.
- If any published artifact must change, publish a new version. Never replace an immutable
  registry version. When the published artifact is unsafe or unusable rather than merely
  improvable, yank the affected crate or release files where the registry supports it, publish the
  corrected version, and add the regression test that prevents a repeat. A yanked release stays
  part of history and stays documented; `cargo yank` does not free the version number.

Record the failing job, artifact hashes, registry state, affected targets, user impact, and the
regression test that prevents recurrence.

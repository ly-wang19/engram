# Changelog

All notable changes to Engram are documented here. The project uses semantic versioning for distributed
artifacts; storage schema compatibility is documented separately when it changes.

## [0.2.1] - 2026-12-14

### Read-Path Precision & Evidence Packing

- **Relevance-first chronological summary selection (`engram/memory.py`)**: when retrieved session
  summaries exceed the summary evidence budget cap, `lean_context()` now selects the highest-relevance
  sessions first and then renders the kept subset chronologically (instead of sorting first and
  silently truncating the newest, highest-relevance sessions off the bottom). Also strips redundant
  leading `- Date: YYYY-MM-DD` echo lines already covered by Engram's `[date]` prefix.
- **Speaker-turn grouping, quantitative weighting & sentence-centered excerpts (`engram/retrieve/excerpts.py`,
  `engram/memory.py`)**: upgraded opt-in `focused_excerpts` to group multi-line transcripts by true
  speaker prefix (`user:` / `assistant:` / CJK equivalents) so markdown bullet lists inside assistant
  replies never dodge role weighting; added first-person user-turn preference, quantitative/currency
  evidence bonus, sentence-centered windowing for long turns, and subquery episode pooling into the
  excerpt candidate pool.
- **Extremum aggregation & multi-event/age temporal subqueries (`engram/retrieve/evidence.py`,
  `engram/retrieve/aggregate.py`)**: superlative max/min comparison queries (`the most`, `highest`,
  `cheapest`, etc.) now activate aggregation evidence; multi-event ordering/interval and age-at-event
  questions decompose into per-event subqueries; `AGGREGATION CANDIDATES` and `AGGREGATION EVIDENCE`
  render strictly oldest → newest.
- **Profile grounding & timeline deduplication (`engram/memory.py`, `engram/consolidate/summarizer.py`)**:
  deferred `USER PROFILE:` after primary evidence on non-preference factual/aggregation/temporal
  queries, deduplicated `TIMELINE` vs `FACTS` when `timeline=True` (non-`current_state`), and tightened
  persona summarization against inventing unstated numbers or world knowledge.
- **Verified across 60 LongMemEval_S hard-category questions (30 dev + 30 strictly disjoint holdout,
  136 gold sessions, `knowledge-update` / `multi-session` / `temporal-reasoning`)**: default read path
  lifted gold-session coverage from `119/136` (87.5%) → `127/136` (93.4%, `+8 / -0`) while shrinking
  average context by 1,441 chars; opt-in `+focused_excerpts,+update_recency_anchor,+packing_summary_fallback`
  lifted verbatim gold-turn survival from `104/136` (76.5%) → `115/136` (84.6%, `+11 / -0`). Opt-in
  switches remain `False` by default pending full-500 QA confirmation.

## [0.2.0] - 2026-12-14

### Algorithms & Retrieval

- **Sub-linear read-path indexing (`engram/store/indexed.py`)**: opt-in `bounded_candidates` unions a
  pure-stdlib lexical inverted index (preserving collection-wide BM25 IDF/avgdl via `CorpusStats`),
  vector search, and query-anchored graph neighbors, then completes single-valued conflict slots so
  bounded pools never leak superseded values. Provably bit-identical to full scan when
  `candidate_pool` covers the live store (`tests/test_bounded_candidates.py`).
- **Declarative tenant-filter pushdown (`engram/store/lancedb_store.py`)**: lifted `user_id` into a
  native Arrow column with prefiltered ANN queries and direct key lookups (16.9× faster at 5k rows in
  `eval/scaling.py`: 221.5ms → 13.1ms), while staying backwards-compatible with legacy LanceDB tables.
- **Query-time graph anchoring & negation shortcut (`engram/store/memory_store.py`,
  `engram/retrieve/hybrid.py`)**: added `InMemoryGraphStore.entities_by_terms` term lookup so entity
  anchoring scales with the query rather than the store, plus a necessary-condition cue pre-test
  (`_EXCLUSION_CUE_RE`) that skips entity scans on queries without negation.
- **Segment-level cross-encoder reranking (`engram/retrieve/rerank.py`)**: `rerank_long()` splits long
  sessions along paragraph/sentence boundaries (`rerank_segment_words=300`) and scores each session by
  its best segment instead of silently truncating at a 512-token cross-encoder window.
- **Monotonic summary-reserve context packing (`engram/memory.py`)**: upgraded
  `packing_summary_fallback` to insert recovered summaries at the baseline-visible boundary and borrow
  budget strictly from already-truncated raw tails without truncating complete raw sessions or evicting
  existing summaries. Verified on 467 frozen LongMemEval_S contexts with **0 lost gold sources** across
  60k / 32k / 16k budgets (+29 / +321 / +252 gold sources recovered).
- **Query-focused micro-excerpts & recency-anchored state progression (`engram/retrieve/excerpts.py`)**:
  added opt-in `focused_excerpts` (date-stamped matched turns across main-query top-K sessions) and
  `update_recency_anchor` (chronological `[EARLIER]` → `[LATEST]` progression for current-state
  queries), exposed in `eval/bench.py --ablate +focused_excerpts,+update_recency_anchor`.
- **CJK overlapping bigram tokenization (`engram/util.py`, `engram/embed/hashing.py`)**: dictionary-free
  CJK bigram indexing (`hashing-cjk2`) and `content_term` matching across lexical, evidence,
  aggregation, and conflict paths so Chinese/Japanese/Korean retrieval works out of the box.
- **Speaker-scoped multi-party identity (`engram/consolidate/llm_extractor.py`)**: named speakers in
  multi-party transcripts keep per-speaker aliases instead of collapsing onto one `user_id` subject.
- **Evaluation & diagnostic harness (`eval/`)**: added `eval/scaling.py`, `eval/significance.py`,
  `eval/retrieval_check.py`, `eval/error_modes.py`, `eval/evidence_coverage.py`, and
  `eval/context_replay*.py`; fixed `verify_retry` answerability-label neutrality in `eval/bench.py`.

### Storage, Reliability & Cross-Platform

- **Append-only episode log & bounded memory (`engram/store/persist.py`)**: append-only
  `episodes.jsonl` with automatic compaction, atomic backup recovery markers (`.snapshot-backup`), and
  optional `agent_session_max_chars` windowing.
- **Cross-platform Windows support (`engram/filelock.py`, `.github/workflows/ci.yml`)**: unified file
  locking across POSIX and Windows, Windows-safe namespace erasure and watcher timing, plus a dedicated
  `windows-latest` CI job.
- **Embedded host-app mode (`engram/embedded.py`, `engram/llm/codex_llm.py`)**: single-namespace
  loopback launcher with `--announce` port handoff, `0600` key file, and `--parent-pid` lifecycle guard.

### Management Console & Product Loop

- Added persistent per-namespace management state (`engram/management/`) powering 6 console workflows:
  **Distillation Jobs Center**, **Citation-Verified Q&A (`/v1/ask`)**, **Admin-Isolated Model &
  Connection Settings**, **Open Questions Review Queue**, **Full Paginated Health Audit**, and
  **Token-Confirmed Selective Forgetting**.

### Packaging

- **Renamed distribution package from `engram-memory` to `engram-temporal`** (Python PyPI & TypeScript
  npm) to eliminate package registry name collisions. The Python import module remains `engram`.
- Unified package, runtime, TypeScript SDK, console, and release gate versions at `0.2.0` and added
  `.github/workflows/release.yml` for automated PyPI Trusted Publishing and npm releases.

## [0.1.0] - 2026-07-14

### Added

- A bounded self-hosted commercial distribution with Python package, HTTP service, MCP surface,
  TypeScript SDK, management console, Docker Compose deployment, and systemd alternative.
- Separate liveness (`/health`) and readiness (`/ready`) semantics.
- Zero-dependency release gate covering versions, licenses, documentation, deployment assets, and raw
  benchmark evidence links.
- Chinese-first deployment, backup, restore, upgrade, rollback, key rotation, security, and release docs.

### Security

- Replaced character-stripped namespace paths with deterministic digest-backed directories.
- Prevented dot-directory traversal, absolute-path escape, normalization collisions, and cross-tenant
  deletion targets while retaining valid legacy directory/pickle compatibility.
- Added strict static API-key parsing, one-tenant/multiple-key rotation, ambiguous-key rejection,
  constant-time key comparison, request-size limits, field bounds, and browser/API security headers.
- Production container runs as non-root, drops Linux capabilities, uses a read-only root filesystem,
  persists only `/data`, and does not enable open mode by default.

### Changed

- Unified the Python package, service, TypeScript SDK, console, and persistence manifest version at 0.1.0.
- Package development status moved from Alpha to Beta with an explicit single-node support boundary.
- Standard self-hosting examples now use configured API keys; open mode remains development-only.

### Compatibility

- Existing safe namespace directories and trusted legacy pickle snapshots remain readable.
- New namespaces use digest-backed directory names. A rollback to pre-0.1.0 binaries may not discover
  those new directories, so back up data and retain the 0.1.0 binary before rollback.
- Memory extraction, retrieval, ranking, context assembly, and published benchmark numbers are unchanged
  by this release.

### Known Limits

- Single-node only; no multi-region HA, automatic sharding, online distributed migration, billing,
  enterprise SSO/RBAC, compliance certification, or hosted-cloud SLA is claimed.
- TLS, WAF, internet-facing rate limits, and centralized secret management belong at the deployment edge.

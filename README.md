<p align="center">
  <img src="docs/assets/engram-social-preview.png" alt="Engram — Bi-Temporal Long-Term Memory Engine for LLM Agents" width="100%" />
</p>

<h1 align="center">Engram</h1>

<p align="center">
  <strong>Bi-Temporal Long-Term Memory Engine for LLM Agents</strong><br/>
  <em>Beat full-context accuracy on ~1/10 the tokens — and reproduce every single number yourself.</em>
</p>

<p align="center">
  <a href="https://arxiv.org/abs/2606.09900"><img src="https://img.shields.io/badge/arXiv-2606.09900-b31b1b.svg" alt="arXiv:2606.09900"></a>
  <a href="https://ly-wang19.github.io/engram/"><img src="https://img.shields.io/badge/Interactive-Demo-22d3ee.svg" alt="Interactive Demo"></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/Release-v0.2.1-a78bfa.svg" alt="Release v0.2.1"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL--3.0%20%2F%20Commercial-34d399.svg" alt="License"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Core%20Deps-Zero-0f172a.svg" alt="Zero Core Dependencies">
</p>

<p align="center">
  <strong>🌐 English</strong> · <a href="README.zh-CN.md">中文</a> ·
  <a href="https://arxiv.org/abs/2606.09900">📄 Paper (arXiv:2606.09900)</a> ·
  <a href="https://ly-wang19.github.io/engram/">🎬 60s Visual Walkthrough</a> ·
  <a href="RESULTS.md">📊 Raw Benchmark Logs</a>
</p>

---

**Engram** gives LLM agents durable, auditable memory across sessions: it records lossless episodes on a fast LLM-free write path, distills atomic facts and session conclusions asynchronously, tracks truth along **two time axes** (*valid time* + *transaction time*), resolves contradictions without erasing history (`supersedes` chains), and retrieves a lean, provenance-tagged context via 5-signal hybrid search.

> **v0.2.1 highlights:** **86.0% vs 79.0% (+7.0pp, `p = 0.0003`, 0/500 errors)** on full 500-question LongMemEval_S at **9.5× smaller context** (winning or tying all 7/7 official categories, including `knowledge-update` **97.2%** and `temporal-reasoning` **83.5%**). Ships relevance-first chronological summary selection, extremum aggregation & temporal/age subqueries, speaker-turn-grouped micro-excerpts, sub-linear bounded candidate indexing & LanceDB tenant-filter pushdown (**16.9× faster at 5k rows**), segment-level cross-encoder reranking, monotonic summary-reserve packing (**0 regressions across 467 frozen contexts**), CJK bigram recall (`hashing-cjk2`), Windows CI, and 6 console workflows. Distribution package: **`engram-temporal`** (Python import remains `engram`).

---

## Why Engram?

Long-term agent memory has two structural gaps, and Engram targets both directly:

1. **Accuracy over full-context, not just token savings.** Most memory layers save tokens while losing accuracy to simply stuffing the entire history into the prompt. Engram pairs a bi-temporal knowledge graph with raw-evidence fusion so the **filtered context beats the noisy full window** — and we put the full-context baseline in every single table.
2. **A neutral scoreboard anyone can reproduce.** Memory benchmarks routinely contradict each other because every vendor uses a different judge, subset, or hidden backbone. Engram ships **one in-repo harness** (`eval/`), official category-specific judge prompts, statistical significance & scaling scripts, and committed per-question JSONL logs.

---

## Benchmark Results — LongMemEval_S (500 Questions, Official Judge)

Evaluated on the full [LongMemEval_S](https://github.com/xiaowu0162/LongMemEval) benchmark (**500 questions**, ~50 sessions / ~115k-token haystack per question) using the **official category-specific LongMemEval judge prompts**. Every run commits its full 500-row JSONL log and puts the full-context baseline on the exact same answerer + judge:

### Latest Release — v0.2.1 (2026-12-15, Volcano Ark `doubao-seed-2.0-pro` + `DeepSeek-V4.1-Flash` judge)

Raw 500-row log: [`results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl`](results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl) — **+7.0 points at 9.5× smaller context (`p = 0.0003`, 95% CI `[+3.4, +10.6]`, 0/500 errors)**, winning or tying **all 7/7 official categories**:

| Category | n | Engram (`engram_lean`, v0.2.1) | Full-context | Delta |
|---|---:|---:|---:|---:|
| knowledge-update | 72 | **97.2%** | 94.4% | **+2.8** |
| single-session-assistant | 56 | **96.4%** | 96.4% | 0.0 |
| single-session-user | 64 | **95.3%** | 85.9% | **+9.4** |
| abstention | 30 | **86.7%** | 86.7% | 0.0 |
| temporal-reasoning | 127 | **83.5%** | 74.0% | **+9.5** |
| multi-session | 121 | **78.5%** | 72.7% | **+5.8** |
| single-session-preference | 30 | **60.0%** | 33.3% | **+26.7** |
| **Overall** | **500** | **86.0%** (`8.4k` words) | **79.0%** (`79.2k` words) | **+7.0** (**9.5×** smaller) |

### Prior Committed Full-500 Runs (Different Judges — Kept Intact for Auditability)

- **2026-08-28 (`DeepSeek-V3.2` official judge, [`results/run500_v3_main_deepseekjudge.jsonl`](results/run500_v3_main_deepseekjudge.jsonl))**: **Engram (`engram_lean`) 84.4%** (`7.9k` words) vs **Full-context 78.8%** (`79.2k` words) — **+5.6 points at ~10× fewer tokens** (0/500 errors).
- **2026-06-27 (retired Volcano judge, [`results/longmemeval_s_engram_lean_v2_final.jsonl`](results/longmemeval_s_engram_lean_v2_final.jsonl))**: **Engram (`engram_lean`) 83.6%** (`9.6k`) vs **Full-context 73.2%** (`79k`) — **+10.4 points** (0/500 errors; per-category breakdown: `single-session-assistant` 92.9% (56), `single-session-user` 87.5% (64), `knowledge-update` 87.5% (72), `abstention` 86.7% (30), `temporal-reasoning` 81.1% (127), `multi-session` 79.3% (121), `single-session-preference` 73.3% (30)). Full methodology and reproduce commands live in [`RESULTS.md`](RESULTS.md).

### Verified v0.2.0 Algorithmic & Scaling Diagnostics

All v0.2.0 read-path algorithms are deterministic, pure-stdlib in core, and verifiable offline with zero API cost:

- **Sub-linear multi-tenant vector pushdown (`python3 eval/scaling.py`)**: lifting `user_id` into a native Arrow column with prefiltered ANN queries speeds up LanceDB 5k-row queries from **221.5ms → 13.1ms (16.9×)** while remaining backwards-compatible with legacy tables.
- **Bounded candidate retrieval (`engram/store/indexed.py`)**: unions a pure-stdlib lexical inverted index (preserving collection-wide BM25 IDF via `CorpusStats`), vector search, and query-anchored graph neighbors, plus single-valued conflict-slot completion — provably bit-identical to full scan when the pool covers the live store (`tests/test_bounded_candidates.py`).
- **Monotonic summary-reserve context packing (`packing_summary_fallback`)**: inserts recovered summaries for truncated detail episodes at the baseline-visible boundary and borrows budget strictly from already-truncated raw tails. Measured across **467 frozen LongMemEval_S contexts** (60 dev + 407 holdout) at three character budgets — **0 gold sources lost, 0 complete raw sessions lost** at every budget:

| Character budget | Gold sources retained (of 886) | All-gold questions (of 467) | Lost sources |
|---:|---:|---:|---:|
| 60,000 | 834 → **863** (+29) | 421 → **446** | **0** |
| 32,000 | 285 → **606** (+321) | 71 → **264** | **0** |
| 16,000 | 30 → **282** (+252) | 14 → **156** | **0** |

*(These are frozen representation/packing diagnostics, not new QA accuracy claims; `packing_summary_fallback`, `focused_excerpts`, `update_recency_anchor`, and `bounded_candidates` remain opt-in flags until gated on a fresh full-500 QA run.)*

---

## Core Algorithmic Architecture

Engram splits memory into a **dual-process architecture** (fast System-1 write path + asynchronous System-2 consolidation) feeding typed stores and an evidence-planned hybrid read path:

```mermaid
flowchart TB
    ADD([add messages]) --> S1
    SESS([agent transcripts on disk<br/>Claude Code · Codex]) --> W
    subgraph W [engram-watch · batch, idempotent, schedulable]
        direction LR
        Wa[parse transcript<br/>drop tool noise · redact secrets] --> Wb[import as episodes] --> Wc[close session →<br/>distil conclusions · 1 LLM call]
    end
    W --> TM
    subgraph S1 [SYSTEM-1 · hot write path · no LLM on critical path]
        direction LR
        S1a[append lossless Episode] --> S1b[identity resolution<br/>speaker-scoped / cross-device] --> S1c[light embed + enqueue]
    end
    S1 -. async queue .-> S2
    subgraph S2 [SYSTEM-2 · async consolidation · seconds]
        direction LR
        S2a[extract atomic Facts] --> S2b[build BI-TEMPORAL graph<br/>entities + relations] --> S2c[cheap conflict detect<br/>non-destructive invalidate] --> S2d[salience scoring + decay]
    end
    S2 --> TM
    subgraph TM [TYPED MEMORY · pluggable Vector / Graph / Doc stores]
        direction LR
        TMa[(Episodic)]
        TMb[(Semantic<br/>bi-temporal graph)]
        TMc[(Profile /<br/>Identity)]
        TMd[(Procedural)]
        TMe[(Session<br/>conclusions)]
    end
    TM --> R
    Q([search / lean_context]) --> R
    subgraph R [READ PATH · evidence-planned hybrid retrieval]
        direction TB
        Ra[evidence planner + multi-hop decomposition] --> Rb[5-signal retrieve: dense + BM25 + graph n-hop + recency + salience<br/>with bounded candidates + segment-level reranking]
        Rb --> Rc[Weighted RRF + bi-temporal as-of filter + abstention gate] --> Rd[monotonic-reserve packing + focused excerpts / state progression]
    end
    Rd --> OUT([provenance-tagged context])
```

### What Makes the Engine Different

| # | Algorithmic primitive | Where it lives | Why it matters |
|---|---|---|---|
| 1 | **Bi-temporal facts & non-destructive supersession** | [`engram/types.py`](engram/types.py), [`engram/consolidate/conflict.py`](engram/consolidate/conflict.py) | Tracks *valid time* (`valid_at`/`invalid_at`) and *transaction time* (`created_at`/`expired_at`) plus `supersedes` chains — contradicting facts invalidate instead of erasing history, enabling exact `as_of` point-in-time queries. |
| 2 | **Cheap conflict resolution ladder** | [`engram/consolidate/conflict.py`](engram/consolidate/conflict.py) | Exact slot-match + embedding similarity + content subsumption resolve most updates with **zero LLM calls per fact**, escalating to an LLM adjudicator only in the ambiguous band. |
| 3 | **5-signal hybrid RRF + segment-level reranking** | [`engram/retrieve/hybrid.py`](engram/retrieve/hybrid.py), [`engram/retrieve/rerank.py`](engram/retrieve/rerank.py) | Combines dense semantic, BM25 lexical (with searchable date tokens), query-conditioned n-hop graph proximity, recency, and salience. `rerank_long()` scores long sessions segment-by-segment so 512-token cross-encoders never silently truncate 2,000-token sessions. |
| 4 | **Sub-linear scaling primitives** | [`engram/store/indexed.py`](engram/store/indexed.py), [`engram/store/lancedb_store.py`](engram/store/lancedb_store.py) | Pure-stdlib lexical inverted index with global `CorpusStats` + conflict-slot completion, LanceDB Arrow tenant-column pushdown, graph entity term index (`entities_by_terms`), and O(1) negation-cue shortcut. |
| 5 | **Evidence-planned hybrid context assembly** | [`engram/retrieve/evidence.py`](engram/retrieve/evidence.py), [`engram/retrieve/excerpts.py`](engram/retrieve/excerpts.py), [`engram/memory.py`](engram/memory.py) | Validated finding: **facts + raw chunks beat either alone**. v0.2.0 adds monotonic summary-reserve packing (`packing_summary_fallback`), query-focused multi-session micro-excerpts (`focused_excerpts`), and `[EARLIER] → [LATEST]` state progression (`update_recency_anchor`). |
| 6 | **Multilingual CJK recall & multi-party identity** | [`engram/util.py`](engram/util.py), [`engram/embed/hashing.py`](engram/embed/hashing.py), [`engram/consolidate/llm_extractor.py`](engram/consolidate/llm_extractor.py) | Overlapping CJK bigram tokenization (`hashing-cjk2` + `content_term`) for Chinese/Japanese/Korean retrieval; per-speaker alias tables keep multi-party transcripts distinct. |
| 7 | **Zero-setup offline core & honest fallbacks** | [`scripts/check_zero_setup.py`](scripts/check_zero_setup.py) | Core has **zero hard dependencies** and runs deterministically with no API keys or services; real backends (BGE, LiteLLM, LanceDB, FastAPI, MCP) plug in as optional extras. |

For detailed algorithm contracts and every experimental ablation (including what failed or was rolled back), see [`docs/algorithm-architecture.md`](docs/algorithm-architecture.md) and [`docs/architecture-optimization-map.zh-CN.md`](docs/architecture-optimization-map.zh-CN.md).

---

## Quickstart (Zero Setup, No API Keys)

```bash
git clone https://github.com/ly-wang19/engram.git
cd engram
python examples/quickstart.py        # end-to-end ingest -> consolidate -> bi-temporal search
python scripts/check_zero_setup.py   # full offline smoke + evidence-log validation
```

Install directly from GitHub with optional extras (package distribution name: **`engram-temporal`**, Python import: **`engram`**):

```bash
# Core + MCP server (for Claude Code / Codex / Cursor)
pip install "engram-temporal[mcp] @ git+https://github.com/ly-wang19/engram.git"

# Full stack (HTTP server + console + MCP + BGE embeddings + LiteLLM + LanceDB)
pip install "engram-temporal[all] @ git+https://github.com/ly-wang19/engram.git"
```

> **Package naming note:** Our official package distribution name is **`engram-temporal`** (not `engram-memory`, which belongs to unrelated third-party packages on PyPI and npm). The Python import remains `import engram`.

```python
from engram import Config, Memory

mem = Memory()  # or Memory.open("./engram-store", config=Config(storage="lancedb"))
mem.add("My name is Wei and I work at Tencent.", user_id="u1", event_time=1700000000)
mem.add("Actually I just switched jobs — I now work at Moonshot AI.", user_id="u1", event_time=1710000000)
mem.consolidate()  # System-2: extract facts, build bi-temporal graph, invalidate old slot

print(mem.search("Where does Wei work?", user_id="u1").answer())
# -> "Moonshot AI"

print(mem.as_of("Where does Wei work?", when=1705000000, user_id="u1").answer())
# -> "Tencent"  (superseded history is invalidated, never deleted)
```

---

## Connect to Claude Code, Codex, Cursor, or Self-Host

Engram ships a unified multi-tenant service (`MemoryService`), an **MCP server**, a **TypeScript SDK** (`clients/typescript/`), an **OpenAI-compatible `/v1/chat/completions` proxy**, a **session watcher (`engram-watch`)**, and a **local web management console** (with distillation jobs, citation-verified `/v1/ask`, open-question review, full health audit, and selective forgetting).

- **One-command local MCP setup** (zero external server, stored at `~/.engram/data`):
  ```bash
  engram-agent-bootstrap --local --dry-run --namespace me
  engram-agent-bootstrap --local --namespace me
  ```
  Or wire MCP manually: `python -m engram.mcp` (see copy-paste recipes in [`docs/agent-adapters.md`](docs/agent-adapters.md) and lifecycle guide in [`docs/cross-agent-memory.md`](docs/cross-agent-memory.md)).
- **Feed memory automatically from local Claude Code & Codex transcripts**:
  ```bash
  engram-watch --dry-run
  engram-watch --install --url http://127.0.0.1:8000 --key me --interval 30m
  ```
- **Self-host with Docker (non-root, read-only rootfs, fail-closed auth)**:
  ```bash
  cp deploy/.env.example deploy/.env
  docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d --build
  curl -fsS http://127.0.0.1:8000/ready
  ```
  Full HTTP reference: [`API.md`](API.md) · Deployment, TLS & backup guide: [`deploy/README.md`](deploy/README.md) · Security policy: [`SECURITY.md`](SECURITY.md).

---

## Reproduce Every Benchmark

```bash
# 1. Zero-dependency smoke check + raw evidence log validation
python scripts/check_zero_setup.py

# 2. Full test suite (950+ offline tests across Linux & Windows)
pytest

# 3. Read-path scaling & LanceDB tenant-filter pushdown benchmark (offline, deterministic)
python eval/scaling.py --sizes 100,1000,5000 --trials 10

# 4. Retrieval recall on LongMemEval_S (local BGE embeddings, no LLM API key needed)
python eval/longmemeval.py --mode recall --data s --limit 500

# 5. Full LongMemEval_S QA benchmark vs full-context baseline (official judge prompts)
#    Optional v0.2.0 read-path ablations: --ablate +focused_excerpts,+update_recency_anchor,+packing_summary_fallback
python eval/bench.py --data s --limit 500 --systems engram_lean,full_context \
    --answerer volcano:doubao-seed-2-0-pro-260215 --judge deepseek \
    --extractor volcano:doubao-seed-1-6-flash-250615 --reasoning --persona \
    --chunks 2 --topk 15 --extract-k 8 --summ-k 28 --n-summaries 28
```

If you cannot reproduce a number we published under the setup it was measured with, that is a bug — please open an issue.

---

## Citation

If Engram or its evaluation harness helps your research, please cite:

```bibtex
@misc{wang2026engram,
  title         = {Less Context, More Accuracy: A Bi-Temporal Memory Engine for LLM Agents Where a Lean Retrieved Context Beats the Full History},
  author        = {Liuyin Wang},
  year          = {2026},
  eprint        = {2606.09900},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2606.09900}
}
```

## License

Engram is **dual-licensed**:

- **Open source — [GNU AGPL-3.0](LICENSE).** Free to use, study, modify, and self-host (including personal local MCP usage and research). Under AGPL §13, running a modified Engram as a network service requires making its complete source available under the AGPL.
- **Commercial — [Commercial License](COMMERCIAL-LICENSE.md).** Required to embed Engram in a proprietary/closed-source product or hosted SaaS without AGPL source-disclosure obligations.

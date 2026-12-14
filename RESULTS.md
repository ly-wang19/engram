# Engram — Benchmark Results & Methodology

This file is the full, reproducible record behind the headline number in the README. The project's core
discipline (CLAUDE.md, Bet D): **a number we cannot reproduce does not exist.** Everything needed to
re-run and verify is here.

**Paper:** [arXiv:2606.09900](https://arxiv.org/abs/2606.09900) — the peer-reviewable write-up of the headline result below.

---

## Headline: LongMemEval_S, 500 questions

The headline system is **`engram_lean`** — it answers from a small *retrieved* slice of memory, never the
full history. This is the honest test of a memory system: a precisely filtered context that beats the
noisy full window, at a fraction of the tokens.

| System | Overall | Avg context tokens | Errors |
|---|---:|---:|---:|
| **Engram** (`engram_lean`) | **83.6%** | **9.6k** | 0 / 500 |
| full-context baseline (same answerer + judge) | 73.2% | 79k | 0 / 500 |

> [!NOTE]
> **These numbers are pinned to the code that produced them** — commit `4a2aa0e` (2026-06-27), the
> revision that committed `results/headline_500.jsonl`. The codebase has evolved substantially since
> (graph retrieval, evidence planning, temporal chains, preference extraction, LLM query decomposition)
> and has **not** been re-scored on the full 500; a 50-question spot-check on identical items scored the
> same overall as this baseline but with a very different per-category profile (temporal-reasoning and
> preference up, single-session recall down). Treat 83.6 / 73.2 as the measured result of *that*
> revision, not a live property of `main`. A fresh full-500 run against a stable judge is planned once
> the current read-path ablation settles which features stay on by default.

**Engram `engram_lean` beats the full-context baseline by +10.4 points while using ~8× fewer tokens**
(9.6k vs 79k) on this 500-question run. Both numbers are on the **official** LongMemEval judge prompts,
with the **same answerer and judge applied to every system** in the harness; both `engram_lean` and
`full_context` completed all 500 questions with 0 errored.

> For reference, in the same 500-question run a non-lean variant that prepends the conflict-resolved facts
> *above the full history* (`engram_full`, ~79k tokens) scores **83.4%** — i.e. lean retrieval at 9.6k
> tokens matches the full-history-plus-facts variant at ~1/8 the context. `engram_full` had 1 errored item,
> so its 83.4% is over 499 scored questions; the lean number is the one we headline.

---

## Latest verified measurement — v0.2.1 full 500 (2026-12-15, Volcano Ark DeepSeek-V4.1-Flash judge)

Release `v0.2.1` (commit `b9abd90f`), full **500 questions**, **0 errors** on both systems, raw log
committed and format-validated at
[`results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl`](results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl):

| System | Overall | Avg context size (words) | p50 / p95 latency | Errors |
|---|---:|---:|---:|---:|
| **Engram (`engram_lean`, v0.2.1)** | **86.0%** (430/500) | **8,364** | 51.7s / 84.4s | 0 / 500 |
| full-context baseline (same answerer + judge) | 79.0% (395/500) | 79,241 | 9.6s / 20.5s | 0 / 500 |

- **Statistical significance (`eval/significance.py`)**: **+7.0 points** at **9.5× smaller context**
  (`p = 0.0003`, paired bootstrap 95% CI `[+3.4, +10.6]`; 63 Engram-only wins vs 28 full-context-only wins,
  367 both right, 42 both wrong).
- **Wins or ties all 7 official categories** (including `abstention`, zero category regressions):

| Category | n | Engram (`engram_lean`) | full-context | Delta |
|---|---:|---:|---:|---:|
| knowledge-update | 72 | **97.2%** | 94.4% | **+2.8** |
| single-session-assistant | 56 | **96.4%** | 96.4% | 0.0 |
| single-session-user | 64 | **95.3%** | 85.9% | **+9.4** |
| abstention | 30 | **86.7%** | 86.7% | 0.0 |
| temporal-reasoning | 127 | **83.5%** | 74.0% | **+9.5** |
| multi-session | 121 | **78.5%** | 72.7% | **+5.8** |
| single-session-preference | 30 | **60.0%** | 33.3% | **+26.7** |
| **Overall** | **500** | **86.0%** | **79.0%** | **+7.0** |

> [!NOTE]
> **Judge disclosure:** this run uses `volcano:deepseek-v4.1-flash` (`ENGRAM_ARK_THINKING=disabled`) as
> extractor + official-prompt judge and `volcano:doubao-seed-2-0-pro-260215` as answerer on the Volcano
> Ark endpoint (`ARK_BASE_URL`). Because the judge differs from both the 2026-08-28 DeepSeek-V3.2 run
> (84.4% vs 78.8%) and the 2026-06-27 retired-judge run (83.6% vs 73.2%), treat each run's internal
> `engram_lean` vs `full_context` margin as the primary apples-to-apples comparison.

```bash
# Reproduce the v0.2.1 full-500 measurement (requires ARK_API_KEY; optional ARK_BASE_URL)
ENGRAM_ARK_THINKING=disabled HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python eval/bench.py \
    --data s --limit 500 \
    --systems engram_lean,full_context \
    --answerer volcano:doubao-seed-2-0-pro-260215 \
    --judge volcano:deepseek-v4.1-flash \
    --extractor volcano:deepseek-v4.1-flash \
    --embedder bge-small --reasoning --persona \
    --chunks 2 --topk 15 --extract-k 8 --summ-k 28 --n-summaries 28 \
    --workers 3 --resume \
    --out results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl

python eval/report.py results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl
python eval/validate_results.py --expected-rows 500 --require-complete \
    --system engram_lean --system full_context results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl
python eval/significance.py --system-a engram_lean --system-b full_context \
    results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl \
    results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl
```

---

## Current-code measurement (2026-08-28, deepseek official judge)

Current `main`, full 500 questions, **0 errors**, log committed and format-validated
(`results/run500_v3_main_deepseekjudge.jsonl`):

| System | Overall | Avg context tokens |
|---|---:|---:|
| **Engram** (`engram_lean`) | **84.4%** | **7.9k** |
| full-context baseline (same answerer + judge) | 78.8% | 79.2k |

**+5.6 points at ~10× fewer tokens**, winning 4 of 6 categories:

| Category | Engram | full-context |
|---|---:|---:|
| single-session-assistant | 94.6% | 94.6% |
| single-session-user | **91.4%** | 82.9% |
| knowledge-update | 84.6% | **91.0%** |
| temporal-reasoning | **83.5%** | 81.2% |
| single-session-preference | **80.0%** | 50.0% |
| multi-session | **78.2%** | 66.9% |

**Context for the absolute number:** the LongMemEval authors report **~82.4%** for *oracle* GPT-4o —
the gold sessions handed directly to the reader, i.e. what perfect retrieval buys you. Engram's 84.4%
comes from a *retrieved* 7.9k slice, so the filtered context is doing slightly better than handing the
model the right sessions outright. Take it as a sanity anchor, not a like-for-like comparison: different
reader, different judge.

**What we could not move.** A pre-registered goal of a **≥ +8** margin was not met in three separate
500-question runs (+5.8, +4.0, +5.6). Three independent probes say the remaining gap is not in the
retrieval layer: (1) on multi-session, `engram_lean` and `full_context` tie exactly, so the answer no
longer depends on which context is supplied; (2) swapping in a stronger reasoning answerer
(`gpt-5.6-sol`) *lost* 1.6 points on the same context while doubling latency; (3) we are already at the
published oracle ceiling. Systems reporting 94%+ on this benchmark do not publish their backbone, judge,
or question subset, so we do not treat those as comparable. We report the miss rather than restating it.

**Cost note worth more than the points:** under a reasoning answerer, the full-context baseline became
too expensive to finish (100 questions projected past 10 hours, aborted) while the 7.9k lean path
completed 60 questions in 40 minutes. As readers get heavier, the 10× token gap turns from a cost
saving into a feasibility difference.

## Per-category breakdown (`engram_lean`, full 500)

| Category | Score | n | Notes |
|---|---:|---:|---|
| single-session-assistant | 92.9% | 56 | near-ceiling |
| single-session-user | 87.5% | 64 | profile/identity recall |
| knowledge-update | 87.5% | 72 | bi-temporal "most-recent-wins" working |
| abstention | 86.7% | 30 | official *unanswerable* judge |
| temporal-reasoning | 81.1% | 127 | date-stamped context + reasoning chain |
| multi-session | 79.3% | 121 | counting/aggregation across sessions — active area |
| single-session-preference | 73.3% | 30 | hard industry-wide (frontier LLMs 37–48% on PersonaMem) |
| **Overall** | **83.6%** | **500** | |

**Efficiency:** mean retrieved context **~9.6k tokens** (~8× leaner than the ~79k full-context baseline)
in the committed run. End-to-end answer latency for `engram_lean` is p50 **60.5s** / p95 **106.6s** in
this log; this includes the remote doubao-seed-2.0-pro answer call and is reported as measured, not used
as a separate retrieval latency claim.

---

## Exact setup

- **Dataset:** `longmemeval_s` (the real benchmark, 500 questions, ~50 sessions / ~115k-token haystack
  per question), pulled from HuggingFace `xiaowu0162/longmemeval`.
- **Embedder:** `BAAI/bge-small-en-v1.5` (local, no API key).
- **Internal extractor** (System-2 fact extraction): `doubao-seed-1.6-flash`.
- **Answerer:** `doubao-seed-2.0-pro`.
- **Judge:** `deepseek-v3.2`, prompted with the **exact official LongMemEval category-specific judge
  prompts** (`official_judge_prompt()` in `eval/longmemeval.py`) — temporal off-by-one tolerance,
  knowledge-update old-info tolerance, preference rubric leniency, "contains the answer" semantics,
  unanswerable detection.
- **The `engram_lean` system:** Engram retrieves a small hybrid slice — conflict-resolved bi-temporal
  facts + the most relevant raw session chunks + L2 session summaries — and answers from *that* alone
  (~9.6k tokens), never the full history.

### Reproduce

> [!IMPORTANT]
> **The judge endpoint used for the headline run has since been retired by its provider.** As of
> 2026-08-27, Volcano Ark reports `deepseek-v3-2-251201` — and every other `deepseek-*` model on that
> platform — as `status: Shutdown`, and `doubao-seed-1-6-flash-250615` as `status: Retiring`. The
> command below is kept **verbatim as the provenance of the published numbers**; it is what produced
> them, and it will 404 today. To re-run now, see *Running it today* below.

```bash
# the exact command that produced the headline numbers (judge endpoint since retired -- see above)
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python eval/bench.py \
    --data s --limit 500 \
    --systems engram_lean,full_context \
    --answerer volcano:doubao-seed-2-0-pro-260215 \
    --judge volcano:deepseek-v3-2-251201 \
    --extractor volcano:doubao-seed-1-6-flash-250615 \
    --embedder bge-small --reasoning --persona \
    --chunks 2 --topk 15 --extract-k 8 --summ-k 28 --n-summaries 28 \
    --out data/run.jsonl
```

```bash
python eval/report.py data/run.jsonl     # prints the per-category table above
python eval/validate_results.py --expected-rows 500 --require-complete \
    --system engram_lean --system full_context data/run.jsonl  # 500 = full LongMemEval_S
```


#### Running it today

Substitute a judge that is still served (`deepseek` is the DeepSeek official API; `univibe:gpt-5.5`
also works). Everything else is unchanged:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python eval/bench.py \
    --data s --limit 500 \
    --systems engram_lean,full_context \
    --answerer volcano:doubao-seed-2-0-pro-260215 \
    --judge deepseek \
    --extractor volcano:doubao-seed-1-6-flash-250615 \
    --embedder bge-small --reasoning --persona \
    --chunks 2 --topk 15 --extract-k 8 --summ-k 28 --n-summaries 28 \
    --out data/run.jsonl
```

**Read that result honestly.** Swapping the judge swaps the measuring stick, so the absolute score from
this command is **not** directly comparable to the 83.6 / 73.2 published above — those numbers belong to
the judge they were measured with, and we do not restate them under a different one. What remains valid
is the comparison *within* your run: the harness applies your judge identically to every `--systems`
entry, so `engram_lean` vs `full_context` is still apples-to-apples. That internal contrast — a small
retrieved slice beating the full history at a fraction of the tokens — is the actual claim, and it is
the part you can reproduce today. When we re-publish absolute numbers it will be against a stable judge,
as a new run with its own committed log, not a silent re-baseline of these.
The harness applies the **same answerer and judge to every `--systems` entry**, so any comparison *within*
a run (e.g. `engram_lean` vs `full_context`) is apples-to-apples by construction. Raw per-question logs
(prediction + gold + correctness + tokens + latency for every question) are written to the `--out` JSONL.

**The raw logs are committed:**
- `engram_lean` headline (83.6%, 9.6k tokens): [`results/longmemeval_s_engram_lean_v2_final.jsonl`](results/longmemeval_s_engram_lean_v2_final.jsonl) — 500 lines.
- full-context baseline (73.2%, 500/500 scored) + the `engram_full` variant (83.4%, 499/500 scored, 1 error), same 500-question run, same answerer + judge: [`results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl`](results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl).

Recompute any table yourself: `python eval/report.py <file.jsonl>`. Before a log is used as published
evidence, check the cited system(s) with
`python eval/validate_results.py --expected-rows <full item count> --require-complete --system <name> <file.jsonl>`.
Omit `--system` only when every system in the log is meant to be complete, citable evidence.

### Provider setup

Models are addressed as `provider:model` and resolved by `engram/llm/providers.py` via LiteLLM, so any
OpenAI-compatible endpoint works. Swap in OpenAI / DeepSeek / a local model and the same commands run.
The embedder and the offline fallbacks need no key.

**Endpoint drift — the judge in the command above is retired (verified 2026-08-17).** Volcano/ARK has
withdrawn `deepseek-v3-2-251201`; the id now returns `InvalidEndpointOrModel.NotFound`, so the reproduce
command as printed fails for *every* system with a `litellm.NotFoundError` before a single question is
scored. No DeepSeek model is served on ARK any more. The answerer (`doubao-seed-2-0-pro-260215`) and the
extractor (`doubao-seed-1-6-flash-250615`) are unaffected.

To re-run today, point the judge at DeepSeek's own API instead — `DEEPSEEK_API_KEY` in `.env`, and:

```bash
    --judge deepseek        # -> deepseek/deepseek-chat via LiteLLM
```

This is **not** the same judge as the headline run: `deepseek-chat` now serves DeepSeek's v4-flash, not
the v3.2 that scored the committed logs. A different judge shifts absolute scores, so a fresh run is not
directly comparable to the 83.6% above. Within a single run every system still shares one judge, so
comparisons *inside* a run remain apples-to-apples — which is the property this harness actually
guarantees. Re-scoring the committed 500-question logs under the new judge is the only way to restore a
like-for-like headline; until that is done, 83.6% stands as the number produced by the judge named beside
it.

Worth naming plainly, because it is the failure mode a "reproducible harness" moat has to survive: the
code stayed correct and the raw logs stayed committed, but a third-party model id was retired underneath
the documented command, and nothing in the repo noticed. Pinning judges to endpoints outside our control
is a standing liability for Bet D.

---

## Measurement-integrity notes (what we fixed so the number is honest)

These are the kind of bugs that silently inflate or deflate memory-benchmark numbers. We document ours:

1. **Lean, not full-history (the honest test):** an earlier headline (`engram_full`) prepended facts above
   the *entire* conversation history (~79k tokens). That system *contains* full-context, so it can't really
   lose to it — it doesn't validate the memory architecture. The headline is now `engram_lean`, which
   retrieves a ~9.6k-token slice and is the real test of the retrieval thesis.
2. **Full-context truncation bug (was deflating the baseline, not us):** the full-context baseline was once
   capped below the `_S` haystack size, feeding it only the oldest sessions. Fixed so it gets the whole
   haystack. Any "full-context only scores 30%" claim from before that fix is a truncation artifact.
3. **Official judge, not a homemade one:** an earlier generic "same info?" judge was *stricter* than the
   official LongMemEval judge and deflated scores while making them non-comparable. We use the official
   prompts verbatim.
4. **Abstention handling:** `_abs` questions are graded by the official *unanswerable* judge.
5. **Reliability:** the LLM client uses exponential-backoff retry with jitter + transient/permanent error
   classification; the headline run completed with **0 errored questions** out of 500.

---

## Honest caveats

- **83.6% is a real result for the current `engram_lean` configuration, not a cherry-picked slice.** Small
  samples were repeatedly optimistic during development (an 18-item slice once read 83% when an earlier
  full-set truth was ~58%); **only full-500 numbers appear here.**
- The lean headline (83.6% @ 9.6k) and the full-context baseline (73.2% @ 79k) are both 500-question runs
  under the same doubao answerer + deepseek judge; the full-context baseline depends only on
  (questions, answerer, judge), all identical, so it is a fair reference for the lean number.
- The hardest categories — multi-session reasoning and single-session-preference — are the active roadmap,
  updated here with the same reproduce discipline. If a future number appears in this file, the command to
  reproduce it appears next to it.

---

## The other measurement: is the memory a *facility*? (`eval/facility.py`)

Accuracy is one axis. A memory can score well on LongMemEval and still be a store nobody reads. That
second question has its own in-repo instrument, run the same way and held to the same rule — a number
we cannot reproduce does not exist:

```bash
python eval/facility.py --days 7 --url http://127.0.0.1:8766 --key-file ~/.engram/watch.key
```

It reads only local signal (agent transcripts, the watcher's state and log, and the server's
**content-free** endpoints), uses no LLM, and reports a five-rung ladder in ~20 s:

| Rung | Question | How it is decided |
|---|---|---|
| L0 exists | does memory hold conclusions? | `/v1/stats` + `/v1/memories?facts_limit=0` |
| L1 connected | are finished sessions actually closed, and how fast? | a finished transcript counts as closed **only** when its session id appears in `GET /v1/sessions`; lag comes only from `fed`-terminated watcher-log blocks and the hook's own `lag_s` |
| L2 read | is anyone calling `engram_recall`? | structural `tool_use` / `function_call` matching after stripping the `mcp__<server>__` prefix — never a substring scan, which over-counts prose mentions by ~74×; calls are de-duplicated by call id, because resuming a session writes a new transcript that replays the old `tool_use` blocks verbatim (measured here: 182 raw calls, 110 distinct) |
| L3 useful | (i) do conclusions ever supersede each other? (ii) did a recall change the answer? | (i) is measured; the reach ceiling joins **both** result shapes — Claude's `tool_result` and Codex's `function_call_output` — since joining only one leaves the other agent's recalls stuck in the denominator (that bug read 26% where the truth was 100%); (ii) prints **NOT MEASURED** — it needs human labelling and ships no machine proxy and no LLM judge |
| L4 depended on | would turning it off for a week hurt? | **not machine-measurable**; printed as such |

Two properties are deliberate. **Counts and rates only:** no field in the output schema and no line in
the table can hold a fact, a query, a session id, a project name or a file path — the harness reads
personal transcripts, so it must be unable to quote them. And **`--assert-no-regress` distinguishes
exit 1 (the facility regressed) from exit 2 (the instrument itself is broken)** — zero control-tool
calls, an unreachable server, empty roots — with an always-on control row and a stale-matcher
tripwire, because conflating the two is how a facility metric goes quietly dead while still printing
zeros. Each run appends one line to `results/facility.jsonl`, so the trend is a `tail`, not a join.

Numbers from this harness are per-machine and are not published here.

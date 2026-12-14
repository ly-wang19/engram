"""Tunable knobs for retrieval fusion and consolidation. Defaults are sane for the offline demo;
on the eval harness these are tuned per benchmark (never hand-waved -- see CLAUDE.md §4)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Config:
    # --- storage backend selection ---
    storage: str = "memory"  # memory | durable | lancedb
    data_path: Optional[str] = None

    # --- retrieval fusion weights (CLAUDE.md §3.3) ---
    w_sem: float = 1.0  # dense semantic
    w_lex: float = 0.6  # lexical / BM25
    w_graph: float = 0.8  # n-hop graph proximity  (do NOT cut: load-bearing for multi-session cross-session
    #                       links — tuning it down to 0.4 raised dev recall@15 +4.1 but cratered multi-session
    #                       QA -23 on the full set. recall@15 is a misleading proxy; keep graph weight high.)
    w_rec: float = 0.3  # recency decay
    w_sal: float = 0.25  # salience / importance

    # Type-weighted retrieval (MemoryScope `type_ratio`, OMEGA 2x-for-decisions): a durable fact about who
    # the user IS or what they PREFER outranks an incidental mention OF SIMILAR RELEVANCE. Critically the
    # multiplier is applied to the SEMANTIC score — which is ~0 for irrelevant facts — so it can only
    # reorder among already-relevant candidates, never pull an off-topic fact to the top (an earlier
    # version multiplied the fused rank score and wrongly surfaced 'favorite_language' for "where do you
    # work?"). Gentle by design; gated to a real embedder (the hashing fallback's cosines are noise).
    w_type_preference: float = 1.25
    w_type_identity: float = 1.15

    recency_tau_days: float = 45.0
    top_k: int = 5
    candidate_k: int = 24  # per-retriever candidate pool before fusion

    # Candidate generation (scale path; CLAUDE.md Bet E). OFF by default: the retriever scans ALL of a
    # user's live facts (exact, fine to ~thousands).
    #   * `bounded_candidates`: unions a lexical inverted index + vector search + graph-anchor facts and
    #     completes single-valued conflict slots (engram/store/indexed.py). Provably identical to the full
    #     scan when `candidate_pool` >= live fact count (tests/test_bounded_candidates.py).
    #   * `ann_candidates`: legacy alias kept for backwards compatibility with existing callers/tests.
    bounded_candidates: bool = False
    candidate_pool: int = 400  # per-channel candidate budget before fusion when bounded_candidates is on
    candidate_vector_channel: bool = True  # include vector channel in bounded_candidates (recall-safe default)
    rerank_segment_words: int = 300  # max words per segment for cross-encoder reranking of long sessions
    ann_candidates: bool = False
    ann_pool: int = 200  # nearest candidates to pull from the ANN index when ann_candidates is on
    rrf_k: int = 60  # Reciprocal Rank Fusion constant
    max_hops: int = 2  # multi-hop planner depth
    max_hot_facts: int = 10_000  # heat-tier cap; cold facts remain durable and can page back on hot miss
    abstain_threshold: float = 0.45  # abstain if no attribute match AND best semantic sim below this
    evidence_planner: bool = True  # benchmark-neutral query -> evidence-shape routing for lean_context
    evidence_budgeting: bool = True  # intent-aware context packing instead of equal/raw truncation
    packing_summary_fallback: bool = False  # restore existing summaries when raw detail is cut (monotonic reserve)
    focused_excerpts: bool = False  # extract query-focused turn micro-excerpts across main-query top-K sessions
    focused_excerpts_k: int = 10  # main-query candidate sessions scanned for focused micro-excerpts
    update_recency_anchor: bool = False  # anchor current-state queries with the newest matching session + progression
    explicit_preference_extraction: bool = True  # extract I like/prefer/avoid style preference facts
    preference_object_filter: bool = True  # suppress weak explicit preference objects like "it"/"these ideas"
    preference_object_normalization: bool = True  # canonicalize "sound/idea of X" preference objects to X
    preference_reversal_extraction: bool = True  # extract high-confidence "no longer like X" preference updates
    numeric_aggregation_candidates: bool = True  # extract money/hour/page rows for count/sum questions
    aggregation_recall_expansion: bool = True  # expand count/sum queries into high-recall evidence lookups
    aggregation_constraint_filter: bool = True  # mark numeric candidates that violate query constraints as EXCLUDE
    aggregation_pool_boost: bool = True  # count/list/sum questions consolidate a wider session pool (they need every occurrence)
    procedural_extraction: bool = True  # extract durable runbooks/how-to steps into typed procedure facts
    # Characters of an agent-session transcript kept in memory (0 = all). Codex sessions average ~83k
    # parsed chars and a year of them does not fit a desktop process; the summary and conclusions passes
    # already read only a 24k head+tail window, and the transcript itself stays in the agent's own file.
    agent_session_max_chars: int = 0
    session_outcomes: bool = True  # distil each session into decision/finding/lesson facts (one LLM
    #   call per session). ON by default. "The read path must stay byte-identical" was the reason to keep
    #   it off, and it is now the evidence that flipping it is safe: (1) nothing under eval/ calls
    #   close_session (grep: zero hits), so no published number can move — and eval/bench.py passes
    #   --embedder explicitly, so server-side defaults never reach the harness at all; (2) service.py
    #   leaves self.llm = None unless ENGRAM_LLM is set, and the outcomes branch in close_session is
    #   guarded by `self.llm is not None`, so pytest and quickstart produce zero outcomes, zero LLM calls
    #   and zero new deps — the zero-setup invariant is untouched. A knob would be dead UI: the console
    #   and the MCP tool both close sessions through the server default and so cannot reach the feature
    #   at all while it is off. ENGRAM_SESSION_OUTCOMES=0 is the operator escape hatch.
    summary_fallback: bool = True  # answer from derived session summaries when facts cannot answer
    summary_fallback_k: int = 6  # candidate summaries inspected by the fallback before abstaining
    procedural_memory: bool = True  # surface standing rules/how-to memories as a typed derived read layer
    procedural_memory_k: int = 6  # candidate procedural facts inspected before abstaining or context packing
    chain_evidence: bool = True  # include bounded supersedes/evolution chains for retrieved facts
    temporal_history_queries: bool = True  # answer before/previous/former queries from supersession chains
    chain_current_first: bool = True  # lead the evolution block with the CURRENT value per slot, then its history
    provenance_chunk_promotion: bool = True  # promote retrieved facts' source episodes into raw chunks
    provenance_evidence: bool = True  # include compact raw source episodes for retrieved fact provenance
    graph_proximity: bool = True  # n-hop graph proximity scoring / traversal ablation switch
    graph_relation_awareness: bool = True  # query-conditioned predicate weighting inside graph proximity
    graph_path_reinforcement: bool = True  # PPR-style boost when multiple paths support the same graph node
    graph_self_anchor: bool = True  # anchor first-person/user queries to the user's own graph node
    graph_entity_alias_anchor: bool = True  # anchor unique entity-name/alias tokens (e.g. "Moonshot" -> Moonshot AI)
    graph_negative_constraints: bool = True  # honor not/except/excluding entity constraints in graph retrieval
    planner_location_chains: bool = True  # let multi-hop planner answer based_in/located_in/headquarters chains
    planner_project_chains: bool = True  # let multi-hop planner walk works_on/project -> based_in chains
    planner_llm_decomposition: bool = True  # let the LLM decompose multi-hop queries (adds a read-path LLM call); off => offline keyword map

    # --- consolidation ---
    salience_decay_per_day: float = 0.02
    access_boost: float = 0.5
    embed_dim: int = 256
    # semantic conflict detection: invalidate a stale fact when a later same-subject fact is this
    # embedding-near (same attribute, different free-form predicate). Tuned on the harness.
    conflict_sim_threshold: float = 0.80
    # escalate borderline conflicts (similarity just below threshold) to an LLM adjudicator (§3.2 step 3).
    # Off by default: keeps consolidation LLM-free per fact (Bet C); enable for max precision.
    conflict_llm_escalation: bool = False
    # System-2 LLM conflict DETECTION for the ambiguous tail: surface suspected conflicts the cheap rules
    # can't enumerate as pending items for the USER to confirm (never auto-resolved). Off by default so
    # offline / tests stay deterministic; enable in production for the detect->confirm loop.
    conflict_detection: bool = False

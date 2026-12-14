"""Tests for v0.2.0 read-path algorithm upgrades:
  1. Query-focused multi-session micro-excerpt extraction (EN + CJK).
  2. Recency-anchored state progression for current-state / knowledge-update queries.
  3. Monotonic summary-reserve borrowing in `_pack_lean_blocks` at tight budgets.
  4. Default-off parity: enabling nothing leaves default lean_context behavior unchanged.
"""
from __future__ import annotations

import pytest

from engram import Config, Memory
from engram.retrieve.excerpts import (
    extract_focused_excerpts,
    format_state_evolution_excerpts,
    select_recency_anchor,
)
from engram.types import Episode
from engram.util import fmt_date


def _ep(content: str, sid: str, ts: float, summary: str = "", user: str = "u") -> Episode:
    return Episode(
        content=content,
        user_id=user,
        session_id=sid,
        event_time=ts,
        summary=summary,
    )


def test_focused_excerpts_captures_multi_session_items_chronologically():
    # Six sessions scattered across dates; each has noisy chatter plus one target workshop mention.
    chatter = "Assistant: Sure, let me explain standard Python tooling and project layouts.\n" * 6
    eps = [
        _ep(chatter + "User: I attended the Rust Ownership workshop today.", "s4", 1700300000),
        _ep(chatter + "User: I attended the GraphQL Federation workshop this afternoon.", "s2", 1700100000),
        _ep(chatter + "User: I attended the CUDA Kernels workshop yesterday.", "s3", 1700200000),
        _ep(chatter + "User: Today I bought groceries and cooked pasta.", "s_noise", 1700150000),
        _ep(chatter + "User: I attended the Distributed Consensus workshop.", "s1", 1700000000),
    ]
    out = extract_focused_excerpts(
        "How many workshops have I attended?",
        eps,
        exclude_ids={eps[0].id},  # s4 already shown as full detail
        max_sessions=6,
        max_chars_per_session=240,
        max_total_chars=1800,
    )
    assert out.startswith("FOCUSED SESSION EXCERPTS")
    assert "Distributed Consensus workshop" in out
    assert "GraphQL Federation workshop" in out
    assert "CUDA Kernels workshop" in out
    # Excluded detail session and unrelated noise session are omitted.
    assert "Rust Ownership workshop" not in out
    assert "cooked pasta" not in out
    # Strictly chronological order (s1 -> s2 -> s3).
    assert out.index("Distributed Consensus") < out.index("GraphQL Federation") < out.index("CUDA Kernels")
    assert len(out) <= 1800


def test_focused_excerpts_supports_cjk_queries():
    eps = [
        _ep("助手：好的，今天继续排查构建日志。\n用户：第一季度我们完成了核心网关迁移。", "zh1", 1700000000),
        _ep("助手：收到。\n用户：第二季度我们完成了多租户权限迁移。", "zh2", 1700100000),
        _ep("用户：中午吃了牛肉面。", "zh3", 1700200000),
    ]
    out = extract_focused_excerpts("我们完成了哪些迁移？", eps)
    assert "核心网关迁移" in out
    assert "多租户权限迁移" in out
    assert "牛肉面" not in out
    assert out.index("核心网关迁移") < out.index("多租户权限迁移")


def test_recency_anchor_rescues_brief_recent_update_over_older_verbose_session():
    old_verbose = _ep(
        "User: My 5k running personal record is 27:12. I ran the 5k race at the park.\n"
        "Assistant: Congratulations on your 5k running record of 27:12!",
        "s_old",
        1700000000,
    )
    mid_unrelated = _ep(
        "User: I painted my bedroom wall light blue today.",
        "s_noise",
        1700500000,
    )
    new_brief = _ep(
        "User: Quick update — I beat my 5k personal record today: 25:50!",
        "s_new",
        1700400000,
    )
    anchor = select_recency_anchor(
        "What is my current 5k personal record?",
        [old_verbose, mid_unrelated, new_brief],
        detail_eps=[old_verbose],
    )
    assert anchor is new_brief

    prog = format_state_evolution_excerpts(
        "What is my current 5k personal record?",
        [old_verbose, new_brief],
    )
    assert "STATE PROGRESSION" in prog
    assert "[EARLIER" in prog and "27:12" in prog
    assert "[LATEST" in prog and "25:50" in prog
    assert prog.index("27:12") < prog.index("25:50")


def test_lean_context_wires_focused_excerpts_and_update_recency_when_enabled():
    cfg = Config(focused_excerpts=True, update_recency_anchor=True)
    mem = Memory(config=cfg)
    t0 = 1700000000.0
    mem.add("User: My planned summer vacation destination is Hawaii. I booked flights to Hawaii.", user_id="u", session_id="s1", event_time=t0)
    mem.add("User: Update on my summer vacation destination: we switched from Hawaii to Paris.", user_id="u", session_id="s2", event_time=t0 + 86400 * 20)
    mem.add("User: I attended the Ceramic Pottery workshop.", user_id="u", session_id="s3", event_time=t0 + 86400 * 30)
    mem.add("User: I attended the Watercolor Painting workshop.", user_id="u", session_id="s4", event_time=t0 + 86400 * 35)
    mem.add("User: I attended the Wood Carving workshop.", user_id="u", session_id="s5", event_time=t0 + 86400 * 40)

    # Current-state query should include STATE PROGRESSION with Paris marked LATEST.
    ctx_update = mem.lean_context(
        "What is my current summer vacation destination?",
        user_id="u",
        persona=False,
        n_chunks=1,
    )
    assert "STATE PROGRESSION" in ctx_update
    assert "[LATEST" in ctx_update and "Paris" in ctx_update

    # Aggregation query with n_chunks=1 should surface the remaining workshops in FOCUSED SESSION EXCERPTS.
    ctx_agg = mem.lean_context(
        "How many workshops have I attended?",
        user_id="u",
        persona=False,
        n_chunks=1,
    )
    assert "FOCUSED SESSION EXCERPTS" in ctx_agg
    found = sum(w in ctx_agg for w in ("Ceramic Pottery", "Watercolor Painting", "Wood Carving"))
    assert found == 3


@pytest.mark.parametrize("budget", [400, 700, 1200])
def test_monotonic_summary_reserve_preserves_existing_summaries_and_recovers_truncated_raw(budget):
    """At tight budgets, enabling packing_summary_fallback must keep BOTH the tail of existing
    summaries AND the fallback summary for a truncated detail session without exceeding budget."""
    mem = Memory(config=Config(
        evidence_planner=False,
        evidence_budgeting=True,
        packing_summary_fallback=False,
        provenance_chunk_promotion=False,
        provenance_evidence=False,
        chain_evidence=False,
    ))
    user = mem.resolver.resolve("u")
    ep_long = _ep("Padding detail chatter. " * 120 + "SECRET_TAIL", "s_detail", 1700000100,
                  summary="RECOVERED_DETAIL_SUMMARY", user=user)

    heading = "SESSION SUMMARIES (relevant, chronological):\n"
    sum_cap = mem._evidence_block_cap("summaries", budget, None)
    tail_marker = "EXISTING_SUMMARY_TAIL"
    # Fill existing summary block right up to its baseline cap.
    existing_body = "x" * max(1, sum_cap - len(heading) - len(tail_marker)) + tail_marker
    summary_block = heading + existing_body
    raw_block = (
        "RELEVANT CONVERSATIONS (full detail):\n"
        f"[{fmt_date(ep_long.event_time)}] (session: {ep_long.session_id})\n{ep_long.content}"
    )
    blocks = [summary_block, raw_block]

    before = mem._pack_lean_blocks(blocks, budget, None, [ep_long])
    assert tail_marker in before
    assert "RECOVERED_DETAIL_SUMMARY" not in before

    mem.config.packing_summary_fallback = True
    after = mem._pack_lean_blocks(blocks, budget, None, [ep_long])
    assert len(after) <= budget
    assert tail_marker in after, "Existing summary tail was evicted by fallback!"
    assert "RECOVERED_DETAIL_SUMMARY" in after, "Truncated detail summary was not recovered!"
    assert after.count("SESSION SUMMARIES") == 1


def test_new_readpath_flags_default_off():
    cfg = Config()
    assert cfg.bounded_candidates is False
    assert cfg.focused_excerpts is False
    assert cfg.update_recency_anchor is False
    assert cfg.packing_summary_fallback is False


def test_multiline_assistant_bullets_stay_tagged_and_lose_to_user_turn():
    """Continuation bullet lines inside an assistant reply must stay under the assistant role
    and never outscore the user's own dated statement on a first-person query."""
    ep = _ep(
        "user: That's fascinating! I attended the Ancient Civilizations exhibit at the Metropolitan Museum of Art today.\n"
        "assistant: Here are more art-related events you might enjoy:\n"
        "* **ISAW lecture series**: Hosts art-related events and ancient history lectures.\n"
        "* **Downtown Gallery Walk**: Monthly art-related event with local artists.\n"
        "* **Sculpture Symposium**: Annual art-related event held in autumn.",
        "s_art",
        1700000000,
    )
    out = extract_focused_excerpts(
        "I mentioned that I participated in an art-related event two weeks ago. Where was that event held at?",
        [ep],
        max_chars_per_session=260,
    )
    assert "Metropolitan Museum of Art" in out
    assert "ISAW lecture series" not in out


def test_quantitative_bonus_and_sentence_centered_excerpt_preserve_tail_amount():
    """On spending/extremum queries, turns with numeric/currency evidence outrank generic chatter,
    and sentence-centered clipping preserves the amount even when it sits at the end of a long turn."""
    long_filler = "I have been planning weekly meals with chicken breast and vegetables for the whole family. " * 4
    ep = _ep(
        f"user: {long_filler}By the way, I placed an online order with Thrive Market last month and spent around $150.\n"
        "assistant: Thrive Market is great for sustainable grocery shopping!\n"
        "user: Speaking of grocery shopping, can you recommend reusable bags for grocery shopping?",
        "s_thrive",
        1700000000,
    )
    out = extract_focused_excerpts(
        "Which grocery store did I spend the most money at in the past month?",
        [ep],
        max_chars_per_session=240,
    )
    assert "Thrive Market" in out
    assert "$150" in out


def test_first_person_user_turn_preference_avoids_assistant_recommendation_wall():
    ep = _ep(
        "user: I used fresh lime juice in my cocktail recipe last night.\n"
        "assistant: You should also try orange zest, blood orange, yuzu, and tangerine in cocktails!",
        "s_citrus",
        1700000000,
    )
    out = extract_focused_excerpts(
        "How many different types of citrus fruits have I used in my cocktail recipes?",
        [ep],
        max_chars_per_session=480,
    )
    assert "lime juice" in out
    assert "blood orange" not in out


def test_relevance_first_chronological_summary_selection_keeps_high_rank_newer_session():
    """When verbose summaries exceed the summary cap, high-relevance newer sessions must survive
    (selected by relevance first, then sorted chronologically), and redundant Date echo lines stripped."""
    mem = Memory(config=Config(evidence_budgeting=True, evidence_planner=False))
    user = "u"
    base_ts = 1700000000.0
    # 18 older, verbose noise sessions
    for i in range(18):
        ep = mem.add(f"user: Routine gardening log entry {i} about soil and compost.", user_id=user, session_id=f"old_{i}", event_time=base_ts + i * 86400)
        ep.summary = f"- Date: {fmt_date(ep.event_time)}\n- Routine gardening summary {i}: " + ("compost details " * 55)
        ep.summary_embedding = mem.embedder.embed(ep.summary)
        mem.summary_vec.upsert(ep.id, ep.summary_embedding, ep)
    # 1 newer, highly relevant target session
    target = mem.add("user: I visited the Metropolitan Museum of Art Ancient Civilizations exhibit.", user_id=user, session_id="s_met", event_time=base_ts + 30 * 86400)
    target.summary = f"- Date: {fmt_date(target.event_time)}\n- Attended Ancient Civilizations exhibit at Metropolitan Museum of Art."
    target.summary_embedding = mem.embedder.embed(target.summary)
    mem.summary_vec.upsert(target.id, target.summary_embedding, target)

    # Tight budget (12000c => summary cap ~4200c) forces summary selection below all 19 summaries.
    ctx = mem.lean_context(
        "Where was the Ancient Civilizations art exhibit held?",
        user_id=user,
        n_summaries=25,
        n_chunks=0,
        n_facts=0,
        persona=False,
        char_budget=12_000,
    )
    assert "Metropolitan Museum of Art" in ctx
    assert "- Date:" not in ctx
    # Rendered summary dates stay strictly non-decreasing (chronological).
    import re
    summ_part = ctx.split("SESSION SUMMARIES")[1]
    dates = re.findall(r"- \[(\d{4}-\d{2}-\d{2})\]", summ_part)
    assert dates == sorted(dates) and len(dates) >= 2


def test_extremum_aggregation_and_temporal_subqueries():
    from engram.retrieve.evidence import plan_evidence

    ext = plan_evidence("Which grocery store did I spend the most money at in the past month?")
    assert ext.aggregation is True

    order = plan_evidence(
        "Which three events happened in order from first to last: the museum tour, the jazz concert, and the hiking trip?"
    )
    assert order.timeline is True
    assert any("museum tour" in s.lower() for s in order.subqueries)
    assert any("jazz concert" in s.lower() for s in order.subqueries)
    assert any("hiking trip" in s.lower() for s in order.subqueries)

    age = plan_evidence("How old was I when I moved to Seattle?")
    assert any("age" in s.lower() for s in age.subqueries)
    assert any("seattle" in s.lower() for s in age.subqueries)

    # Guardrail: wake-up time multi-session lookup keeps aggregation coverage intact.
    wake = plan_evidence("What time do I wake up on Tuesdays and Thursdays?")
    assert wake.aggregation is True


def test_aggregation_candidates_sorted_chronologically():
    from engram.retrieve.aggregate import AggregationCandidate, dedupe_aggregation_candidates

    cands = [
        AggregationCandidate(
            canonical_item="zebra exhibit",
            raw_item="zebra exhibit",
            item_type="event",
            action="visited",
            action_raw="visited",
            date=1678406400.0,  # 2023-03-10
            evidence="Visited zebra exhibit",
            include=True,
        ),
        AggregationCandidate(
            canonical_item="alpine museum",
            raw_item="alpine museum",
            item_type="event",
            action="visited",
            action_raw="visited",
            date=1684540800.0,  # 2023-05-20
            evidence="Visited alpine museum",
            include=True,
        ),
        AggregationCandidate(
            canonical_item="modern gallery",
            raw_item="modern gallery",
            item_type="event",
            action="visited",
            action_raw="visited",
            date=1672876800.0,  # 2023-01-05
            evidence="Visited modern gallery",
            include=True,
        ),
    ]
    ordered = dedupe_aggregation_candidates(cands)
    assert [c.canonical_item for c in ordered] == ["modern gallery", "zebra exhibit", "alpine museum"]


def test_deferred_profile_and_deduped_timeline_in_lean_context():
    mem = Memory(config=Config(evidence_planner=True))
    t0 = 1700000000.0
    mem.add("user: I moved to Portland in spring.", user_id="u", session_id="s1", event_time=t0)
    mem.add("user: I started cycling to work in summer.", user_id="u", session_id="s2", event_time=t0 + 86400 * 60)
    mem.consolidate()
    mem._persona_at = lambda _u, _a: "Lives in Portland; enjoys cycling and espresso."

    # Preference query keeps USER PROFILE leading at the top.
    ctx_pref = mem.lean_context("Can you recommend a nice bicycle helmet for me?", user_id="u", persona=True)
    assert ctx_pref.startswith("USER PROFILE:")

    # Pure temporal query defers USER PROFILE after primary evidence and avoids duplicating FACTS + TIMELINE.
    ctx_temp = mem.lean_context(
        "Which happened first, moving to Portland or starting cycling?",
        user_id="u",
        persona=True,
        timeline=True,
    )
    assert "TIMELINE (oldest to newest" in ctx_temp
    assert "FACTS (current, dated):" not in ctx_temp
    assert "USER PROFILE:" in ctx_temp
    assert ctx_temp.index("TIMELINE (oldest to newest") < ctx_temp.index("USER PROFILE:")

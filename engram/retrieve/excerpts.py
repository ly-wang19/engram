"""Query-focused turn micro-excerpts and recency-anchored state progression.

Why this module exists (diagnosed on LongMemEval_S full-500 failure logs):
  1. Multi-session counting/aggregation & temporal ordering need COVERAGE across 4-10 relevant
     sessions, not just the top-2 full transcripts. Expanding 10 whole sessions blows up the lean
     token budget; squashing sessions 3..10 into lossy summaries drops countable items and exact
     dates. Extracting only the query-matching turn (±1 context turn) per candidate session keeps
     token cost tiny while lifting multi-session coverage without replaying full transcripts.
  2. Current-state / knowledge-update queries fail when an older, longer session outranks a brief,
     more recent update turn. Guaranteeing the newest relevant session a reserved slot and presenting
     matching turns strictly oldest -> [LATEST] makes updates unmistakable to the answerer.

Pure stdlib, deterministic, works for both ASCII and CJK (uses engram.util.content_term).
"""
from __future__ import annotations

import math
import re
from typing import Iterable, Optional

from ..types import Episode
from ..util import content_term, fmt_date, stem, tokenize

__all__ = [
    "extract_focused_excerpts",
    "select_recency_anchor",
    "format_state_evolution_excerpts",
]

_STOP = frozenset({
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "the", "and", "for", "with", "from", "that", "this", "these", "those",
    "have", "has", "had", "did", "does", "was", "were", "are", "been", "being",
    "can", "could", "would", "should", "will", "about", "into", "over", "after",
    "before", "during", "between", "many", "much", "total", "all", "every", "each",
    "now", "currently", "current", "latest", "recent", "recently", "still", "today",
    "user", "assistant", "session", "tell", "remind", "know",
})
_TURN_SPLIT_RE = re.compile(r"\n+")
_QUOTED_RE = re.compile(r"'([^']+)'|\"([^\"]+)\"")


def _query_terms(query: str, subqueries: Iterable[str] = ()) -> tuple[set[str], list[str]]:
    terms: set[str] = set()
    phrases: list[str] = []
    for text in (query, *subqueries):
        for a, b in _QUOTED_RE.findall(text or ""):
            phrase = (a or b).strip().lower()
            if len(phrase) >= 3:
                phrases.append(phrase)
        for tok in tokenize(text or ""):
            st = stem(tok)
            if content_term(st) and st not in _STOP and not st.isdigit():
                terms.add(st)
    return terms, phrases


def _split_turns(content: str) -> list[str]:
    turns = [line.strip() for line in _TURN_SPLIT_RE.split(content or "") if line.strip()]
    return turns


def _best_turn_excerpt(
    content: str,
    terms: set[str],
    phrases: list[str],
    idf: dict[str, float],
    max_chars: int = 480,
) -> tuple[float, str]:
    """Return (score, compact turn window) for the highest-signal turn in an episode."""
    turns = _split_turns(content)
    if not turns or not (terms or phrases):
        return 0.0, ""

    best_idx = -1
    best_score = 0.0
    turn_scores: list[float] = []
    for idx, turn in enumerate(turns):
        low = turn.lower()
        toks = {stem(t) for t in tokenize(turn) if content_term(stem(t))}
        overlap = terms & toks
        score = sum(idf.get(t, 1.0) for t in overlap)
        for p in phrases:
            if p in low:
                score += 3.0
        # Slight preference for user-authored statements when tying with long assistant replies.
        if low.startswith(("user:", "me:", "我:")):
            score *= 1.15
        turn_scores.append(score)
        if score > best_score:
            best_score = score
            best_idx = idx

    if best_score <= 0.0 or best_idx < 0:
        return 0.0, ""

    # Include the matched turn and up to one neighboring context turn when it fits cleanly.
    selected = [best_idx]
    if best_idx + 1 < len(turns) and len(turns[best_idx]) + len(turns[best_idx + 1]) + 3 <= max_chars:
        selected.append(best_idx + 1)
    elif best_idx - 1 >= 0 and len(turns[best_idx - 1]) + len(turns[best_idx]) + 3 <= max_chars:
        selected.insert(0, best_idx - 1)

    snippet = " | ".join(turns[i] for i in selected)
    if len(snippet) > max_chars:
        snippet = snippet[: max(0, max_chars - 1)].rstrip() + "…"
    return best_score, snippet


def _term_idf(episodes: list[Episode], terms: set[str]) -> dict[str, float]:
    if not episodes or not terms:
        return {}
    n = len(episodes)
    df: dict[str, int] = {t: 0 for t in terms}
    for ep in episodes:
        toks = {stem(t) for t in tokenize(ep.content)}
        for t in terms:
            if t in toks:
                df[t] += 1
    return {t: math.log(1.0 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}


def extract_focused_excerpts(
    query: str,
    episodes: list[Episode],
    *,
    subqueries: Iterable[str] = (),
    exclude_ids: set[str] | None = None,
    max_sessions: int = 8,
    max_chars_per_session: int = 480,
    max_total_chars: int = 3600,
) -> str:
    """Extract compact, date-stamped turn micro-excerpts from candidate sessions beyond full chunks.

    Sessions are ranked by query-term IDF match to select the top `max_sessions`, then rendered in
    strict chronological order so counting, listing, and temporal ordering work directly off dated
    primary evidence rather than lossy summaries.
    """
    excluded = exclude_ids or set()
    pool = [ep for ep in episodes if ep.id not in excluded and (ep.content or "").strip()]
    if not pool:
        return ""
    terms, phrases = _query_terms(query, subqueries)
    if not (terms or phrases):
        return ""

    idf = _term_idf(pool, terms)
    hits: list[tuple[float, Episode, str]] = []
    for ep in pool:
        score, snippet = _best_turn_excerpt(
            ep.content, terms, phrases, idf, max_chars=max_chars_per_session
        )
        if score > 0.0 and snippet:
            hits.append((score, ep, snippet))

    if not hits:
        return ""

    hits.sort(key=lambda item: (-item[0], -item[1].event_time, item[1].id))
    chosen = hits[:max_sessions]
    # Render chronologically so multi-session counts and temporal orderings read top-to-bottom.
    chosen.sort(key=lambda item: (item[1].event_time, item[1].id))

    header = "FOCUSED SESSION EXCERPTS (chronological, matched turns):\n"
    lines: list[str] = []
    used = len(header)
    for _score, ep, snippet in chosen:
        date = ep.metadata.get("date") or fmt_date(ep.event_time)
        line = f"- [{date}] (session: {ep.session_id}) {snippet}"
        if lines and used + len(line) + 1 > max_total_chars:
            break
        lines.append(line)
        used += len(line) + 1
    if not lines:
        return ""
    return header + "\n".join(lines)


def select_recency_anchor(
    query: str,
    candidate_episodes: list[Episode],
    detail_eps: list[Episode],
    *,
    subqueries: Iterable[str] = (),
    min_term_hits: int = 1,
) -> Optional[Episode]:
    """Return the most recent relevant candidate episode if it is newer than all `detail_eps`.

    Used on current-state / knowledge-update queries so a brief, recent update turn is never crowded
    out of detail context by an older, denser session discussing the same topic.
    """
    terms, phrases = _query_terms(query, subqueries)
    if not (terms or phrases):
        return None
    detail_ids = {ep.id for ep in detail_eps}
    latest_detail_time = max((ep.event_time for ep in detail_eps), default=float("-inf"))

    # Require enough content overlap so an unrelated recent chat cannot displace a relevant session.
    needed = min(max(1, min_term_hits), len(terms)) if terms else 0
    best: Optional[Episode] = None
    for ep in candidate_episodes:
        if ep.id in detail_ids or ep.event_time <= latest_detail_time:
            continue
        low = (ep.content or "").lower()
        phrase_hit = any(p in low for p in phrases)
        toks = {stem(t) for t in tokenize(ep.content)}
        term_hits = len(terms & toks)
        if not phrase_hit and term_hits < needed:
            continue
        if best is None or (ep.event_time, ep.id) > (best.event_time, best.id):
            best = ep
    return best


def format_state_evolution_excerpts(
    query: str,
    episodes: list[Episode],
    *,
    subqueries: Iterable[str] = (),
    max_sessions: int = 6,
    max_chars_per_session: int = 360,
) -> str:
    """Render matched turns across dated sessions as an explicit oldest -> [LATEST] progression."""
    if not episodes:
        return ""
    terms, phrases = _query_terms(query, subqueries)
    if not (terms or phrases):
        return ""
    idf = _term_idf(episodes, terms)
    hits: list[tuple[float, Episode, str]] = []
    for ep in episodes:
        score, snippet = _best_turn_excerpt(
            ep.content, terms, phrases, idf, max_chars=max_chars_per_session
        )
        if score > 0.0 and snippet:
            hits.append((score, ep, snippet))
    if len(hits) < 2:
        return ""

    # Always keep the newest matching session plus the strongest earlier sessions.
    hits.sort(key=lambda item: (item[1].event_time, item[1].id))
    newest = hits[-1]
    earlier = sorted(hits[:-1], key=lambda item: (-item[0], -item[1].event_time))[: max(1, max_sessions - 1)]
    ordered = sorted(earlier + [newest], key=lambda item: (item[1].event_time, item[1].id))

    lines = ["STATE PROGRESSION (oldest to LATEST — prefer LATEST for current value):"]
    for idx, (_score, ep, snippet) in enumerate(ordered):
        date = ep.metadata.get("date") or fmt_date(ep.event_time)
        tag = "LATEST" if idx == len(ordered) - 1 else "EARLIER"
        lines.append(f"- [{tag} {date}] (session: {ep.session_id}) {snippet}")
    return "\n".join(lines)

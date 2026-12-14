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
_SPEAKER_LINE_RE = re.compile(
    r"^(?:user|assistant|me|human|ai|bot|system|用户|助手|我)\s*[:：]",
    re.IGNORECASE,
)
_QUOTED_RE = re.compile(r"'([^']+)'|\"([^\"]+)\"")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+")
_QUANT_QUERY_RE = re.compile(
    r"\b(?:how\s+(?:many|much|old|long)|spent|spend|cost|price|money|amount|total|number|"
    r"most|least|highest|lowest|biggest|largest|smallest|longest|shortest|cheapest|what\s+time)\b|"
    r"多少|几个|花了|多少钱|几岁|几点",
    re.IGNORECASE,
)
_NUM_EVIDENCE_RE = re.compile(
    r"(?:\$\s*\d|\b\d+(?:[.,:/]\d+)?\s*(?:%|am|pm|dollars?|usd|years?|months?|weeks?|days?|"
    r"hours?|minutes?|miles?|km|lbs?|kg|pages?|coins?)?\b)",
    re.IGNORECASE,
)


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
    """Group multi-line transcripts by speaker prefix so assistant bullet walls stay tagged.

    Plain non-dialogue notes without speaker prefixes fall back to line splitting.
    """
    lines = [line.strip() for line in _TURN_SPLIT_RE.split(content or "") if line.strip()]
    if not lines:
        return []
    if not any(_SPEAKER_LINE_RE.match(ln) for ln in lines):
        return lines
    turns: list[str] = []
    for ln in lines:
        if _SPEAKER_LINE_RE.match(ln) or not turns:
            turns.append(ln)
        else:
            turns[-1] = f"{turns[-1]} {ln}"
    return turns


_FIRST_PERSON_USER_RE = re.compile(
    r"\b(?:have\s+i|did\s+i|do\s+i|am\s+i|was\s+i|my\s+|i\s+have|i\s+used|i\s+bought|i\s+attended|"
    r"i\s+completed|i\s+spent|i\s+mentioned|i\s+participated|i\s+visited|i\s+moved)\b|"
    r"我(?:用过|买过|去过|参加过|完成|花了|提到|有几个|有多少)",
    re.IGNORECASE,
)
_ASSISTANT_QUERY_RE = re.compile(
    r"\b(?:you\s+recommend|you\s+suggest|you\s+mention|your\s+recommendation|did\s+you\s+say|assistant)\b|"
    r"你推荐|你建议|你提到",
    re.IGNORECASE,
)


def _prefers_user_turns(query: str) -> bool:
    return bool(_FIRST_PERSON_USER_RE.search(query or "")) and not bool(_ASSISTANT_QUERY_RE.search(query or ""))


def _needs_quantitative_evidence(query: str) -> bool:
    return bool(_QUANT_QUERY_RE.search(query or ""))


def _is_user_turn(turn: str) -> bool:
    low = turn.lstrip().lower()
    return low.startswith(("user:", "me:", "human:", "我:", "用户:", "我：", "用户："))


def _is_assistant_turn(turn: str) -> bool:
    low = turn.lstrip().lower()
    return low.startswith(("assistant:", "ai:", "bot:", "助手:", "助手："))


def _score_span(
    text: str,
    terms: set[str],
    phrases: list[str],
    idf: dict[str, float],
    *,
    needs_quant: bool = False,
) -> float:
    low = text.lower()
    toks = {stem(t) for t in tokenize(text) if content_term(stem(t))}
    score = sum(idf.get(t, 1.0) for t in (terms & toks))
    for p in phrases:
        if p in low:
            score += 3.0
    if score > 0.0 and needs_quant and _NUM_EVIDENCE_RE.search(text):
        score += 1.5
    return score


def _centered_turn_snippet(
    turn: str,
    terms: set[str],
    phrases: list[str],
    idf: dict[str, float],
    max_chars: int,
    *,
    needs_quant: bool = False,
) -> str:
    """Keep the highest-signal sentence window inside an oversized turn instead of naive prefix clipping."""
    if len(turn) <= max_chars:
        return turn
    prefix = ""
    body = turn
    m = _SPEAKER_LINE_RE.match(turn)
    if m:
        prefix = turn[: m.end()] + " "
        body = turn[m.end() :].lstrip()
    avail = max(32, max_chars - len(prefix))
    sents = [s.strip() for s in _SENTENCE_SPLIT_RE.split(body) if s.strip()]
    if len(sents) <= 1:
        clipped = body[: max(0, avail - 1)].rstrip() + "…"
        return (prefix + clipped)[:max_chars]

    scored = [
        (_score_span(s, terms, phrases, idf, needs_quant=needs_quant), idx)
        for idx, s in enumerate(sents)
    ]
    scored.sort(key=lambda item: (-item[0], item[1]))
    center = scored[0][1]

    # Expand outward from the highest-signal sentence while staying inside `avail`.
    left = right = center
    cur = sents[center]
    while True:
        grew = False
        if right + 1 < len(sents) and len(cur) + 1 + len(sents[right + 1]) <= avail:
            right += 1
            cur = f"{cur} {sents[right]}"
            grew = True
        if left - 1 >= 0 and len(sents[left - 1]) + 1 + len(cur) <= avail:
            left -= 1
            cur = f"{sents[left]} {cur}"
            grew = True
        if not grew:
            break
    if len(cur) > avail:
        cur = cur[: max(0, avail - 1)].rstrip() + "…"
    return f"{prefix}{cur}"


def _best_turn_excerpt(
    content: str,
    terms: set[str],
    phrases: list[str],
    idf: dict[str, float],
    max_chars: int = 480,
    *,
    prefer_user: bool = False,
    needs_quant: bool = False,
) -> tuple[float, str]:
    """Return (score, compact turn window) for the highest-signal turn(s) in an episode.

    When `prefer_user=True` (first-person queries asking what the user did/used/completed),
    user-authored turns are strongly preferred over verbose assistant suggestion lists, and
    up to two matching user turns in the same session can be packed without pulling in an
    assistant suggestion block.
    """
    turns = _split_turns(content)
    if not turns or not (terms or phrases):
        return 0.0, ""

    scored_turns: list[tuple[float, int]] = []
    for idx, turn in enumerate(turns):
        score = _score_span(turn, terms, phrases, idf, needs_quant=needs_quant)
        if score <= 0.0:
            continue
        if _is_user_turn(turn):
            score *= 2.5 if prefer_user else 1.15
        elif prefer_user and _is_assistant_turn(turn):
            score *= 0.25
        scored_turns.append((score, idx))

    if not scored_turns:
        return 0.0, ""

    scored_turns.sort(key=lambda item: (-item[0], item[1]))
    best_score, best_idx = scored_turns[0]

    selected = [best_idx]
    if prefer_user and _is_user_turn(turns[best_idx]):
        # Prefer a second matching user turn in the same session over pulling in an assistant wall.
        for _sc, idx2 in scored_turns[1:]:
            if idx2 != best_idx and _is_user_turn(turns[idx2]):
                if len(turns[best_idx]) + len(turns[idx2]) + 3 <= max_chars:
                    selected.append(idx2)
                break
        selected.sort()
    else:
        if best_idx + 1 < len(turns) and len(turns[best_idx]) + len(turns[best_idx + 1]) + 3 <= max_chars:
            selected.append(best_idx + 1)
        elif best_idx - 1 >= 0 and len(turns[best_idx - 1]) + len(turns[best_idx]) + 3 <= max_chars:
            selected.insert(0, best_idx - 1)

    if len(selected) == 1:
        snippet = _centered_turn_snippet(
            turns[selected[0]], terms, phrases, idf, max_chars, needs_quant=needs_quant
        )
    else:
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

    prefer_user = _prefers_user_turns(query)
    needs_quant = _needs_quantitative_evidence(query)
    idf = _term_idf(pool, terms)
    hits: list[tuple[float, Episode, str]] = []
    for ep in pool:
        score, snippet = _best_turn_excerpt(
            ep.content,
            terms,
            phrases,
            idf,
            max_chars=max_chars_per_session,
            prefer_user=prefer_user,
            needs_quant=needs_quant,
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
    prefer_user = _prefers_user_turns(query)
    needs_quant = _needs_quantitative_evidence(query)
    idf = _term_idf(episodes, terms)
    hits: list[tuple[float, Episode, str]] = []
    for ep in episodes:
        score, snippet = _best_turn_excerpt(
            ep.content,
            terms,
            phrases,
            idf,
            max_chars=max_chars_per_session,
            prefer_user=prefer_user,
            needs_quant=needs_quant,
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

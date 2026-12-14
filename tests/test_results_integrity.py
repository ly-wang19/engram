from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from eval.validate_results import validate_bench_log
from scripts.check_zero_setup import (
    EVIDENCE_REQUIREMENTS,
    format_public_evidence_requirements,
    public_evidence_logs,
)


ROOT = Path(__file__).resolve().parents[1]


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _metrics(path: Path, system: str) -> dict[str, float | int]:
    scored: list[dict] = []
    errors = 0
    for row in _rows(path):
        res = row.get("sys", {}).get(system)
        if not res:
            continue
        if res.get("err"):
            errors += 1
            continue
        if res.get("ok") is not None:
            scored.append(res)
    latencies = sorted(float(r.get("lat", 0.0)) for r in scored)

    def percentile(p: float) -> int:
        idx = min(len(latencies) - 1, int(round((p / 100.0) * (len(latencies) - 1))))
        return round(latencies[idx])

    return {
        "n": len(scored),
        "errors": errors,
        "accuracy": round(100.0 * sum(bool(r["ok"]) for r in scored) / len(scored), 1),
        "avg_tokens": sum(int(r.get("tok", 0)) for r in scored) // len(scored),
        "p50_latency_ms": percentile(50),
        "p95_latency_ms": percentile(95),
    }


def _category_metrics(path: Path, system: str) -> dict[str, tuple[float, int]]:
    by_category: dict[str, list[bool]] = {}
    for row in _rows(path):
        res = row.get("sys", {}).get(system)
        if not res or res.get("err") or res.get("ok") is None:
            continue
        category = "abstention" if str(row.get("qid", "")).endswith("_abs") else row.get("cat", "?")
        by_category.setdefault(category, []).append(bool(res["ok"]))
    return {
        category: (round(100.0 * sum(values) / len(values), 1), len(values))
        for category, values in by_category.items()
    }


def test_results_md_raw_log_links_exist():
    text = (ROOT / "RESULTS.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\((results/[^)]+\.jsonl)\)", text)
    assert links
    for link in links:
        assert (ROOT / link).exists(), link


def test_zero_setup_audits_results_md_evidence_logs():
    evidence = {path.relative_to(ROOT).as_posix() for path in public_evidence_logs()}
    results_links = set(
        re.findall(
            r"\]\((results/[^)]+\.jsonl)\)",
            (ROOT / "RESULTS.md").read_text(encoding="utf-8"),
        )
    )

    assert results_links <= evidence
    assert "results/headline_500.jsonl" in evidence
    assert "results/bb_flash.jsonl" in evidence


def test_results_md_evidence_logs_have_validation_requirements():
    results_links = set(
        re.findall(
            r"\]\((results/[^)]+\.jsonl)\)",
            (ROOT / "RESULTS.md").read_text(encoding="utf-8"),
        )
    )
    requirements = {path.relative_to(ROOT).as_posix() for path in EVIDENCE_REQUIREMENTS}

    assert results_links <= requirements
    for rel in results_links:
        systems = EVIDENCE_REQUIREMENTS[ROOT / rel]
        assert systems, f"{rel} must name at least one required citable system"


def test_zero_setup_prints_system_scoped_evidence_requirements():
    text = format_public_evidence_requirements(public_evidence_logs())

    assert "public evidence requirements" in text
    assert "results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl: require full_context" in text
    assert "engram_full" not in text
    assert "invalid" not in text.lower()


def test_public_evidence_docs_explain_system_scoped_validation():
    for rel in ("CONTRIBUTING.md", "RESULTS.md", "eval/README.md", "results/README.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "--system" in text, f"{rel} must document system-scoped evidence validation"

    results = (ROOT / "RESULTS.md").read_text(encoding="utf-8")
    assert "--system engram_lean --system full_context" in results


def test_paper_done_result_logs_are_complete_and_scored():
    text = (ROOT / "paper/EXPERIMENTS_CHECKLIST.md").read_text(encoding="utf-8")
    links = set()
    for line in text.splitlines():
        if "[DONE" in line:
            links.update(re.findall(r"results/[A-Za-z0-9_.-]+\.jsonl", line))
    assert links
    for link in links:
        errors = validate_bench_log(ROOT / link, expected_rows=500, require_complete=True)
        assert errors == []


def test_results_md_raw_logs_have_required_schema():
    text = (ROOT / "RESULTS.md").read_text(encoding="utf-8")
    links = sorted(set(re.findall(r"\]\((results/[^)]+\.jsonl)\)", text)))
    assert links
    for link in links:
        rows = _rows(ROOT / link)
        assert rows, link
        for i, row in enumerate(rows, start=1):
            assert isinstance(row.get("qid"), str) and row["qid"], f"{link}:{i} missing qid"
            assert isinstance(row.get("cat"), str) and row["cat"], f"{link}:{i} missing cat"
            systems = row.get("sys")
            assert isinstance(systems, dict) and systems, f"{link}:{i} missing sys"
            for system, result in systems.items():
                assert isinstance(system, str) and system, f"{link}:{i} has empty system name"
                assert isinstance(result, dict), f"{link}:{i} {system} result must be object"
                assert {"ok", "tok", "lat", "err"} <= set(result), (
                    f"{link}:{i} {system} missing required result keys"
                )
                assert result["ok"] is None or isinstance(result["ok"], bool), f"{link}:{i} {system} bad ok"
                assert isinstance(result["tok"], int) and result["tok"] >= 0, f"{link}:{i} {system} bad tok"
                assert isinstance(result["lat"], (int, float)) and result["lat"] >= 0, (
                    f"{link}:{i} {system} bad lat"
                )
                assert result["err"] is None or isinstance(result["err"], str), f"{link}:{i} {system} bad err"
                if result["err"] is None and result["ok"] is not None:
                    assert {"pred", "gold"} <= set(result), f"{link}:{i} {system} missing pred/gold"


def test_public_raw_logs_have_unique_and_matching_qids():
    text = (ROOT / "RESULTS.md").read_text(encoding="utf-8")
    links = sorted(set(re.findall(r"\]\((results/[^)]+\.jsonl)\)", text)))
    assert links
    qids_by_link: dict[str, set[str]] = {}
    for link in links:
        rows = _rows(ROOT / link)
        qids = [row["qid"] for row in rows]
        assert len(qids) == len(set(qids)), f"{link} contains duplicate qids"
        qids_by_link[link] = set(qids)

    lean_qids = qids_by_link["results/longmemeval_s_engram_lean_v2_final.jsonl"]
    baseline_qids = qids_by_link["results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl"]
    assert len(lean_qids) == 500
    assert lean_qids == baseline_qids


def test_public_raw_logs_have_matching_qid_categories():
    lean_rows = _rows(ROOT / "results/longmemeval_s_engram_lean_v2_final.jsonl")
    baseline_rows = _rows(ROOT / "results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl")
    lean_categories = {row["qid"]: row["cat"] for row in lean_rows}
    baseline_categories = {row["qid"]: row["cat"] for row in baseline_rows}

    assert lean_categories == baseline_categories


def test_public_raw_logs_have_expected_category_distribution():
    expected = {
        "single-session-assistant": 56,
        "single-session-user": 64,
        "knowledge-update": 72,
        "abstention": 30,
        "temporal-reasoning": 127,
        "multi-session": 121,
        "single-session-preference": 30,
    }
    for rel in (
        "results/longmemeval_s_engram_lean_v2_final.jsonl",
        "results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl",
    ):
        rows = _rows(ROOT / rel)
        counts = Counter(
            "abstention" if str(row.get("qid", "")).endswith("_abs") else row["cat"]
            for row in rows
        )
        assert dict(counts) == expected
        assert sum(counts.values()) == 500


def test_public_raw_logs_have_matching_gold_by_qid():
    paths = (
        ROOT / "results/longmemeval_s_engram_lean_v2_final.jsonl",
        ROOT / "results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl",
    )
    gold_by_qid: dict[str, str] = {}
    for path in paths:
        for row in _rows(path):
            qid = row["qid"]
            for system, result in row["sys"].items():
                if result.get("err") is not None or result.get("ok") is None:
                    continue
                assert "gold" in result, f"{path.name}:{qid}:{system} missing gold"
                existing = gold_by_qid.setdefault(qid, result["gold"])
                assert existing == result["gold"], f"{qid} gold mismatch for {system}"

    assert len(gold_by_qid) == 500


def test_results_md_headline_numbers_match_raw_logs():
    lean = _metrics(ROOT / "results/longmemeval_s_engram_lean_v2_final.jsonl", "engram_lean")
    assert lean == {
        "n": 500,
        "errors": 0,
        "accuracy": 83.6,
        "avg_tokens": 9568,
        "p50_latency_ms": 60535,
        "p95_latency_ms": 106623,
    }

    baseline = _metrics(ROOT / "results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl", "full_context")
    assert baseline == {
        "n": 500,
        "errors": 0,
        "accuracy": 73.2,
        "avg_tokens": 79241,
        "p50_latency_ms": 15603,
        "p95_latency_ms": 64161,
    }

    full = _metrics(ROOT / "results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl", "engram_full")
    assert full == {
        "n": 499,
        "errors": 1,
        "accuracy": 83.4,
        "avg_tokens": 79541,
        "p50_latency_ms": 50520,
        "p95_latency_ms": 101620,
    }

    results = (ROOT / "RESULTS.md").read_text(encoding="utf-8")
    assert "p50 **60.5s** / p95 **106.6s**" in results


def test_results_md_category_numbers_match_raw_logs():
    categories = _category_metrics(
        ROOT / "results/longmemeval_s_engram_lean_v2_final.jsonl",
        "engram_lean",
    )
    expected = {
        "single-session-assistant": (92.9, 56),
        "single-session-user": (87.5, 64),
        "knowledge-update": (87.5, 72),
        "abstention": (86.7, 30),
        "temporal-reasoning": (81.1, 127),
        "multi-session": (79.3, 121),
        "single-session-preference": (73.3, 30),
    }
    assert categories == expected

    public_docs = "\n".join(
        (ROOT / rel).read_text(encoding="utf-8")
        for rel in ("RESULTS.md", "README.md", "README.zh-CN.md")
    )
    for score, count in expected.values():
        assert f"{score:.1f}%" in public_docs
        assert str(count) in public_docs


def test_public_copy_avoids_unmeasured_scale_or_latency_claims():
    forbidden = (
        "cost stays flat",
        "sub-second",
        "holds up as history grows",
        "历史再长也不崩",
        "<50ms",
        "&lt;50ms",
        "<100ms",
        "&lt;100ms",
        "under 50ms",
        "~50ms",
    )
    for rel in ("README.md", "README.zh-CN.md", "RESULTS.md", "docs/index.html", "demo/index.html"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        lowered = text.lower()
        for phrase in forbidden:
            assert phrase.lower() not in lowered, f"{phrase!r} found in {rel}"


def test_public_copy_avoids_competitor_leaderboard_positioning():
    forbidden = (
        "OMEGA",
        "Mem0-2026",
        "Hunyuan",
        "SOTA",
        "Public LongMemEval_S SOTA",
        "WE BEAT THIS",
        "对标腾讯",
    )
    public_surfaces = (
        "README.md",
        "README.zh-CN.md",
        "RESULTS.md",
        "docs/index.html",
        "demo/index.html",
        "frontend/README.md",
        "eval/report.py",
    )
    for rel in public_surfaces:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for phrase in forbidden:
            assert phrase not in text, f"{phrase!r} found in {rel}"


def test_public_headline_claims_are_traceable_to_results():
    # The number of record is the current-main run (deepseek official judge); the retired-judge run
    # stays quotable only where its exact setup is documented, so the landing pages carry the current
    # numbers and README/RESULTS additionally keep the pinned historical pair.
    expected_claims = ("84.4", "78.8", "7.9k", "79.2k")
    for rel in ("README.md", "README.zh-CN.md", "docs/index.html", "demo/index.html"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for claim in expected_claims:
            assert claim in text, f"{claim!r} missing from {rel}"
        assert "RESULTS.md" in text, f"{rel} must link headline claims back to methodology/raw logs"


def test_contributor_headline_claims_match_results():
    # CLAUDE.md/AGENTS.md still describe the M1 milestone in its own terms (retired judge); they are
    # contributor history, not the public number of record.
    expected_claims = ("83.6", "73.2", "+10.4", "9.6k", "79k")
    stale_claims = ("74.8", "+8.8")
    for rel in ("AGENTS.md", "CLAUDE.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for claim in expected_claims:
            assert claim in text, f"{claim!r} missing from {rel}"
        for claim in stale_claims:
            assert claim not in text, f"stale claim {claim!r} found in {rel}"


def test_public_derived_headline_claims_match_raw_logs():
    """Every published delta/ratio must be re-derivable from the committed log it cites."""
    log = ROOT / "results/run500_v3_main_deepseekjudge.jsonl"
    lean = _metrics(log, "engram_lean")
    baseline = _metrics(log, "full_context")  # same run: same answerer, same judge, same items
    accuracy_delta = round(float(lean["accuracy"]) - float(baseline["accuracy"]), 1)
    token_ratio = round(float(baseline["avg_tokens"]) / float(lean["avg_tokens"]))

    assert accuracy_delta == 5.6
    assert token_ratio == 10

    docs = ("README.md", "README.zh-CN.md", "RESULTS.md", "docs/index.html", "demo/index.html")
    for rel in docs:
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "+5.6" in text, f"derived accuracy delta missing from {rel}"
        compact = text.replace(" ", "")
        assert (
            "10×" in text
            or "10x" in text
            or "10倍" in compact
        ), f"derived token ratio missing from {rel}"


def test_report_prints_p50_and_p95_latency_for_committed_logs():
    out = subprocess.check_output(
        [
            sys.executable,
            str(ROOT / "eval/report.py"),
            str(ROOT / "results/longmemeval_s_engram_lean_v2_final.jsonl"),
        ],
        text=True,
    )
    assert "p50 latency ms" in out
    assert "p95 latency ms" in out


def test_report_prints_scored_denominators_for_errored_systems():
    out = subprocess.check_output(
        [
            sys.executable,
            str(ROOT / "eval/report.py"),
            str(ROOT / "results/longmemeval_s_volcano_doubao_deepseekjudge.jsonl"),
        ],
        text=True,
    )
    assert "scored items" in out
    assert "499/500" in out
    assert "500/500" in out


def test_report_prints_every_requested_log():
    out = subprocess.check_output(
        [
            sys.executable,
            str(ROOT / "eval/report.py"),
            str(ROOT / "results/headline_500.jsonl"),
            str(ROOT / "results/bb_flash.jsonl"),
        ],
        text=True,
    )
    assert str(ROOT / "results/headline_500.jsonl") in out
    assert str(ROOT / "results/bb_flash.jsonl") in out


def test_compute_stats_prints_committed_backbone_summary():
    out = subprocess.check_output(
        [
            sys.executable,
            str(ROOT / "paper/compute_stats.py"),
            "--bootstrap-samples",
            "100",
        ],
        text=True,
    )

    assert "committed multi-backbone headline runs" in out
    assert "doubao-pro" in out
    assert "doubao-flash" in out
    assert "lean-full gap range across committed backbones: +3.0..+12.2 points" in out


def test_v021_full500_log_matches_published_metrics():
    log = ROOT / "results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl"
    assert validate_bench_log(log, expected_rows=500, require_complete=True) == []

    lean = _metrics(log, "engram_lean")
    fc = _metrics(log, "full_context")
    assert lean["n"] == 500 and lean["errors"] == 0 and lean["accuracy"] == 86.0
    assert fc["n"] == 500 and fc["errors"] == 0 and fc["accuracy"] == 79.0
    assert round(float(lean["accuracy"]) - float(fc["accuracy"]), 1) == 7.0
    assert lean["avg_tokens"] == 8364 and fc["avg_tokens"] == 79241

    cats = _category_metrics(log, "engram_lean")
    assert cats == {
        "knowledge-update": (97.2, 72),
        "single-session-assistant": (96.4, 56),
        "single-session-user": (95.3, 64),
        "abstention": (86.7, 30),
        "temporal-reasoning": (83.5, 127),
        "multi-session": (78.5, 121),
        "single-session-preference": (60.0, 30),
    }

    for rel in ("RESULTS.md", "README.md", "README.zh-CN.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "86.0%" in text and "79.0%" in text and "+7.0" in text and "9.5×" in text
        assert "results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl" in text


def test_volcano_ark_thinking_disabled_for_small_max_tokens_and_env(monkeypatch):
    from engram.llm.providers import make_llm

    monkeypatch.setitem(sys.modules, "litellm", object())
    monkeypatch.delenv("ENGRAM_ARK_THINKING", raising=False)
    judge = make_llm("volcano:deepseek-v4.1-flash", max_tokens=8)
    assert judge.kwargs.get("extra_body", {}).get("thinking") == {"type": "disabled"}

    default_ans = make_llm("volcano:doubao-seed-2-0-pro-260215", max_tokens=1500)
    assert "extra_body" not in default_ans.kwargs

    monkeypatch.setenv("ENGRAM_ARK_THINKING", "disabled")
    disabled_ans = make_llm("volcano:doubao-seed-2-0-pro-260215", max_tokens=1500)
    assert disabled_ans.kwargs.get("extra_body", {}).get("thinking") == {"type": "disabled"}

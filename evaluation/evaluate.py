"""Evaluation harness for the Intelligent Document Assistant.

Usage (from the project root, inside the project venv):

    python evaluation/evaluate.py --split dev --provider mock
    python evaluation/evaluate.py --split frozen --provider mock

Live Gemini evaluation is only possible when ALLOW_CLOUD_CONTEXT=true and a
GEMINI_API_KEY are configured locally, and must be requested explicitly with
``--provider gemini --confirm-public-synthetic``. Only the synthetic corpus in
this repository may be sent remotely. If configuration is missing the run is
recorded as blocked and no network request is made.

Metric definitions are documented in docs/evaluation.md.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import statistics
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import Settings  # noqa: E402
from src.errors import ProviderConfigurationError  # noqa: E402
from src.rag.citations import (  # noqa: E402
    CITATION_PATTERN,
    citation_matches_retrieved,
    extract_citation_markers,
)
from src.rag.prompts import REFUSAL_MESSAGE, select_context  # noqa: E402
from src.rag.providers import (  # noqa: E402
    MOCK_ANSWER_PREFIX,
    MOCK_PROVIDER_NAME,
    MockLLMProvider,
    gemini_availability,
    provider_label,
)
from src.session import AssistantSession  # noqa: E402

QUESTIONS_PATH = ROOT / "evaluation" / "questions.json"
CORPUS_DIR = ROOT / "samples" / "synthetic" / "corpus"
RESULTS_DIR = ROOT / "evaluation" / "results"

TARGETS = {
    "retrieval_recall_at_5": 0.85,
    "citation_validity": 1.0,
    "answered_responses_with_citations_rate": 1.0,
    "answerable_coverage": 0.90,
    "answer_correctness_rate": 0.90,
    "claim_support_rate": 0.90,
    "unsupported_refusal_rate": 0.90,
    "retrieval_latency_median_ms": 2000.0,
}

PACKAGES = [
    "pypdf",
    "sentence-transformers",
    "faiss-cpu",
    "streamlit",
    "pydantic",
    "langchain",
    "langchain-google-genai",
    "langchain-text-splitters",
    "numpy",
    "torch",
    "python-dotenv",
    "pytest",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def normalize(text: str) -> str:
    return " ".join((text or "").lower().split())


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct
    lower = int(rank)
    upper = min(lower + 1, len(ordered) - 1)
    weight = rank - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def hardware_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or platform.uname().processor,
        "cpu_count": os.cpu_count(),
        "python_version": platform.python_version(),
    }
    try:
        if os.name == "nt":
            import ctypes

            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = _MemoryStatusEx()
            status.dwLength = ctypes.sizeof(_MemoryStatusEx)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            info["ram_gb"] = round(status.ullTotalPhys / (1024**3), 1)
    except Exception:
        pass
    return info


def package_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = "not-installed"
    return versions


def parse_mock_claims(answer: str) -> list[dict[str, Any]]:
    """Split an extractive mock answer into claim segments + following [S#] markers."""
    text = answer.strip()
    if text.startswith(MOCK_ANSWER_PREFIX):
        text = text[len(MOCK_ANSWER_PREFIX) :].strip()
    claims: list[dict[str, Any]] = []
    position = 0
    for match in CITATION_PATTERN.finditer(text):
        segment = text[position : match.start()].strip()
        marker = f"S{int(match.group(1))}"
        if segment:
            claims.append({"claim": segment, "markers": [marker]})
        elif claims:
            claims[-1]["markers"].append(marker)
        position = match.end()
    trailing = text[position:].strip()
    if trailing:
        claims.append({"claim": trailing, "markers": []})
    return claims


def check_answer_claims(
    answer: str,
    citations: list[Any],
    retrieved_top: list[Any],
) -> dict[str, Any]:
    """Independent extractive-quote claim check for the deterministic mock.

    A claim is supported if its exact (whitespace-normalized) text occurs in the
    cleaned text of at least one chunk cited immediately after that claim. This
    is a verbatim quote check, not a semantic entailment judgment.
    """
    claims = parse_mock_claims(answer)
    retrieved_by_chunk = {item.chunk.chunk_id: item for item in retrieved_top}
    # Citation objects are minted in order of first appearance of cited IDs.
    marker_order: list[str] = []
    for match in CITATION_PATTERN.finditer(answer):
        marker = f"S{int(match.group(1))}"
        if marker not in marker_order:
            marker_order.append(marker)
    citation_for_marker: dict[str, Any] = {}
    for index, marker in enumerate(marker_order):
        if index < len(citations):
            citation_for_marker[marker] = citations[index]

    checked: list[dict[str, Any]] = []
    for claim in claims:
        claim_norm = normalize(claim["claim"])
        supported = False
        matched_chunk_id: str | None = None
        for marker in claim["markers"]:
            citation = citation_for_marker.get(marker)
            if citation is None:
                continue
            retrieved = retrieved_by_chunk.get(citation.chunk_id)
            if retrieved is None:
                continue
            if claim_norm and claim_norm in normalize(retrieved.chunk.text):
                supported = True
                matched_chunk_id = citation.chunk_id
                break
        checked.append(
            {
                "claim": claim["claim"],
                "markers": claim["markers"],
                "supported": supported,
                "matched_chunk_id": matched_chunk_id,
            }
        )
    total = len(checked)
    supported_count = sum(1 for item in checked if item["supported"])
    return {
        "claims": checked,
        "claims_total": total,
        "claims_supported": supported_count,
        "all_supported": total > 0 and supported_count == total,
    }


def independent_citation_check(
    answer: str,
    citations: list[Any],
    gated_sources: list[Any],
) -> dict[str, Any]:
    """Verify citations against the retrieved chunks and expected S# mapping."""
    retrieved_by_chunk = {item.chunk.chunk_id: item for item in gated_sources}
    markers = extract_citation_markers(answer)
    expected_chunk_by_marker = {
        f"S{index + 1}": item.chunk.chunk_id for index, item in enumerate(gated_sources)
    }
    valid_flags: list[bool] = []
    alignment_errors: list[str] = []
    for index, citation in enumerate(citations):
        matches_retrieved = citation_matches_retrieved(citation, retrieved_by_chunk)
        marker = markers[index] if index < len(markers) else None
        expected_chunk = expected_chunk_by_marker.get(marker or "")
        aligned = expected_chunk == citation.chunk_id
        valid_flags.append(bool(matches_retrieved and aligned))
        if not aligned:
            alignment_errors.append(
                f"citation index {index} (marker {marker}) does not match expected source chunk"
            )
    return {
        "markers": markers,
        "emitted": len(citations),
        "valid": sum(1 for flag in valid_flags if flag),
        "has_citations": len(citations) > 0,
        "alignment_errors": alignment_errors,
        "all_valid": len(citations) > 0
        and all(valid_flags)
        and len(markers) == len(citations),
    }


# ---------------------------------------------------------------------------
# Main evaluation
# ---------------------------------------------------------------------------


def evaluate(
    split: str,
    provider_mode: str,
    *,
    confirm_public_synthetic: bool = False,
    output_tag: str | None = None,
) -> dict[str, Any]:
    questions_doc = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    if split == "all":
        items = list(questions_doc["dev"]) + list(questions_doc["frozen"])
    elif split in ("dev", "frozen"):
        items = list(questions_doc[split])
    else:
        raise SystemExit(f"Unknown split: {split}")

    base_settings = Settings.from_env()
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")

    # --- Provider setup / live gate -----------------------------------------
    live_gate: dict[str, Any] = {
        "requested_provider": provider_mode,
        "availability": gemini_availability(base_settings),
        "live_call_made": False,
    }
    if provider_mode == "gemini":
        if not confirm_public_synthetic:
            raise SystemExit(
                "--provider gemini requires --confirm-public-synthetic: only the "
                "synthetic corpus in this repository may be sent to a remote provider."
            )
        gemini_cfg = replace(base_settings, llm_provider="gemini")
        try:
            probe_session = AssistantSession(gemini_cfg)
        except ProviderConfigurationError as exc:  # defensive
            probe_session = None
            live_gate["blocked_reason"] = exc.message
        if probe_session is None or probe_session.provider is None:
            # Do NOT fall back silently; record the gate as blocked and stop.
            live_gate["status"] = "blocked"
            live_gate["blocked_reason"] = live_gate.get(
                "blocked_reason", probe_session.provider_error if probe_session else "not configured"
            )
            return _write_blocked_record(split, now, stamp, live_gate)
        session = probe_session
        session.settings = replace(session.settings, similarity_threshold=base_settings.similarity_threshold)
        session.cloud_consent = True
        live_gate["status"] = "configured_attempted"
    else:
        mock_settings = replace(
            base_settings, llm_provider=MOCK_PROVIDER_NAME, allow_cloud_context=False
        )
        session = AssistantSession(mock_settings, provider=MockLLMProvider())
        live_gate["status"] = "not_requested_mock_mode"

    settings = session.settings
    provider = session.provider
    assert provider is not None
    provider_mode_effective = "mock" if isinstance(provider, MockLLMProvider) else provider.name
    is_mock = isinstance(provider, MockLLMProvider)

    # --- Ingest controlled synthetic corpus ---------------------------------
    ingest_records = []
    for pdf_path in sorted(CORPUS_DIR.glob("*.pdf")):
        ingested = session.add_pdf(pdf_path.read_bytes(), pdf_path.name)
        ingest_records.append(
            {
                "filename": ingested.meta.filename,
                "document_id": ingested.meta.document_id,
                "page_count": ingested.meta.page_count,
                "chunks": len(ingested.chunks),
                "content_hash": ingested.meta.content_hash,
            }
        )

    # Warm-up (model already loaded during ingest; warm the FAISS/embedding path)
    session.retriever.search("warm up query for latency measurement", top_k=settings.top_k)

    records: list[dict[str, Any]] = []
    for item in items:
        qid = item["id"]
        question = item["question"]
        category = item["category"]
        status_label = item["status"]
        required = [(e["filename"], e["page"]) for e in item["required_evidence"]]
        required_set = set(required)

        # Warm retrieval timing (embedding + FAISS search only)
        t0 = time.perf_counter()
        retrieved = session.retriever.search(question, top_k=settings.top_k)
        retrieval_ms = (time.perf_counter() - t0) * 1000.0

        retrieved_public = [
            {
                "filename": r.chunk.filename,
                "page": r.chunk.page_number,
                "chunk_id": r.chunk.chunk_id,
                "score": round(r.score, 4),
            }
            for r in retrieved
        ]
        retrieved_pairs = {(r.chunk.filename, r.chunk.page_number) for r in retrieved}
        gated = [r for r in retrieved if r.score >= settings.similarity_threshold]
        blocks = select_context(gated, settings.max_context_chars)
        gated_sources = [block.retrieved for block in blocks]

        # Full ask (uses the session provider)
        result = session.ask(question)
        turn = session.history[-1]
        if provider_mode == "gemini":
            live_gate["live_call_made"] = True

        record: dict[str, Any] = {
            "id": qid,
            "category": category,
            "label_status": status_label,
            "question": question,
            "expected_answer": item["expected_answer"],
            "required_evidence": item["required_evidence"],
            "retrieved_top_k": retrieved_public,
            "top_score": round(retrieved[0].score, 4) if retrieved else None,
            "gate_passed": bool(gated),
            "retrieval_latency_ms": round(retrieval_ms, 2),
            "ask_latency_ms": round(turn.latency_ms, 2),
            "answer_status": result.status,
            "error_code": result.error_code,
            "answer": result.answer,
            "citations": [c.model_dump() for c in result.citations],
            "provider_name": turn.provider_name,
        }

        if status_label == "answerable":
            missing_pages = sorted(required_set - retrieved_pairs)
            record["missing_required_pages"] = [
                {"filename": f, "page": p} for f, p in missing_pages
            ]
            record["recall_at_5"] = (
                len(required_set & retrieved_pairs) / len(required_set)
            )
            record["all_evidence_hit"] = required_set <= retrieved_pairs
            record["answered"] = result.status == "answered"

            citation_check = independent_citation_check(
                result.answer if result.status == "answered" else "",
                result.citations if result.status == "answered" else [],
                gated_sources,
            )
            record["citation_check"] = citation_check

            claim_check = (
                check_answer_claims(result.answer, result.citations, gated_sources)
                if (is_mock and result.status == "answered")
                else None
            )
            record["claim_check"] = claim_check

            if result.status == "answered":
                normalized_answer = normalize(result.answer)
                missing_terms = [
                    term
                    for term in item.get("must_include", [])
                    if normalize(term) not in normalized_answer
                ]
                record["missing_expected_terms"] = missing_terms
                record["correct_auto"] = len(missing_terms) == 0
                record["cited_gold_pages"] = sorted(
                    {
                        (c.filename, c.page_number)
                        for c in result.citations
                        if (c.filename, c.page_number) in required_set
                    }
                )
            else:
                record["correct_auto"] = False
                record["missing_expected_terms"] = list(item.get("must_include", []))
        else:
            record["refused"] = (
                result.status == "insufficient_evidence" and len(result.citations) == 0
            )
            record["refusal_message_matches"] = result.answer == REFUSAL_MESSAGE
            record["false_answer"] = result.status == "answered"

        records.append(record)

    # --- Aggregate metrics ---------------------------------------------------
    answerable = [r for r in records if r["label_status"] == "answerable"]
    unsupported = [r for r in records if r["label_status"] == "unsupported"]
    answered = [r for r in answerable if r["answer_status"] == "answered"]

    recall_at_5 = statistics.fmean(r["recall_at_5"] for r in answerable) if answerable else None
    all_hit_rate = (
        statistics.fmean(1.0 if r["all_evidence_hit"] else 0.0 for r in answerable)
        if answerable
        else None
    )

    emitted_total = sum(r["citation_check"]["emitted"] for r in answered)
    valid_total = sum(r["citation_check"]["valid"] for r in answered)
    answered_with_valid_citations = sum(
        1 for r in answered if r["citation_check"]["all_valid"]
    )
    answered_without_citations = sum(
        1 for r in answered if not r["citation_check"]["has_citations"]
    )
    citation_validity = (
        (valid_total / emitted_total) if emitted_total > 0 else (1.0 if not answered else 0.0)
    )
    answered_citation_rate = (
        (answered_with_valid_citations / len(answered)) if answered else None
    )

    answerable_coverage = (len(answered) / len(answerable)) if answerable else None
    correct_answered = sum(1 for r in answered if r.get("correct_auto"))
    answer_correctness = (correct_answered / len(answered)) if answered else None

    claims_total = sum(
        (r["claim_check"]["claims_total"] for r in answered if r.get("claim_check")),
        0,
    )
    claims_supported = sum(
        (r["claim_check"]["claims_supported"] for r in answered if r.get("claim_check")),
        0,
    )
    claim_support_rate = (
        (claims_supported / claims_total) if (is_mock and claims_total > 0) else None
    )
    fully_supported_answered = (
        sum(
            1
            for r in answered
            if r.get("claim_check") and r["claim_check"]["all_supported"]
        )
        if is_mock
        else None
    )
    fully_supported_rate = (
        (fully_supported_answered / len(answered))
        if (is_mock and answered and fully_supported_answered is not None)
        else None
    )
    verified_answerable = (
        sum(
            1
            for r in answered
            if r.get("correct_auto")
            and r["citation_check"]["all_valid"]
            and r.get("claim_check")
            and r["claim_check"]["all_supported"]
        )
        if is_mock
        else None
    )
    verified_answerable_rate = (
        (verified_answerable / len(answerable))
        if (is_mock and verified_answerable is not None and answerable)
        else None
    )

    refused_count = sum(1 for r in unsupported if r.get("refused"))
    refusal_rate = (refused_count / len(unsupported)) if unsupported else None
    false_answers = sum(1 for r in unsupported if r.get("false_answer"))
    error_count = sum(1 for r in records if r["answer_status"] == "error")

    retrieval_latencies = [r["retrieval_latency_ms"] for r in records]
    ask_latencies = [r["ask_latency_ms"] for r in records]
    retrieval_median = statistics.median(retrieval_latencies) if retrieval_latencies else None
    retrieval_p95 = percentile(retrieval_latencies, 0.95)
    ask_median = statistics.median(ask_latencies) if ask_latencies else None
    ask_p95 = percentile(ask_latencies, 0.95)

    metrics: dict[str, Any] = {
        "n_questions": len(records),
        "n_answerable": len(answerable),
        "n_unsupported": len(unsupported),
        "n_answered": len(answered),
        "n_errors": error_count,
        "retrieval_recall_at_5": recall_at_5,
        "all_evidence_hit_rate": all_hit_rate,
        "citation_validity": citation_validity,
        "emitted_citations": emitted_total,
        "valid_citations": valid_total,
        "answered_responses_with_citations_rate": answered_citation_rate,
        "answered_without_citations": answered_without_citations,
        "answerable_coverage": answerable_coverage,
        "answer_correctness_rate": answer_correctness,
        "claim_support_rate": claim_support_rate,
        "claim_support_method": (
            "extractive exact-quote verification against cited chunk text (mock only; "
            "not a semantic entailment judgment and not a substitute for live LLM review)"
            if is_mock
            else None
        ),
        "claims_checked": claims_total if is_mock else None,
        "claims_supported": claims_supported if is_mock else None,
        "fully_supported_answered_rate": fully_supported_rate,
        "verified_answerable_coverage": verified_answerable_rate,
        "answer_correctness_method": (
            "pre-registered must_include string check on extractive mock answer "
            "(automated proxy for correctness)"
            if is_mock
            else None
        ),
        "unsupported_refusal_rate": refusal_rate,
        "unsupported_refused": refused_count,
        "unsupported_false_answers": false_answers,
        "retrieval_latency_median_ms": round(retrieval_median, 2) if retrieval_median is not None else None,
        "retrieval_latency_p95_ms": round(retrieval_p95, 2) if retrieval_p95 is not None else None,
        "ask_latency_median_ms": round(ask_median, 2) if ask_median is not None else None,
        "ask_latency_p95_ms": round(ask_p95, 2) if ask_p95 is not None else None,
    }

    gates: dict[str, Any] = {}

    def _gate(name: str, value: Any, target: float, *, manual: bool = False) -> None:
        if manual:
            gates[name] = {"value": value, "target": target, "pass": None, "status": "manual_review_required"}
        elif value is None:
            gates[name] = {"value": None, "target": target, "pass": False, "status": "not_measured"}
        else:
            gates[name] = {
                "value": value,
                "target": target,
                "pass": bool(value >= target if name not in ("citation_validity", "answered_responses_with_citations_rate") else value == target),
                "status": "pass" if (value >= target if name not in ("citation_validity", "answered_responses_with_citations_rate") else value == target) else "fail",
            }

    if answerable:
        _gate("retrieval_recall_at_5", recall_at_5, TARGETS["retrieval_recall_at_5"])
        _gate("citation_validity", citation_validity, TARGETS["citation_validity"])
        if answered_citation_rate is not None:
            _gate(
                "answered_responses_with_citations_rate",
                answered_citation_rate,
                TARGETS["answered_responses_with_citations_rate"],
            )
        _gate("answerable_coverage", answerable_coverage, TARGETS["answerable_coverage"])
        _gate(
            "answer_correctness_rate",
            answer_correctness,
            TARGETS["answer_correctness_rate"],
            manual=not is_mock,
        )
        _gate(
            "claim_support_rate",
            claim_support_rate,
            TARGETS["claim_support_rate"],
            manual=not is_mock,
        )
    if unsupported:
        _gate(
            "unsupported_refusal_rate",
            refusal_rate,
            TARGETS["unsupported_refusal_rate"],
        )
    if retrieval_median is not None:
        _gate(
            "retrieval_latency_median_ms",
            round(retrieval_median, 2),
            TARGETS["retrieval_latency_median_ms"],
        )
        # latency gate is "value <= target"
        gates["retrieval_latency_median_ms"]["pass"] = bool(
            retrieval_median <= TARGETS["retrieval_latency_median_ms"]
        )
        gates["retrieval_latency_median_ms"]["status"] = (
            "pass" if gates["retrieval_latency_median_ms"]["pass"] else "fail"
        )

    measured_gates = [g for g in gates.values() if g["status"] in ("pass", "fail")]
    overall_pass = bool(measured_gates) and all(g["pass"] for g in measured_gates)
    manual_gates = [name for name, g in gates.items() if g["status"] == "manual_review_required"]

    payload: dict[str, Any] = {
        "schema_version": 1,
        "run": {
            "timestamp_utc": now.isoformat(timespec="seconds"),
            "stamp": stamp,
            "split": split,
            "provider_mode_requested": provider_mode,
            "provider_mode_effective": provider_mode_effective,
            "provider_label": provider_label(provider),
            "is_mock": is_mock,
            "tag": output_tag,
        },
        "configuration": {
            "similarity_threshold": settings.similarity_threshold,
            "top_k": settings.top_k,
            "max_context_chars": settings.max_context_chars,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "embedding_model": settings.embedding_model_name,
            "allow_cloud_context": settings.allow_cloud_context,
            "gemini_model": settings.gemini_model,
            "max_retries": settings.max_retries,
            "request_timeout_seconds": settings.request_timeout_seconds,
        },
        "environment": {
            "hardware": hardware_info(),
            "packages": package_versions(),
        },
        "corpus": ingest_records,
        "questions_sha256": __import__("hashlib").sha256(QUESTIONS_PATH.read_bytes()).hexdigest(),
        "live_gate": live_gate,
        "metrics": metrics,
        "gates": gates,
        "overall_pass_measured_gates": overall_pass,
        "manual_review_required_gates": manual_gates,
        "notes": [
            "Mock mode is a deterministic extractive provider, not a generative model.",
            "Mock metrics cannot substitute for real Gemini answer quality evaluation.",
            "Unsupported refusal is measured on the 10 frozen unsupported questions.",
            "Claim support in mock mode is a verbatim quote check, not semantic entailment.",
        ],
        "results": records,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    tag_suffix = f"_{output_tag}" if output_tag else ""
    json_path = RESULTS_DIR / f"{stamp}_{split}_{provider_mode_effective}{tag_suffix}.json"
    json_text = json.dumps(payload, indent=2)
    json_path.write_text(json_text + "\n", encoding="utf-8")
    (RESULTS_DIR / f"latest_{split}_{provider_mode_effective}.json").write_text(
        json_text + "\n", encoding="utf-8"
    )
    summary_path = RESULTS_DIR / f"summary_{split}_{provider_mode_effective}.md"
    summary_path.write_text(render_summary_markdown(payload), encoding="utf-8")
    payload["output_files"] = {
        "json": str(json_path.relative_to(ROOT)),
        "latest_json": str((RESULTS_DIR / f"latest_{split}_{provider_mode_effective}.json").relative_to(ROOT)),
        "summary_md": str(summary_path.relative_to(ROOT)),
    }
    return payload


def _write_blocked_record(
    split: str, now: datetime, stamp: str, live_gate: dict[str, Any]
) -> dict[str, Any]:
    payload = {
        "schema_version": 1,
        "run": {
            "timestamp_utc": now.isoformat(timespec="seconds"),
            "stamp": stamp,
            "split": split,
            "provider_mode_requested": "gemini",
            "provider_mode_effective": "gemini_blocked",
        },
        "live_gate": live_gate,
        "status": "blocked",
        "message": (
            "Live Gemini evaluation is blocked: the provider is not fully "
            "configured (see live_gate.availability). No outbound request was made. "
            "Mock-mode evaluation results are separate and unaffected."
        ),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"{stamp}_live_gate_blocked.json"
    text = json.dumps(payload, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")
    (RESULTS_DIR / "live_gate_blocked.json").write_text(text, encoding="utf-8")
    payload["output_files"] = {"json": str(path.relative_to(ROOT))}
    return payload


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _fmt_pct(value: Any) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def render_summary_markdown(payload: dict[str, Any]) -> str:
    m = payload["metrics"]
    run = payload["run"]
    cfg = payload["configuration"]
    lines: list[str] = []
    lines.append(f"# Evaluation summary — {run['split']} — {run['provider_mode_effective']}")
    lines.append("")
    lines.append(f"- Run timestamp (UTC): {run['timestamp_utc']}")
    lines.append(f"- Provider: {run['provider_label']}")
    lines.append(f"- Provider mode: **{run['provider_mode_effective']}** (mock = deterministic extractive, not a generative model)")
    lines.append(f"- Split: {run['split']} ({m['n_questions']} questions: {m['n_answerable']} answerable, {m['n_unsupported']} unsupported)")
    lines.append(f"- Threshold: {cfg['similarity_threshold']} | top_k: {cfg['top_k']} | max context: {cfg['max_context_chars']} chars")
    lines.append(f"- Overall measured gates: **{'PASS' if payload['overall_pass_measured_gates'] else 'FAIL'}**")
    if payload.get("manual_review_required_gates"):
        lines.append(f"- Manual-review gates pending: {', '.join(payload['manual_review_required_gates'])}")
    lines.append("")
    lines.append("## Metrics and gates")
    lines.append("")
    lines.append("| Metric | Value | Target | Gate |")
    lines.append("|---|---:|---:|---|")
    lines.append(f"| Retrieval recall@5 | {_fmt(m['retrieval_recall_at_5'])} | >= {TARGETS['retrieval_recall_at_5']} | {payload['gates'].get('retrieval_recall_at_5', {}).get('status', 'n/a')} |")
    lines.append(f"| All-evidence hit rate (diagnostic) | {_fmt(m['all_evidence_hit_rate'])} | report only | n/a |")
    lines.append(f"| Citation validity (valid/emitted) | {_fmt(m['citation_validity'])} ({m['valid_citations']}/{m['emitted_citations']}) | = {TARGETS['citation_validity']} | {payload['gates'].get('citation_validity', {}).get('status', 'n/a')} |")
    lines.append(f"| Answered responses with valid citations | {_fmt_pct(m['answered_responses_with_citations_rate'])} | = 100% | {payload['gates'].get('answered_responses_with_citations_rate', {}).get('status', 'n/a')} |")
    lines.append(f"| Answerable coverage (answered/answerable) | {_fmt_pct(m['answerable_coverage'])} ({m['n_answered']}/{m['n_answerable']}) | >= 90% | {payload['gates'].get('answerable_coverage', {}).get('status', 'n/a')} |")
    lines.append(f"| Answer correctness (automated) | {_fmt_pct(m['answer_correctness_rate'])} | >= 90% | {payload['gates'].get('answer_correctness_rate', {}).get('status', 'n/a')} |")
    lines.append(f"| Claim support (extractive quote check) | {_fmt_pct(m['claim_support_rate'])} ({m['claims_supported']}/{m['claims_checked']} claims) | >= 90% | {payload['gates'].get('claim_support_rate', {}).get('status', 'n/a')} |")
    lines.append(f"| Fully supported answered responses | {_fmt_pct(m['fully_supported_answered_rate'])} | diagnostic | n/a |")
    lines.append(f"| Verified answerable coverage (correct + supported + cited) | {_fmt_pct(m['verified_answerable_coverage'])} | diagnostic | n/a |")
    lines.append(f"| Unsupported refusal rate | {_fmt_pct(m['unsupported_refusal_rate'])} ({m['unsupported_refused']}/{m['n_unsupported']}) | >= 90% | {payload['gates'].get('unsupported_refusal_rate', {}).get('status', 'n/a')} |")
    lines.append(f"| Retrieval latency median (warm) | {_fmt(m['retrieval_latency_median_ms'], 1)} ms | <= 2000 ms | {payload['gates'].get('retrieval_latency_median_ms', {}).get('status', 'n/a')} |")
    lines.append(f"| Retrieval latency p95 | {_fmt(m['retrieval_latency_p95_ms'], 1)} ms | diagnostic | n/a |")
    lines.append(f"| End-to-end ask latency median ({run['provider_mode_effective']}) | {_fmt(m['ask_latency_median_ms'], 1)} ms | diagnostic | n/a |")
    lines.append(f"| Errors | {m['n_errors']} | 0 expected | diagnostic |")
    lines.append("")
    lines.append("## Per-question results")
    lines.append("")
    lines.append("| ID | Category | Status | Top score | Gold pages in top-5 | Citations | Check |")
    lines.append("|---|---|---|---:|---|---|---|")
    for r in payload["results"]:
        if r["label_status"] == "answerable":
            required = len(r["required_evidence"])
            retrieved_gold = required - len(r["missing_required_pages"])
            cites = ", ".join(
                f"{c['filename']} p.{c['page_number']}" for c in r["citations"]
            ) or "none"
            flags = [r["answer_status"]]
            if r["answer_status"] == "answered":
                flags.append("correct" if r["correct_auto"] else "INCORRECT")
                flags.append("cited-ok" if r["citation_check"]["all_valid"] else "CITATION-INVALID")
                if r.get("claim_check") is not None:
                    flags.append("supported" if r["claim_check"]["all_supported"] else "UNSUPPORTED-CLAIM")
            elif r["answer_status"] == "insufficient_evidence":
                flags.append("MISSED (refused)")
            else:
                flags.append(f"ERROR:{r['error_code']}")
            lines.append(
                f"| {r['id']} | {r['category']} | {', '.join(flags)} | {_fmt(r['top_score'])} | {retrieved_gold}/{required} | {cites} | {r['question']} |"
            )
        else:
            outcome = "refused" if r.get("refused") else ("FALSE ANSWER" if r.get("false_answer") else f"{r['answer_status']}:{r['error_code']}")
            lines.append(
                f"| {r['id']} | {r['category']} | {outcome} | {_fmt(r['top_score'])} | n/a | none | {r['question']} |"
            )
    lines.append("")
    lines.append("## Notes and limitations")
    lines.append("")
    for note in payload["notes"]:
        lines.append(f"- {note}")
    if run["provider_mode_effective"] == "mock":
        lines.append("- This run used the deterministic mock. It validates the pipeline, citations, refusal gate, retrieval and wiring; it is not evidence of Gemini answer quality or Gemini groundedness.")
    lines.append("- Labels were frozen before evaluation; see `evaluation/questions.json`.")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the Intelligent Document Assistant")
    parser.add_argument("--split", choices=["dev", "frozen", "all"], default="frozen")
    parser.add_argument("--provider", choices=["mock", "gemini"], default="mock")
    parser.add_argument(
        "--confirm-public-synthetic",
        action="store_true",
        help="Required for --provider gemini: confirms only the synthetic corpus is sent.",
    )
    parser.add_argument("--tag", default=None, help="Optional tag appended to output file names.")
    args = parser.parse_args(argv)

    payload = evaluate(
        args.split,
        args.provider,
        confirm_public_synthetic=args.confirm_public_synthetic,
        output_tag=args.tag,
    )

    if payload.get("status") == "blocked":
        print("LIVE GEMINI GATE: BLOCKED")
        print(json.dumps(payload["live_gate"], indent=2))
        print(f"Recorded: {payload['output_files']['json']}")
        return 3

    m = payload["metrics"]
    print(f"Provider: {payload['run']['provider_label']}")
    print(f"Split: {payload['run']['split']} ({m['n_questions']} questions)")
    print(f"Recall@5: {_fmt(m['retrieval_recall_at_5'])} | All-evidence hit: {_fmt(m['all_evidence_hit_rate'])}")
    print(f"Answerable coverage: {_fmt_pct(m['answerable_coverage'])} | Correct(auto): {_fmt_pct(m['answer_correctness_rate'])} | Claim support: {_fmt_pct(m['claim_support_rate'])}")
    print(f"Citation validity: {_fmt(m['citation_validity'])} ({m['valid_citations']}/{m['emitted_citations']}) | Answered with citations: {_fmt_pct(m['answered_responses_with_citations_rate'])}")
    print(f"Unsupported refusal: {_fmt_pct(m['unsupported_refusal_rate'])} ({m['unsupported_refused']}/{m['n_unsupported']})")
    print(f"Retrieval latency median: {_fmt(m['retrieval_latency_median_ms'],1)} ms | Ask latency median: {_fmt(m['ask_latency_median_ms'],1)} ms")
    print(f"Overall measured gates: {'PASS' if payload['overall_pass_measured_gates'] else 'FAIL'}")
    for name, gate in payload["gates"].items():
        print(f"  - {name}: value={gate['value']} target={gate['target']} -> {gate['status']}")
    print(f"Outputs: {payload['output_files']}")
    return 0 if payload["overall_pass_measured_gates"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

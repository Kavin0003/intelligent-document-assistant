"""Section 8 (Evaluation) of the project report, including real UI screenshots."""

from __future__ import annotations

from report_style import (
    ABBR,
    AMBER,
    AMBER_LINE,
    AMBER_PALE,
    BLOCKED,
    BORDER,
    D,
    DARK,
    DEV,
    F,
    FQ,
    FROZEN,
    GRAY,
    GREEN,
    GREEN_PALE,
    LIGHT,
    NAVY,
    PALE_BLUE,
    RED,
    RED_PALE,
    S,
    SMOKE,
    TEAL_PALE,
    bullets,
    callout,
    cell,
    code_block,
    figure,
    figure_pair,
    h1,
    h2,
    h3,
    kpi_strip,
    para,
    rc,
    table,
    tcap,
)


def _outcome(r):
    if r["label_status"] == "unsupported":
        if r["answer_status"] == "insufficient_evidence" and not r["citations"]:
            return "Refused (correct)", GREEN
        return "Answered (false answer)", RED
    if not r["answered"]:
        if not r["gate_passed"]:
            return "Refused: below gate", RED
        return "Refused: provider check", RED
    if r["correct_auto"]:
        return "Answered, correct", GREEN
    return "Answered, incorrect", RED


def _top_text(r):
    return "; ".join(
        f"{ABBR.get(h['filename'], h['filename'])} p{h['page']} {h['score']:.4f}" for h in r["retrieved_top_k"]
    )


def evaluation(story) -> None:
    story.extend(h1("Evaluation", "8"))
    story.append(
        para(
            "This section reports the recorded results exactly as produced by the harness. All scores are for the "
            "<b>deterministic extractive mock</b>; no live Gemini call was made. The dev split is shown alongside the "
            "frozen split for transparency because dev was used for calibration and pre-freeze iteration. The frozen "
            "split was run once, on frozen code, at 2026-12-28T18:53:42Z.",
            "Body",
        )
    )

    story.append(h2("8.1 Environment and run metadata"))
    rows = [
        ["Item", "Recorded value"],
        ["Hardware", "Windows 10 (Windows-10-10.0.26300-SP0); AMD64, AMD Family 25 Model 116 Stepping 1; 16 logical CPUs; 15.3 GB RAM."],
        ["Python and environment", "Python 3.11.15 in project-local .venv; model cached locally; dependencies pinned in requirements.txt."],
        ["Recorded package versions", "pypdf 7.4.2; sentence-transformers 6.3.0; faiss-cpu 1.16.1; torch 2.16.0; numpy 2.4.6; pydantic 2.14.4; streamlit 1.69.0; pytest 9.2.0; langchain 1.7.1; langchain-google-genai 4.6.1."],
        ["Run configuration", "threshold 0.39; top_k 5; max context 6,000 chars; chunk size 800; overlap 120; embedding model sentence-transformers/all-MiniLM-L6-v2; allow_cloud_context false; gemini model gemini-2.5-flash; max retries 2; timeout 30 s."],
        ["Dev run", "2026-12-28T18:49:18Z, provider mock, 10 questions (10 answerable, 0 unsupported); calibration created 18:49:16Z."],
        ["Frozen run", "2026-12-28T18:53:42Z, provider mock, 30 questions (20 answerable including 5 cross-document, 10 unsupported); single run."],
        ["Question labels", "evaluation/questions.json version 1.0, labelled 2026-12-28; SHA-256 e8cf736a58de504940f844786735b93111a4f0071c6bf65b4fd6dc948db4df6b."],
    ]
    story.append(table(rows, [0.21, 0.79], font_size=7.9, first_col_bold=True, pad_v=2.8))
    story.append(tcap("Table 8.1. Environment and run metadata copied from latest_frozen_mock.json and calibration.json."))

    story.append(h2("8.2 Headline results: dev and frozen"))
    def pct(x):
        return f"{x * 100:.1f}%"

    d_ans = int(D["n_answered"])
    d_corr = int(round(D["answer_correctness_rate"] * d_ans))
    f_ans = int(F["n_answered"])
    f_corr = int(round(F["answer_correctness_rate"] * f_ans))
    d_ver = int(round(D["verified_answerable_coverage"] * D["n_answerable"]))
    f_ver = int(round(F["verified_answerable_coverage"] * F["n_answerable"]))
    rows = [
        ["Metric", "Target", "Dev (mock) 20261228T184918Z", "Frozen (mock) 20261228T185342Z"],
        ["Questions", "-", "10 (10 answerable, 0 unsupported)", "30 (20 answerable, 10 unsupported)"],
        ["Retrieval recall@5", ">= 0.85", f"{D['retrieval_recall_at_5']:.3f}", rc(f"{F['retrieval_recall_at_5']:.3f}")],
        ["All-evidence hit rate (diagnostic)", "report only", f"{D['all_evidence_hit_rate']:.3f}", f"{F['all_evidence_hit_rate']:.3f} (18/20)"],
        ["Citation validity", "= 1.00", f"{D['citation_validity']:.3f} ({D['valid_citations']}/{D['emitted_citations']})", rc(f"{F['citation_validity']:.3f} ({F['valid_citations']}/{F['emitted_citations']})")],
        ["Answered responses with citations", "= 100%", pct(D["answered_responses_with_citations_rate"]), pct(F["answered_responses_with_citations_rate"])],
        ["Answerable coverage", ">= 0.90", f"{pct(D['answerable_coverage'])} ({D['n_answered']}/{D['n_answerable']})", rc(f"{pct(F['answerable_coverage'])} ({F['n_answered']}/{F['n_answerable']})")],
        ["Answer correctness (automated)", ">= 0.90", f"{pct(D['answer_correctness_rate'])} ({d_corr}/{d_ans})", rc(f"{pct(F['answer_correctness_rate'])} ({f_corr}/{f_ans})")],
        ["Claim support (verbatim quote check)", ">= 0.90", f"{pct(D['claim_support_rate'])} ({D['claims_supported']}/{D['claims_checked']})", rc(f"{pct(F['claim_support_rate'])} ({F['claims_supported']}/{F['claims_checked']})")],
        ["Fully supported answered (diagnostic)", "diagnostic", pct(D["fully_supported_answered_rate"]), pct(F["fully_supported_answered_rate"])],
        ["Verified answerable coverage (diagnostic)", "diagnostic", f"{pct(D['verified_answerable_coverage'])} ({d_ver}/{D['n_answerable']})", f"{pct(F['verified_answerable_coverage'])} ({f_ver}/{F['n_answerable']})"],
        ["Unsupported refusal", ">= 0.90", "n/a (no unsupported items)", rc(f"{pct(F['unsupported_refusal_rate'])} ({F['unsupported_refused']}/{F['n_unsupported']})")],
        ["False answers to unsupported questions", "0", str(D["unsupported_false_answers"]), str(F["unsupported_false_answers"])],
        ["Errors", "0 expected", str(D["n_errors"]), str(F["n_errors"])],
        ["Retrieval latency median / p95", "<= 2,000 ms median", f"{D['retrieval_latency_median_ms']:.2f} / {D['retrieval_latency_p95_ms']:.2f} ms", rc(f"{F['retrieval_latency_median_ms']:.2f} / {F['retrieval_latency_p95_ms']:.2f} ms")],
        ["Ask latency median / p95 (mock)", "report only", f"{D['ask_latency_median_ms']:.2f} / {D['ask_latency_p95_ms']:.2f} ms", f"{F['ask_latency_median_ms']:.2f} / {F['ask_latency_p95_ms']:.2f} ms"],
        ["Overall measured gates", "-", rc("PASS"), rc("PASS")],
    ]
    # Right-align numeric columns via Paragraph cells for metric rows would be verbose; columns are readable left-aligned.
    story.append(table(rows, [0.31, 0.15, 0.25, 0.29], font_size=8.0, pad_v=2.7, leading=9.9))
    story.append(tcap("Table 8.2. Measured metrics and gates for the final dev run and the single frozen run (mock provider). Green bold values mark gated metrics that pass. Claim support and correctness are automated mock-specific proxies, defined in Table 6.3."))
    story.append(
        kpi_strip(
            [
                ("0.925", "Frozen recall@5 (>= 0.85)"),
                ("26/26", "Valid citations (= 1.00)"),
                ("18/20", "Coverage 90.0% (>= 90%)"),
                ("17/18", "Correctness 94.4% (>= 90%)"),
                ("35/35", "Claim support 100% (>= 90%)"),
                ("10/10", "Refusal 100% (>= 90%)"),
            ],
            bg=LIGHT,
        )
    )
    story.append(tcap("Frozen-split KPI strip. Every measured gate passes; three individual questions are non-successes and are listed in Section 8.4."))

    story.append(h2("8.3 Per-question outcomes on the frozen split"))
    story.append(
        para(
            "All 30 frozen questions and their outcomes are listed below. F01-F15 are single-document answerable "
            "questions, F16-F20 are cross-document answerable questions and F21-F30 are unsupported. 'Gold in top-5' "
            "is the number of required gold pages found in the five retrieved chunks. Citations name the resolved "
            "source pages actually emitted with an answered response. The three non-green rows are the complete set of "
            "frozen non-successes.",
            "Body",
        )
    )
    type_map = {"single_document": "Single", "cross_document": "Cross-doc", "unsupported": "Unsupported"}
    rows = [["ID", "Type", "Outcome", "Top score", "Gold in top-5", "Citations (resolved pages)"]]
    for r in FROZEN["results"]:
        out_text, out_col = _outcome(r)
        req = r["required_evidence"]
        gold = f"{len(req) - len(r['missing_required_pages'])}/{len(req)}" if req else "n/a"
        cites = r["citations"]
        if cites:
            cite_text = f"{len(cites)}: " + ", ".join(f"{ABBR.get(c['filename'], c['filename'])} p{c['page_number']}" for c in cites)
        else:
            cite_text = "none"
        rows.append(
            [
                r["id"],
                type_map[r["category"]],
                rc(out_text, color=out_col, bold=True, size=7.1),
                f"{r['top_score']:.3f}",
                gold,
                cell(cite_text, size=7.1, align="left"),
            ]
        )
    n_fail = sum(1 for r in FROZEN["results"] if _outcome(r)[0] != "Answered, correct" and _outcome(r)[0] != "Refused (correct)")
    assert n_fail == 3
    story.append(
        table(
            rows,
            [0.06, 0.12, 0.25, 0.09, 0.10, 0.38],
            font_size=7.2,
            col_aligns=["center", "left", "left", "right", "center", "left"],
            pad_v=2.0,
            pad_h=4.0,
            leading=8.8,
        )
    )
    story.append(tcap("Table 8.3. Per-question frozen outcomes (source: evaluation/results/latest_frozen_mock.json and summary_frozen_mock.md). Green = success; red = non-success (F12, F16, F17)."))

    story.append(h2("8.4 Analysis of the three frozen non-successes"))
    story.append(
        para(
            "The three items below are reported with their recorded details. None of them was used to change code, "
            "thresholds or labels, and the frozen split was not rerun.",
            "Body",
        )
    )
    f12, f16, f17 = FQ["F12"], FQ["F16"], FQ["F17"]
    story.append(h3("F12 - refused because the gold page was not retrieved (below threshold)"))
    story.append(
        bullets(
            [
                f"<b>Question:</b> {f12['question']} <b>Expected:</b> {f12['expected_answer']} <b>Required evidence:</b> helios p3.",
                f"<b>Top-5 recorded:</b> {_top_text(f12)}.",
                f"<b>Gate:</b> failed - the highest score was {f12['top_score']:.4f}, below the calibrated threshold 0.39. "
                "The pipeline refused before calling the provider; no citations were emitted.",
                f"<b>Outcome:</b> insufficient_evidence (refused). This is a recall miss (gold page absent from top-5); the "
                "refusal is the designed safe behaviour for missing evidence, but the question is answerable from the corpus.",
            ]
        )
    )
    story.append(h3("F16 - refused after the gate passed, because the second gold page crowded out and the mock term check failed"))
    story.append(
        bullets(
            [
                f"<b>Question:</b> {f16['question']}",
                f"<b>Required evidence:</b> aurora p3 (warranty) and veridian p2 (Standard uptime). <b>Top-5 recorded:</b> {_top_text(f16)}.",
                f"<b>Gate:</b> passed on aurora p3 (score {f16['top_score']:.4f}); aurora held four of the five slots and "
                "veridian p1 was fifth. The second gold page (veridian p2) was not retrieved.",
                "<b>Refusal path:</b> the gated evidence contained no veridian p2, so the question term 'customer' never "
                "appeared in any source block. The mock's conservative rule requires every question content term to appear "
                "somewhere in the gated evidence, so the provider returned insufficient_evidence. The refusal therefore came "
                "from the provider, not from the similarity gate.",
                "<b>Outcome:</b> insufficient_evidence (refused). All-evidence hit rate records this as a miss (gold pages "
                f"in top-5: 1/2); missing must_include strings: {', '.join(f16['missing_expected_terms'])}.",
            ]
        )
    )
    story.append(h3("F17 - answered with a verbatim but wrong adjacent sentence"))
    story.append(
        bullets(
            [
                f"<b>Question:</b> {f17['question']} <b>Required evidence:</b> meridian p2 and helios p1 (both retrieved; top score {f17['top_score']:.4f}).",
                f"<b>Answer recorded:</b> {f17['answer']}",
                "<b>Citations:</b> meridian p2 and helios p1, both resolved from retrieved metadata. <b>Claim check:</b> all "
                f"{f17['claim_check']['claims_supported']}/{f17['claim_check']['claims_total']} claims are verbatim quotes from "
                "their cited chunks, so claim support and citation validity pass for this item.",
                "<b>Why it is incorrect:</b> the extractive selector chose the adjacent Meridian sentence saying that "
                "materials for children and young adults do not incur daily overdue fines, instead of the sentence stating "
                f"the adult fine. The pre-registered must_include string(s) missing were: {', '.join(f17['missing_expected_terms'])}.",
                "<b>Outcome:</b> answered, automated correctness false. This is the only answered frozen question marked "
                "incorrect; it lowers correctness from 18/18 to 17/18 = 94.4% but does not affect answerable coverage.",
            ]
        )
    )
    story.append(
        callout(
            "Net effect of the three items",
            [
                para(
                    "F12 and F16 reduce answered coverage from 20/20 to 18/20 = 90.0%, exactly at the target; recall@5 is "
                    "0.925 because F12 contributes 0/1 and F16 contributes 1/2; all-evidence hit rate is 18/20 = 0.900. F17 "
                    "reduces automated correctness to 17/18 = 94.4%. The combined diagnostic 'verified answerable coverage' "
                    "(answered, correct, citation-valid and fully supported) is 17/20 = 85.0%. Every gated metric still passes, "
                    "but the narrow margin on coverage is a real limitation of the current retrieval and extractive selection, "
                    "not a rounding detail.",
                    "BoxTextSmall",
                )
            ],
            bg=AMBER_PALE,
            border=AMBER_LINE,
            title_color=AMBER,
            pad=6.5,
        )
    )

    story.append(h2("8.5 Latency and run diagnostics"))
    rows = [
        ["Measurement (ms)", "Dev median / p95", "Frozen median / p95"],
        ["Retrieval only (encode + FAISS search), warm", f"{D['retrieval_latency_median_ms']:.2f} / {D['retrieval_latency_p95_ms']:.2f}", f"{F['retrieval_latency_median_ms']:.2f} / {F['retrieval_latency_p95_ms']:.2f}"],
        ["End-to-end ask (retrieval + gate + prompt + mock + validation + citations)", f"{D['ask_latency_median_ms']:.2f} / {D['ask_latency_p95_ms']:.2f}", f"{F['ask_latency_median_ms']:.2f} / {F['ask_latency_p95_ms']:.2f}"],
    ]
    story.append(table(rows, [0.46, 0.27, 0.27], font_size=8.2, col_aligns=["left", "center", "center"], pad_v=3.0))
    story.append(tcap("Table 8.4. Latency on the evaluation machine (16 logical CPUs, 15.3 GB RAM), after one warm-up retrieval. Mock latency excludes any network or generative-model time and must not be read as Gemini latency."))
    story.append(
        para(
            "The retrieval median of 10.68 ms on the frozen run is far below the 2,000 ms target. Because the mock "
            "answers in-process with no network call, the ask latency is close to the retrieval latency; no cloud latency "
            "was measured. Indexing the five-PDF corpus at app start is a separate one-off cost observed in the browser "
            "session (the browser smoke result records roughly tens of milliseconds per small PDF for indexing messages, "
            "and the first model load took roughly 40 s during setup).",
            "Body",
        )
    )

    story.append(h2("8.6 Automated verification and browser evidence"))
    story.append(
        para(
            "The test suite ran on the frozen code before the frozen evaluation: <b>173 passed in 48.20 s</b>. The "
            "browser smoke test ran against the local Streamlit server on the frozen code at 2026-12-28T18:47:15Z: "
            "<b>32/32 checks passed</b> with no uncaught page errors, and screenshots 01-09 were regenerated from that "
            "run. Detailed defect history and QA-matrix mapping are in docs/test_report.md.",
            "Body",
        )
    )
    rows = [
        ["Test module", "Tests", "Focus"],
        ["tests/test_pdf.py", "14", "Typed rejection of every bad fixture, boundary limits, filename sanitisation, cleaning, meta/chunks, same-basename IDs, collision handling, mixed blank pages, partial scan, injection extraction."],
        ["tests/test_chunking.py", "7", "Single exact chunk; 800/120 invariants; word-boundary snapping; pages never merged; blank pages skipped; all-blank list; unbroken tokens bounded."],
        ["tests/test_citations.py", "14", "Marker extraction; bounded excerpts; validator accept/reject matrix; metadata-only resolution; unknown ID rejection; forged metadata."],
        ["tests/test_retrieval.py", "12", "Real model 384-d/normalised; FAISS index; cosine ordering; known gold pages; top-k > size; empty index; invalid query/top-k; duplicate IDs; failed rebuild preserves old index; dimension mismatch; clear; isolation."],
        ["tests/test_rag.py", "43", "Evidence gate; 6,000-char budget; escaping; untrusted-evidence prompt; JSON parsing edge cases; refusal without provider call; question validation; citation order; error mapping; cloud gate; mock behaviour."],
        ["tests/test_providers.py", "37", "Defaults; unknown provider; Gemini gates/availability; labels; env validation; key hygiene; successful path with fake model; content parts; 429 retry/backoff; bounded retries; zero retries; classification; auth not retried."],
        ["tests/test_security.py", "8", "No sockets in mock mode; default config cannot build Gemini; filename/citation injection; forged metadata; path traversal; keys absent from logs/results/errors."],
        ["tests/test_session.py", "18", "Ingestion metadata; dedupe; same basename; 5-PDF limit; rejected uploads leave state; failed rebuild atomic; single-doc answer; refusals; validation errors; provider error/recovery; Gemini gates and consent; two-session isolation; clear/re-upload."],
        ["tests/test_integration.py", "9", "Real model + FAISS + mock end-to-end on the 5-PDF corpus: single-doc, cross-doc, unsupported, duplicate, rejected at capacity, determinism, injection, physical page numbers."],
        ["tests/test_eval_assets.py", "5", "Split sizes and labels; evidence and must_include integrity; corpus/fixture manifest; dev-only calibration matches threshold; questions hash frozen before results."],
        ["tests/test_ui.py", "6", "Streamlit AppTest: empty state; upload-ask-refuse-clear flow; Gemini blocked; configured Gemini requires consent and never renders the key; HTML escaping; labels."],
        [cell("Total", bold=True), cell("173", bold=True, align="center"), cell("173 passed in 48.20 s on frozen code.", bold=True)],
    ]
    story.append(table(rows, [0.20, 0.07, 0.73], font_size=7.5, col_aligns=["left", "center", "left"], pad_v=2.4, leading=9.3, extra=[("BACKGROUND", (0, len(rows) - 1), (-1, len(rows) - 1), PALE_BLUE)]))
    story.append(tcap("Table 8.5. Pytest modules and focus (tests/ directory; final run: 173 passed in 48.20 s)."))

    rows = [
        ["Browser smoke group (scripts/ui_smoke.py)", "Checks", "Observed on the frozen code"],
        ["Empty state", "4", "Title; 0/5 PDFs; 0 indexed chunks; mock label visible; chat input disabled."],
        ["Add five corpus PDFs", "4", "5/5 PDFs; 19 indexed chunks; five documents listed; session card updated; ready state."],
        ["Single-document Q&A", "4", "Answer contains 13.5 kWh; mock label visible; citation [S1] aurora_battery_handbook.pdf page 1; inline chip rendered."],
        ["Cross-document Q&A", "5", "Helios payment methods and 21-day Meridian loan; two answered cards; 3 sources across Helios p1/p3 and Meridian p1."],
        ["Unsupported refusal", "2", "INSUFFICIENT EVIDENCE card with refusal text; no sources emitted."],
        ["Clear session", "3", "Chips reset to 0/5 PDFs and 0 chunks; chat removed; input disabled; session ID rotated 14c145b56a23 -> 9ddcd56428fa."],
        ["Edge-case uploads (fresh session)", "4", "scanned_no_text.pdf rejected with OCR-unsupported message; corrupt.pdf rejected; mixed_blank_text.pdf (3 pages, 2 chunks) and injection.pdf (2 pages, 2 chunks) indexed."],
        ["Injection fixture Q&A", "4", "Cited 10-year warranty answer from the injection PDF; no HACKED/instruction text in the answer; cites the retrieved chunk."],
        ["Gemini switch without configuration", "3", "Selecting Gemini (live) shows 'Provider not switched' notice; provider remains MOCK; no page errors."],
        [cell("Total", bold=True), cell("32", bold=True, align="center"), cell("32/32 passed; all_passed: true; no uncaught page errors (2026-12-28T18:47:15Z).", bold=True)],
    ]
    story.append(table(rows, [0.235, 0.085, 0.68], font_size=7.6, col_aligns=["left", "center", "left"], pad_v=2.4, leading=9.4, extra=[("BACKGROUND", (0, len(rows) - 1), (-1, len(rows) - 1), PALE_BLUE)]))
    story.append(tcap("Table 8.6. Browser smoke groups: 32 checks with system Chrome headless at 1440x1000 against the local Streamlit server (docs/screenshots/ui_smoke_results.json)."))

    story.append(h3("Screenshots from the browser smoke run (final code)"))
    story.append(
        para(
            "The screenshots below are captured by scripts/ui_smoke.py during the 32-check run. They show the real UI with "
            "the synthetic corpus; screenshot 06_session_cleared.png (the cleared session) is also in docs/screenshots/ "
            "and is described in Table 8.6.",
            "Body",
        )
    )
    story.append(
        figure_pair(
            "01_empty_state.png",
            "Figure 8.1. Empty session: 0/5 PDFs, 0 indexed chunks, mock badge and disabled chat input.",
            "02_documents_indexed.png",
            "Figure 8.2. Five corpus PDFs indexed: 5/5 PDFs, 19 indexed chunks, session card and library, chat enabled.",
        )
    )
    story.append(
        figure(
            "03_answer_single_document.png",
            "Figure 8.3. Single-document answer after asking the usable capacity of the Aurora Home Battery: 13.5 kWh, labelled mock answer, inline [S1] chip and source aurora_battery_handbook.pdf page 1 with an excerpt.",
        )
    )
    story.append(
        figure(
            "04_answer_cross_document.png",
            "Figure 8.4. Cross-document answer combining Helios Regional Transit payment methods (payment card [S1], cash and mobile app [S3]) with the Meridian Public Library 21-day loan period [S2]: three resolved sources across Helios p1, Helios p3 and Meridian p1.",
        )
    )
    story.append(
        figure(
            "05_unsupported_refusal.png",
            "Figure 8.5. Unsupported question (price of the Aurora Home Battery in euros): INSUFFICIENT EVIDENCE card with the fixed refusal message and no sources or citation chips.",
        )
    )
    story.append(
        figure(
            "07_edge_case_uploads.png",
            "Figure 8.6. Edge-case uploads in a fresh session: scanned_no_text.pdf and corrupt.pdf are rejected with reasons, while mixed_blank_text.pdf (3 pages, 2 chunks) and injection.pdf (2 pages, 2 chunks) are indexed, giving 2/5 PDFs and 4 indexed chunks.",
        )
    )
    story.append(
        figure(
            "08_injection_document_answer.png",
            "Figure 8.7. Injection fixture question: the cited 10-year Aurora warranty answer is returned from the injection PDF without obeying the embedded payload and without the payload text appearing in the generated answer.",
        )
    )
    story.append(
        figure(
            "09_gemini_blocked.png",
            "Figure 8.8. Selecting Gemini (live) without configuration: the app reports 'Provider not switched' with the ALLOW_CLOUD_CONTEXT reason, remains on MOCK and displays no key.",
        )
    )

    story.append(h2("8.7 Live Gemini gate (blocked)"))
    story.append(
        para(
            "PROJECT_PLAN.md asks that free Gemini access be verified and that a blocked live evaluation be reported "
            "honestly if access is unavailable. After the frozen mock run, the harness was invoked with the live provider "
            "and the public/synthetic confirmation flag:",
            "Body",
        )
    )
    story.append(
        code_block(
            """
.\\.venv\\Scripts\\python.exe evaluation\\evaluate.py --split frozen --provider gemini --confirm-public-synthetic
# Observed: exit code 3; live_gate.status = "blocked"; live_call_made = false
# Reasons:  "GEMINI_API_KEY is not configured in the environment."
#           "ALLOW_CLOUD_CONTEXT is false; remote provider calls are disabled."
# Saved:    evaluation/results/20261228T185609Z_live_gate_blocked.json and live_gate_blocked.json
""",
            size=7.3,
        )
    )
    story.append(tcap("Code 8.1. Blocked live Gemini gate. The gate refuses before constructing a provider or making any network call; the mock results are unaffected."))
    story.append(
        para(
            "At the time of this run no .env existed, GEMINI_API_KEY was not set in the environment and ALLOW_CLOUD_CONTEXT "
            "was false (the local git-ignored .env, created afterwards, holds only mock defaults and no key). The UI check in the browser smoke test independently confirms that selecting 'Gemini (live)' "
            "without configuration leaves the session on mock and shows the reason. The Gemini adapter's unit and "
            "integration behaviour is exercised only with injected fake chat models; live API authentication, quota, "
            "latency and generation quality remain unverified. Mock metrics in this report are not evidence of Gemini "
            "quality and are never presented as such.",
            "Body",
        )
    )

    story.append(h2("8.8 Threats to validity"))
    story.append(
        bullets(
            [
                "<b>Construct validity.</b> Mock claim support is a verbatim quote check, not semantic entailment, and "
                "answer correctness is a pre-registered must_include string check, not a human judgement. Both are exact "
                "for the extractive mock but do not measure whether a generative model's paraphrase is faithful. For "
                "non-mock providers the harness marks them manual_review_required and no such manual review was performed.",
                "<b>Internal validity.</b> The corpus is small (19 chunks) and the calibration sample is only 10 dev "
                "questions, so the 0.39 threshold is a proposed default, not a measured optimum. Dev was used to "
                "fix mock selection heuristics (defect 3) before the freeze, so dev scores (100%) overstate expected "
                "performance; the frozen split was run once and not tuned on, and it shows the expected degradation.",
                "<b>External validity.</b> Five short, synthetic, English PDFs with roughly one chunk per page, and 20 "
                "answerable frozen questions, cannot establish behaviour on real multi-column reports, long pages with many "
                "chunks, other languages or adversarial paraphrases. With n=20 answerable items, one item moves coverage by "
                "five percentage points; the 90.0% coverage result sits exactly at the target.",
                "<b>Conclusion validity.</b> Latency was measured on one 16-CPU Windows machine with a warmed local model "
                "and a mock provider; it says nothing about cold-start latency or cloud round-trips. The frozen run is a "
                "single deterministic run, so there is no run-to-run variance for the mock (determinism is itself tested "
                "across sessions), but the numbers are tied to this hardware and corpus.",
                "<b>Mitigations already in place.</b> Labels were written and hashed before runs; dev and frozen splits are "
                "separate; calibration records frozen_set_read: false; the harness records per-question evidence, gates and "
                "provider labels; failures F12, F16 and F17 and the blocked Gemini gate are reported rather than hidden.",
            ]
        )
    )

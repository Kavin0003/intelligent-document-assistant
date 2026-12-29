"""Front matter and sections 1-4 of the project report."""

from __future__ import annotations

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, Spacer, Table, TableStyle

from report_style import (
    AMBER,
    AMBER_LINE,
    AMBER_PALE,
    BORDER,
    CALIB,
    CONTENT_W,
    D,
    DARK,
    DEEP_NAVY,
    F,
    GRAY,
    GREEN,
    LIGHT,
    LIGHT_GRAY,
    MINT,
    NAVY,
    PALE_BLUE,
    PANEL_LINE,
    PANEL_NAVY,
    RED,
    RED_LINE,
    RED_PALE,
    S,
    SMOKE,
    SUB_TEXT,
    TEAL,
    TEAL_PALE,
    WHITE,
    bullets,
    callout,
    cell,
    clean,
    esc,
    h1,
    h2,
    h3,
    kpi_strip,
    P as para,
    rc,
    table,
    tcap,
)


# ---------------------------------------------------------------------------
# Cover and contents
# ---------------------------------------------------------------------------
def cover(story) -> None:
    story.append(Spacer(1, 0.42 * inch))
    story.append(Paragraph("MVP v1.0&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;29 DECEMBER 2026&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;PROJECT REPORT", S["CoverKicker"]))
    story.append(Spacer(1, 0.16 * inch))
    story.append(Paragraph("Intelligent Document<br/>Assistant", S["CoverTitle"]))
    story.append(Spacer(1, 0.14 * inch))
    story.append(
        Paragraph(
            "Context-aware PDF question answering with verifiable page citations and evidence-gated refusal",
            S["CoverSub"],
        )
    )
    story.append(Spacer(1, 0.22 * inch))

    chips = ["Local-first", "Mock by default", "Gemini opt-in", "Page-level citations"]
    chip_cells = [
        Paragraph(
            clean(c),
            ParagraphStyle(
                "chip", fontName="Helvetica-Bold", fontSize=8.6, leading=10.5, textColor=WHITE, alignment=1
            ),
        )
        for c in chips
    ]
    chip_table = Table([chip_cells], colWidths=[CONTENT_W * f for f in (0.19, 0.25, 0.23, 0.33)])
    chip_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PANEL_NAVY),
                ("BOX", (0, 0), (-1, -1), 0.7, PANEL_LINE),
                ("INNERGRID", (0, 0), (-1, -1), 0.7, PANEL_LINE),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(chip_table)
    story.append(Spacer(1, 0.18 * inch))

    story.append(
        kpi_strip(
            [
                ("0.925", "Frozen retrieval recall@5 (target >= 0.85)"),
                ("26 / 26", "Citations valid (100%)"),
                ("90.0%", "Answerable coverage (18/20)"),
                ("10 / 10", "Unsupported questions refused"),
            ]
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    prov_title = Paragraph("TEAM AND PROVENANCE", S["CoverPanelTitle"])
    prov_body = [
        Paragraph(
            "<b>Project_plan roles.</b> PROJECT_PLAN.md proposes <b>Maha</b> (UI, session isolation, integration), "
            "<b>Poorvisha</b> (PDF validation, extraction, chunking), <b>Srinithi</b> (embeddings, FAISS, retrieval "
            "evaluation) and <b>Kavin Anand</b> (providers, grounding, citations, refusal, security, evaluation).",
            S["CoverPanelBody"],
        ),
        Paragraph(
            "This MVP was implemented in a single working session for <b>Kavin Anand</b> (AI-assisted, 28-29 December 2026). "
            "No code, tests or documents by the other proposed members are claimed. "
            "<font color='#B8CFE2'>docs/team_plan.md is a maintenance and handoff map, not a record of separate authorship.</font>",
            S["CoverPanelBody"],
        ),
    ]
    # Keep the title and both paragraphs in one cell so padding is compact.
    prov_cell = Table(
        [[[prov_title] + prov_body]],
        colWidths=[CONTENT_W],
    )
    prov_cell.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PANEL_NAVY),
                ("BOX", (0, 0), (-1, -1), 0.7, PANEL_LINE),
                ("LEFTPADDING", (0, 0), (-1, -1), 11),
                ("RIGHTPADDING", (0, 0), (-1, -1), 11),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(prov_cell)
    story.append(Spacer(1, 0.10 * inch))

    blocked = callout(
        "LIVE GEMINI EVALUATION: BLOCKED",
        [
            Paragraph(
                "No GEMINI_API_KEY is configured and ALLOW_CLOUD_CONTEXT=false. The gate command exited 3 with "
                "<b>live_call_made: false</b>; no outbound request was made. <b>Mock scores are not Gemini quality.</b>",
                ParagraphStyle("blockedtext", parent=S["BoxText"], fontSize=8.5, leading=11.4, textColor=DARK),
            )
        ],
        bg=AMBER_PALE,
        border=AMBER_LINE,
        title_color=AMBER,
        pad=6.5,
    )
    story.append(blocked)
    story.append(Spacer(1, 0.10 * inch))
    story.append(
        Paragraph(
            "Default provider: deterministic extractive mock (offline, not a generative model). "
            "Scores: dev run 2026-12-28T18:49:18Z (10 questions) and single frozen run 2026-12-28T18:53:42Z "
            "(30 questions) on frozen code; 173 pytest tests and 32/32 browser checks passed on the same code.",
            S["CoverSmall"],
        )
    )


def contents(story) -> None:
    story.extend(h1("Contents"))
    rows = [
        ["#", "Section", "What it covers"],
        ["1", "Abstract", "Problem, approach, headline frozen results and status in one page."],
        ["2", "Introduction", "Problem context, objectives, contributions, provenance and scope."],
        ["3", "Related Work", "RAG, dense retrieval and FAISS, evaluation, attribution and LLM security."],
        ["4", "Requirements", "Functional and non-functional requirements, fixed defaults, acceptance targets."],
        ["5", "Design", "Architecture, data contracts, ingestion, retrieval, RAG, session isolation and UI."],
        ["6", "Methodology", "Synthetic corpus, questions, metrics, dev-only calibration and evaluation protocol."],
        ["7", "Implementation", "Module map, algorithms, mock and Gemini providers, defects fixed, reproducibility."],
        ["8", "Evaluation", "Environment, dev and frozen results, per-question outcomes, latency, gate, UI evidence."],
        ["9", "Security and Privacy", "Assets, threats, implemented controls, verification and residual risk."],
        ["10", "Limitations", "What the evidence does and does not support."],
        ["11", "Conclusion and Future Work", "Findings and prioritized next steps."],
        ["12", "References", "Papers, standards and tool documentation cited in this report."],
        ["A", "Appendix A: Artifacts and Commands", "Evidence file map and exact reproduction commands."],
    ]
    story.append(
        table(
            rows,
            [0.05, 0.27, 0.68],
            font_size=8.5,
            col_aligns=["center", "left", "left"],
            first_col_bold=True,
            pad_v=3.4,
        )
    )
    story.append(Spacer(1, 10))

    story.append(
        callout(
            "Evidence base for every number in this report",
            bullets(
                [
                    "<b>Evaluation JSON:</b> evaluation/results/latest_frozen_mock.json (single frozen run, 30 questions), "
                    "latest_dev_mock.json (10 questions), calibration.json (dev-only threshold), live_gate_blocked.json.",
                    "<b>Human-readable summaries:</b> evaluation/results/summary_frozen_mock.md and summary_dev_mock.md "
                    "(includes the full per-question table).",
                    "<b>Questions and labels:</b> evaluation/questions.json, SHA-256 e8cf736a...b4df6b, version 1.0, labelled 2026-12-28.",
                    "<b>Browser evidence:</b> docs/screenshots/ui_smoke_results.json (32/32) and screenshots 01-09 captured from the same run.",
                    "<b>Verification detail:</b> TEST_RESULTS.md (commands, outputs, defects), docs/test_report.md (QA matrix), "
                    "docs/evaluation.md (metric definitions), docs/architecture.md (design), docs/demo_script.md.",
                ],
                style="BulletBox",
            ),
            bg=LIGHT,
            border=BORDER,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        callout(
            "Reading note: provider honesty",
            [
                para(
                    "Every measured score in this report is for the <b>deterministic extractive mock</b> (LLM_PROVIDER=mock), "
                    "which is offline and is <b>not a generative model</b>. The mock validates ingestion, retrieval, gating, "
                    "citation resolution, refusal and the evaluation harness; it is <b>not evidence of Gemini answer quality</b>. "
                    "Live Gemini evaluation could not run in this environment because no key was configured and cloud context was "
                    "disabled. The blocked gate output is recorded at <font face='Courier'>evaluation/results/live_gate_blocked.json</font>.",
                    "BoxText",
                )
            ],
            bg=AMBER_PALE,
            border=AMBER_LINE,
            title_color=AMBER,
        )
    )


# ---------------------------------------------------------------------------
# 1 Abstract
# ---------------------------------------------------------------------------
def abstract(story) -> None:
    story.extend(h1("Abstract", "1"))
    story.append(
        para(
            "This report documents a local-first prototype that answers natural-language questions over multiple text PDFs "
            "with verifiable page citations and explicit refusal when the documents do not contain the evidence. The system "
            "validates each upload cheaply, extracts text per physical page with PyPDF, cleans it deterministically and "
            "splits it into page-local chunks (800 characters, at least 120 characters of overlap). Chunks are embedded "
            "locally with sentence-transformers/all-MiniLM-L6-v2 (384 dimensions), L2-normalised and searched with an exact "
            "per-session FAISS IndexFlatIP index (top-5). A similarity threshold of 0.39, calibrated on ten development "
            "questions only, gates evidence before any provider call. A second gate requires both ALLOW_CLOUD_CONTEXT=true "
            "and per-session consent before a remote provider can be used. Providers return a strict JSON object that is "
            "parsed and validated; every citation is resolved from retrieved chunk metadata, never from provider-supplied "
            "filenames or page numbers. The default provider is a deterministic extractive mock that is explicitly labelled "
            "as not generative and makes no network calls; a Gemini adapter exists behind the cloud gates.",
            "Body",
        )
    )
    story.append(
        para(
            "The evaluation uses five controlled synthetic PDFs (19 pages, 19 chunks) and 40 pre-registered questions: "
            "10 development questions used for calibration and 30 frozen questions evaluated exactly once on frozen code. "
            "On the frozen split with the mock provider, retrieval recall@5 was <b>0.925</b> (target >= 0.85), citation "
            "validity <b>26/26</b> (100%), answered coverage <b>18/20 = 90.0%</b>, automated answer correctness "
            "<b>17/18 = 94.4%</b>, claim support <b>35/35</b> (verbatim quote check), unsupported refusal <b>10/10</b> with zero "
            "false answers, and warm retrieval latency a median of <b>10.68 ms</b> (p95 13.12 ms). Every measured gate passed. "
            "Three frozen questions did not fully succeed and are reported in detail: F12 and F16 were refused because a "
            "required gold page was outside the top 5, and F17 was answered with a true but adjacent sentence that omitted "
            "the requested fine amount. In total, <b>173 pytest tests</b> and <b>32/32 Playwright browser checks</b> passed on "
            "the frozen code. Live Gemini evaluation and a live Gemini demo are <b>blocked</b> (no GEMINI_API_KEY configured, "
            "cloud context disabled; no call was made), so no claims are made about Gemini quality.",
            "Body",
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        kpi_strip(
            [
                ("0.925", "Frozen recall@5 (gate >= 0.85)"),
                ("26 / 26", "Valid citations (gate = 1.00)"),
                ("18/20 (90.0%)", "Answered coverage (gate >= 90%)"),
                ("17/18 (94.4%)", "Correctness (gate >= 90%)"),
                ("10/10", "Unsupported refused (gate >= 90%)"),
            ]
        )
    )
    story.append(tcap("Figure-free summary strip: headline frozen-split metrics for the deterministic extractive mock (30 questions, run 2026-12-28T18:53:42Z). All are automated checks defined in Section 6.4."))
    story.append(
        para(
            "<b>Keywords:</b> retrieval-augmented generation; PDF question answering; sentence embeddings; FAISS; "
            "page-level citations; evidence-gated refusal; prompt-injection resistance; local-first privacy; honest evaluation.",
            "BodyLeft",
        )
    )


# ---------------------------------------------------------------------------
# 2 Introduction
# ---------------------------------------------------------------------------
def introduction(story) -> None:
    story.extend(h1("Introduction", "2"))
    story.append(h2("2.1 Problem context"))
    story.append(
        para(
            "Knowledge that should inform a single decision is routinely split across several PDFs produced by different "
            "organisations: a product handbook, a utility report, a transit guide, a library policy and a service-level "
            "agreement. A person asking a question such as \"how can I pay for transit, and how long may I keep a library "
            "item?\" must locate, read and reconcile passages in different files. General-purpose chatbots reduce that "
            "manual effort but introduce new problems: they may ignore the user's documents, hide the evidence behind an "
            "answer, fabricate plausible details or citations, or send private documents to a cloud service by default. "
            "Each failure makes the answer harder to trust precisely where traceability matters.",
            "Body",
        )
    )
    story.append(
        para(
            "The 2026 brief captured in PROJECT_PLAN.md asks for a local-first Streamlit prototype that answers questions "
            "across several PDFs, cites the physical page supporting each claim and refuses when the documents do not "
            "contain enough evidence. It fixes the main engineering defaults (Python 3.11, all-MiniLM-L6-v2 at 384 "
            "dimensions, normalised FAISS IndexFlatIP, 800-character chunks with 120 overlap, top-5 retrieval, a "
            "6,000-character context, five PDFs per session, 10 MB and 100 pages per PDF, 1,000-character questions, mock "
            "provider by default and cloud context disabled). It also requires a measured evaluation with an honest report "
            "of failures and a blocked live-provider attempt.",
            "Body",
        )
    )
    story.append(h2("2.2 Objectives"))
    story.append(
        bullets(
            [
                "<b>Ingest reliably.</b> Validate PDFs cheaply and safely, extract text per physical page, clean it "
                "deterministically and chunk without crossing page boundaries while preserving exact offsets.",
                "<b>Retrieve locally.</b> Use a small local sentence-embedding model and an exact per-session FAISS index; "
                "calibrate the evidence threshold on development questions only.",
                "<b>Ground and verify.</b> Gate retrieval before any provider call, bound and escape untrusted evidence, "
                "require a strict structured response, validate citation consistency and resolve citations only from "
                "retrieved metadata.",
                "<b>Refuse honestly.</b> Return a fixed insufficient-evidence refusal with no citations when support is "
                "missing, and never ask a provider to answer without retrieved evidence.",
                "<b>Isolate sessions.</b> Keep documents, index, history and cloud consent per browser session, with a "
                "clear action that removes references and rotates the session identifier.",
                "<b>Preserve privacy by default.</b> Use an offline deterministic extractive mock labelled as not generative; "
                "make Gemini opt-in behind both an environment setting and explicit session consent; never log secrets.",
                "<b>Measure and report.</b> Build a synthetic corpus, a pre-registered frozen split, automated tests and a "
                "browser smoke test, and report every result, defect and non-success without tuning on the frozen split.",
            ]
        )
    )
    story.append(h2("2.3 Contributions and deliverables"))
    story.append(
        para(
            "The contribution of this MVP is not a new retrieval or generation algorithm; it is a small, auditable "
            "implementation in which the safety properties are enforced by code and checked by tests and measurements. "
            "Concretely, the repository contains:",
            "Body",
        )
    )
    story.append(
        bullets(
            [
                "An 11-module pytest suite (173 tests) covering validation, extraction, chunking invariants, retrieval, "
                "citation validation, the RAG pipeline, provider error handling, security properties, sessions, "
                "end-to-end integration, evaluation assets and Streamlit UI behaviour;",
                "A deterministic synthetic corpus builder (five PDFs, 13 edge-case fixtures), a dev-only calibration "
                "script, a 40-question evaluation harness and the recorded results of every run;",
                "A Streamlit application with multi-PDF upload, provider selection, consent UI, answer cards, citation "
                "excerpts, timing information and session reset, verified by 32 headless-Chrome checks;",
                "This report, a 10-slide presentation with speaker notes, a demo script, an architecture document, an "
                "evaluation methodology document, a QA test report, a team handoff plan and a README.",
            ]
        )
    )
    story.append(h2("2.4 Provenance, scope and honest status"))
    story.append(
        para(
            "PROJECT_PLAN.md was written as a plan for a four-person, seven-day Scrum sprint. That process is not what "
            "happened. The implementation, tests, evaluation and documentation in this repository were completed in a "
            "single working session for <b>Kavin Anand</b>, with AI coding assistance, on 28-29 December 2026. The "
            "proposed roles of Maha, Poorvisha and Srinithi are retained only as a module ownership and maintenance map in "
            "docs/team_plan.md; no work by them is claimed. The build and evaluation stayed local: no public deployment, "
            "no paid API, no external messages and no third-party or private documents. Only controlled synthetic PDFs "
            "were ever eligible for remote processing, and in the event no remote provider call was made at all. After "
            "the MVP was completed and verified, the repository was pushed to a private GitHub repository at the owner's "
            "request; the push changed no code or results.",
            "Body",
        )
    )
    story.append(
        para(
            "Two limitations frame every result that follows. First, all recorded scores are for the deterministic "
            "extractive mock, which selects verbatim sentences; they validate the pipeline, gates, citations and "
            "retrieval but cannot substitute for an evaluation of a generative model. Second, live Gemini evaluation is "
            "blocked in this environment because GEMINI_API_KEY is not configured and ALLOW_CLOUD_CONTEXT is false. The "
            "gate command was run, refused to proceed and recorded live_call_made=false; the adapter's behaviour is "
            "covered only by tests using injected fakes. These facts are repeated wherever the corresponding numbers "
            "appear so they cannot be mistaken for Gemini quality.",
            "Body",
        )
    )


# ---------------------------------------------------------------------------
# 3 Related work
# ---------------------------------------------------------------------------
def related_work(story) -> None:
    story.extend(h1("Related Work", "3"))
    story.append(
        para(
            "The system sits at the intersection of retrieval-augmented generation, dense retrieval and the evaluation and "
            "security of language-model applications. This section positions the MVP against that background; the project "
            "does not claim novel algorithms, and each design choice is deliberately small enough to audit.",
            "Body",
        )
    )
    story.append(h2("3.1 Retrieval-augmented generation"))
    story.append(
        para(
            "Retrieval-augmented generation (RAG) conditions a generator on passages retrieved from an external corpus "
            "[1]. Surveys describe the standard pattern as indexing, retrieval, optional reranking or fusion, and grounded "
            "generation, with evaluation and attribution as open problems [2]. RAG reduces reliance on parametric memory but "
            "does not remove failure modes: if the right passage is not retrieved, the generator cannot answer faithfully, "
            "and a generator may still ignore or misread retrieved evidence. The MVP therefore exposes retrieval quality "
            "(recall@5, all-evidence hit rate) separately from answer quality (coverage, correctness, claim support) and "
            "refuses before generation when no evidence passes the similarity gate.",
            "Body",
        )
    )
    story.append(h2("3.2 Dense retrieval and exact vector search"))
    story.append(
        para(
            "Sentence-BERT showed that siamese transformer encoders can produce sentence embeddings that are efficient "
            "and effective for semantic similarity [3]. This project uses the public all-MiniLM-L6-v2 sentence-transformers "
            "model, which produces 384-dimensional embeddings; vectors are L2-normalised so that an inner product equals "
            "cosine similarity. FAISS provides efficient similarity search, including exact flat indexes as well as "
            "approximate ones [4]. With at most a few hundred page-local chunks per session, an exact IndexFlatIP index is "
            "fast, deterministic and simple to isolate per session, so approximate nearest-neighbour indexes and hybrid "
            "sparse-dense retrieval are intentionally left out of the MVP. Passage-level reranking and query rewriting are "
            "likewise out of scope; Section 10 explains how the resulting retrieval misses appeared on the frozen split.",
            "Body",
        )
    )
    story.append(h2("3.3 Evaluating grounded question answering"))
    story.append(
        para(
            "RAG evaluation frameworks such as RAGAS score context relevance, faithfulness and answer relevance, often "
            "with model-based judges [5]. Work on hallucination surveys the gap between fluent output and supported "
            "content [6], and long-context studies show that models use information in the middle of long prompts less "
            "reliably than information near the edges [7] - one motivation for keeping retrieved context short, ordered "
            "by score and bounded to 6,000 characters. This MVP favours pre-registered, mostly deterministic measures that "
            "can be reproduced without a judge model: recall@5 against gold pages, citation validity, answerable coverage, "
            "must_include correctness for the extractive mock, a verbatim quote check for mock claims, unsupported refusal "
            "rate and latency. The harness marks semantic correctness and claim support as requiring manual review when a "
            "live generative provider is used, because an automated string check would overstate what was measured.",
            "Body",
        )
    )
    story.append(h2("3.4 Attribution, refusal and prompt-injection risk"))
    story.append(
        para(
            "A central risk for document assistants is that retrieved text is untrusted input. Indirect prompt injection "
            "shows that instructions embedded in retrieved documents or web pages can hijack an LLM-integrated application "
            "[8], which is why prompt-injection defences are treated as a first-class requirement rather than a prompt "
            "wording choice. The OWASP Top 10 for LLM Applications lists prompt injection and related risks such as "
            "sensitive-information disclosure and excessive agency [9]. The MVP responds with layered, testable controls: "
            "PDF text is labelled as untrusted data, escaped and delimited inside source blocks, bounded by a character "
            "budget and never given tool-executing authority; providers may return only a strict JSON object; citation "
            "identifiers are validated and resolved from retrieved metadata; the offline mock is the default and makes no "
            "network calls; remote use requires an environment switch plus per-session consent; and keys are kept out of "
            "representations, error messages and logs. For a live generative provider these are mitigations, not a "
            "guarantee, as Section 9 records.",
            "Body",
        )
    )
    story.append(h2("3.5 Positioning of this work"))
    story.append(
        para(
            "Compared with production RAG stacks, the MVP is deliberately narrow: five text PDFs per session, exact "
            "search, no OCR, no persistence, no authentication and a single local process. Its value is evidentiary. Each "
            "claimed property has a concrete check - a pytest test, a browser check or a recorded metric - and the three "
            "frozen questions that did not fully succeed, together with the blocked live Gemini gate, are reported rather "
            "than smoothed over. Within those limits the artefact is a complete, reproducible and honest baseline that a "
            "larger team can extend.",
            "Body",
        )
    )


# ---------------------------------------------------------------------------
# 4 Requirements
# ---------------------------------------------------------------------------
def requirements(story) -> None:
    story.extend(h1("Requirements", "4"))
    story.append(h2("4.1 Functional requirements"))
    rows = [
        ["ID", "Requirement", "Verification in this repository"],
        ["FR-1", "Accept up to five text PDFs per session, each at most 10 MB and 100 pages.", "tests/test_pdf.py, tests/test_session.py; boundary fixtures oversized.pdf and too_many_pages.pdf."],
        ["FR-2", "Reject wrong type, empty, corrupt, encrypted, oversized or over-page-count files with typed, safe errors; reject scanned/no-text PDFs with an OCR-unsupported explanation.", "tests/test_pdf.py (14 tests); browser smoke checks on scanned and corrupt files."],
        ["FR-3", "Deduplicate identical content by SHA-256 before extraction without consuming a slot; treat same basename with different bytes as distinct documents.", "tests/test_session.py, tests/test_pdf.py; same_filename_a/b fixtures."],
        ["FR-4", "Extract text per physical page, clean deterministically and produce page-local chunks (800 characters, at least 120 overlap) with exact offsets and stable IDs.", "tests/test_chunking.py; tests/test_pdf.py; 19-chunk corpus."],
        ["FR-5", "Embed chunks locally (all-MiniLM-L6-v2, 384-d, normalised) and retrieve top-5 by cosine similarity from a per-session FAISS IndexFlatIP index.", "tests/test_retrieval.py (12 tests) with the real model; dev and frozen recall@5."],
        ["FR-6", "Answer only from retrieved evidence, with inline [S#] markers and citations resolved from retrieved metadata; refuse explicitly when evidence is insufficient.", "tests/test_rag.py, tests/test_citations.py; evaluation gates and per-question table."],
        ["FR-7", "Keep documents, index, history and cloud consent isolated per session; Clear removes them and rotates the session identifier.", "tests/test_session.py; browser smoke checks 20-22 (reset flow)."],
        ["FR-8", "Default to an offline, clearly labelled deterministic extractive mock; allow Gemini only when configured, ALLOW_CLOUD_CONTEXT=true and the session has given consent.", "tests/test_providers.py, tests/test_security.py, tests/test_session.py; blocked live gate JSON."],
        ["FR-9", "Provide a Streamlit UI with upload, library, provider selection, consent, answer cards, citations with excerpts, timings, refusal state and errors.", "tests/test_ui.py (AppTest); scripts/ui_smoke.py (32/32 checks); screenshots 01-09."],
        ["FR-10", "Provide a reproducible evaluation harness, synthetic corpus and pre-registered labels; record results as JSON and Markdown.", "evaluation/calibrate.py, evaluation/evaluate.py; recorded dev and frozen results; tests/test_eval_assets.py."],
    ]
    story.append(table(rows, [0.065, 0.455, 0.48], font_size=8.1, col_aligns=["center", "left", "left"], first_col_bold=True, pad_v=3.0))
    story.append(tcap("Table 4.1. Functional requirements and where each is verified. Requirement wording follows PROJECT_PLAN.md."))

    story.append(h2("4.2 Non-functional requirements and constraints"))
    story.append(
        bullets(
            [
                "<b>Zero cost and zero mandatory network use:</b> no paid API is required; the default mock makes no "
                "network calls (verified by a test that blocks sockets). The embedding model is downloaded once from "
                "Hugging Face and then cached outside the repository.",
                "<b>Local-first privacy:</b> default LLM_PROVIDER=mock and ALLOW_CLOUD_CONTEXT=false; only synthetic PDFs "
                "are eligible for remote processing; .env, .venv, caches and generated indexes are git-ignored.",
                "<b>Secrets hygiene:</b> GEMINI_API_KEY is never displayed, logged, put in repr/str, or copied into error "
                "messages; raw provider exception text is classified and discarded.",
                "<b>Latency:</b> aim for warm local retrieval median <= 2 s (measured 10.68 ms on the evaluation machine).",
                "<b>Determinism and testability:</b> the mock is deterministic; external calls in tests use injected fakes; "
                "the UI is testable through Streamlit AppTest and Playwright.",
                "<b>Portability:</b> Python 3.11 (validated on 3.11.15) with versions frozen in requirements.txt from a "
                "validated virtual environment; pip check clean.",
                "<b>Out of scope for the MVP:</b> OCR, multilingual support, reranking, hybrid search, authentication, "
                "persistence, multi-user server hardening, other file formats, local generative LLMs, public deployment "
                "and paid services.",
            ]
        )
    )

    story.append(h2("4.3 Fixed plan defaults"))
    rows = [
        ["Parameter", "Value used", "Where it lives"],
        ["Chunk size / overlap", "800 characters / at least 120 characters, page-local, exact cleaned-text offsets", "src/config.py, src/document_processing/chunker.py"],
        ["Embedding model", "sentence-transformers/all-MiniLM-L6-v2, 384-dimensional, L2-normalised", "src/config.py, src/retrieval/embeddings.py"],
        ["Vector index", "FAISS IndexFlatIP per session (inner product on normalised vectors = cosine)", "src/retrieval/vector_store.py"],
        ["Retrieval depth", "top-k = 5", "src/config.py, src/rag/pipeline.py"],
        ["Evidence threshold", "0.39 (calibrated on dev only; see Section 6.5)", "src/config.py, evaluation/results/calibration.json"],
        ["Context budget", "6,000 characters of escaped evidence; truncation marked; question <= 1,000 characters", "src/config.py, src/rag/prompts.py"],
        ["Session limits", "5 PDFs per session; 10 MB and 100 pages per PDF", "src/config.py, validator.py, session.py"],
        ["Provider defaults", "LLM_PROVIDER=mock; ALLOW_CLOUD_CONTEXT=false; GEMINI_MODEL=gemini-2.5-flash", "src/config.py, src/rag/providers.py"],
        ["Provider timeout / retries", "30 s timeout; 1 + 2 attempts; exponential backoff from 1 s; max output 1,024 tokens", "src/config.py, src/rag/providers.py"],
        ["Runtime", "Python 3.11.15 in project-local .venv; 114 distributions pinned in requirements.txt", "requirements.in, requirements.txt, .venv"],
    ]
    story.append(table(rows, [0.20, 0.50, 0.30], font_size=8.0, first_col_bold=True, pad_v=3.0))
    story.append(tcap("Table 4.2. Defaults fixed by PROJECT_PLAN.md and confirmed in code. The threshold is the only value calibrated from data."))

    story.append(h2("4.4 Acceptance targets and measured status"))
    rows = [
        ["Acceptance target (from PROJECT_PLAN.md)", "Target", "Frozen outcome (mock)", "Status"],
        ["Retrieval recall@5", ">= 0.85", "0.925", rc("PASS")],
        ["Citation validity; every answered response cited", "= 1.00; 100%", "26/26 = 1.000; 100% of answered", rc("PASS")],
        ["Answerable coverage", ">= 0.90", "18/20 = 90.0%", rc("PASS")],
        ["Answer correctness (automated must_include proxy for the mock)", ">= 0.90", "17/18 = 94.4%", rc("PASS")],
        ["Claim support (verbatim quote check; mock only)", ">= 0.90", "35/35 = 100.0%", rc("PASS")],
        ["Unsupported refusal, no fabricated citations", ">= 0.90", "10/10 = 100.0%; 0 false answers; 0 invalid citations", rc("PASS")],
        ["Warm local retrieval latency (median)", "<= 2,000 ms", "10.68 ms (p95 13.12 ms)", rc("PASS")],
        ["Security, isolation and critical edge cases", "100% pass", "173 tests + 32/32 browser checks + QA matrix mapped", rc("PASS")],
        ["Live Gemini quality", "evaluate if free access is available", "No key configured, cloud disabled; gate exited 3; no call made", rc("BLOCKED", color=AMBER)],
    ]
    story.append(table(rows, [0.36, 0.15, 0.32, 0.17], font_size=8.1, col_aligns=["left", "center", "left", "center"], pad_v=3.0, leading=10.2))
    story.append(tcap("Table 4.3. Acceptance targets from the plan and their status on the frozen mock run. Live Gemini is blocked, not passed or failed; mock metrics do not substitute for Gemini quality."))
    story.append(
        callout(
            "How to read 'PASS' here",
            [
                para(
                    "PASS means the measured value meets the pre-registered target on the single frozen run with the "
                    "deterministic extractive mock, as computed by evaluation/evaluate.py and stored in "
                    "latest_frozen_mock.json (overall_pass_measured_gates: true). Gates that require a generative model "
                    "or human entailment judgement are not counted as passed: the run records answer correctness as an "
                    "automated must_include proxy and claim support as a verbatim quote check, and the harness marks both "
                    "as manual_review_required for non-mock providers. Section 8 gives per-question outcomes including the "
                    "three non-successes (F12, F16, F17).",
                    "BoxTextSmall",
                )
            ],
            bg=TEAL_PALE,
            border=BORDER,
            title_color=TEAL,
            pad=7,
        )
    )

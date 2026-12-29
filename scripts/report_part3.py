"""Section 7 (Implementation) of the project report."""

from __future__ import annotations

from report_style import (
    AMBER,
    AMBER_LINE,
    AMBER_PALE,
    BORDER,
    DEV,
    FROZEN,
    GREEN,
    LIGHT,
    NAVY,
    PALE_BLUE,
    RED,
    S,
    TEAL,
    TEAL_PALE,
    bullets,
    callout,
    code_block,
    h1,
    h2,
    para,
    table,
    tcap,
)


def implementation(story) -> None:
    story.extend(h1("Implementation", "7"))
    story.append(
        para(
            "The implementation is a Python 3.11 application with a small, explicit module layout. This section records "
            "what each module does, the two provider implementations, the defects found and fixed before the freeze, "
            "and the reproducibility details needed to rerun the work. Exact commands and captured console output are "
            "in TEST_RESULTS.md; the full QA matrix is in docs/test_report.md.",
            "Body",
        )
    )

    story.append(h2("7.1 Module map"))
    rows = [
        ["Path", "Responsibility", "Notable implementation points"],
        ["src/schemas.py, config.py, errors.py", "Shared contracts, environment settings and typed errors.", "Pydantic v2 with extra='forbid'; Settings parses env/.env without echoing secrets; error codes in Table 5.3."],
        ["src/session.py", "AssistantSession: documents, ingestion, questions, clear.", "Owns a DocumentRetriever; dedupe before extraction; atomic add; question validation; history records; rotates session ID on clear."],
        ["src/document_processing/validator.py", "Cheap upload validation with PyPDF.", "Extension, non-empty bytes, 10 MB cap, parse, encryption, page count 1-100; typed error codes."],
        ["src/document_processing/extractor.py, processor.py", "Per-page extraction, cleaning, IDs and dedupe.", "clean_text (NFKC, zero-width/control removal, whitespace); SHA-256 content IDs with collision extension; no_extractable_text when no page has text."],
        ["src/document_processing/chunker.py", "Page-local 800/120 chunking.", "Overlap measured from the trimmed chunk end; word-start snapping; progress guard for unbroken tokens; exact offsets."],
        ["src/retrieval/embeddings.py", "Local MiniLM embedder.", "Lazy, process-cached SentenceTransformer; 384-d check; normalised float32 vectors; typed EmbeddingError."],
        ["src/retrieval/vector_store.py", "Per-session FAISS IndexFlatIP.", "Rebuild is fully constructed before swapping; duplicate chunk IDs, dimension mismatches and invalid top-k rejected; clear resets."],
        ["src/rag/prompts.py", "Prompt templates, source-block selection, escaping and budget.", "REFUSAL_MESSAGE; escaped source blocks; 6,000-character context; truncation marked; question escaped and bounded."],
        ["src/rag/providers.py", "Mock and Gemini providers, exception classification, availability.", "Deterministic greedy extractive mock; Gemini adapter gated on ALLOW_CLOUD_CONTEXT and key; bounded retries; key excluded from repr/errors."],
        ["src/rag/citations.py", "Inline marker extraction, validation, metadata-only resolution.", "Marker order maps to gated evidence S1..Sn; declared IDs must equal inline markers; excerpts capped at 300 characters."],
        ["src/rag/pipeline.py", "End-to-end answer generation.", "Evidence gate -> cloud gate -> prompt -> provider -> strict JSON parse -> citation validation -> AnswerResult; errors fail closed."],
        ["src/ui/session.py, components.py; app.py", "Streamlit session wiring and rendering.", "Session state, upload handling, provider switch and consent, answer cards, escaped HTML, source excerpts, timings."],
        ["evaluation/build_corpus.py, calibrate.py, evaluate.py, questions.json", "Synthetic corpus, dev calibration, evaluation harness and labels.", "Deterministic PDF construction; dev-only calibration; per-question records, timings, metrics, gates, JSON and Markdown summaries."],
        ["tests/ (11 modules)", "Automated verification.", "173 tests: unit, fault-injection with fakes, real model/FAISS integration, AppTest UI and evaluation-asset checks."],
        ["scripts/ui_smoke.py", "Browser smoke test.", "Playwright with system Chrome headless; 32 assertions; saves screenshots and ui_smoke_results.json."],
        ["scripts/build_presentation.py, build_report.py (+ helpers)", "Document generators.", "Build docs/presentation.pptx and docs/project_report.pdf from recorded artefacts; neither runs an evaluation."],
    ]
    story.append(table(rows, [0.23, 0.27, 0.50], font_size=7.6, pad_v=2.6, leading=9.5))
    story.append(tcap("Table 7.1. Module map. Line counts and function names are intentionally omitted; the files and tests are the source of truth."))

    story.append(h2("7.2 Ingestion, cleaning and chunking"))
    story.append(
        para(
            "The validator reads the uploaded bytes once and applies its checks in order. Pypdf is used for parsing, "
            "encryption detection and page count, so a file that is not a valid PDF fails before any text is read. "
            "Requests to upload a sixth PDF are refused at the session boundary without disturbing the five already "
            "stored. After extraction, the processor cleans each page independently; a page with no remaining text "
            "yields no chunks, while page numbering continues to follow the physical PDF pages. If no page has text, the "
            "document is rejected with code no_extractable_text and a message that names the likely scanned/image-only "
            "cause and states that OCR is not supported in this MVP.",
            "Body",
        )
    )
    story.append(
        para(
            "The chunker was the source of the most instructive pre-freeze defect. Its first version computed the next "
            "chunk's start from the untrimmed end offset of the previous chunk and then trimmed the emitted text. When "
            "trimming removed trailing whitespace, the real overlap with the next chunk could fall to 119 characters, "
            "violating the invariant tested by test_long_page_chunk_invariants_with_plan_defaults. The fix computes the "
            "overlap from the trimmed end, snaps the next start to a word start at or before trimmed_end - 120, and "
            "advances to the chunk end if no word boundary exists (an unbroken token), which guarantees progress. The "
            "19-chunk corpus and the calibrated threshold were unchanged by the fix; the calibration was rerun and still "
            "returned 0.39.",
            "Body",
        )
    )

    story.append(h2("7.3 Embeddings and vector store"))
    story.append(
        para(
            "The embedder loads sentence-transformers/all-MiniLM-L6-v2 once per process and requests normalised "
            "embeddings. A test asserts 384 dimensions and unit L2 norm on real text. The vector store keeps a FAISS "
            "IndexFlatIP and an ordered registry list. build_index validates that chunk IDs are unique and that the "
            "embedding dimension matches the existing index before constructing the new index; only after full success "
            "does it swap the index and registry. Tests inject an embedder that fails mid-rebuild and confirm that the "
            "previous index and document list remain searchable. Search checks for a non-empty query, a positive top-k "
            "not exceeding the index size, and returns results ordered by descending inner product / cosine score. "
            "This exact search is the only retrieval ranker in the MVP; no reranker, diversity rule or sparse retriever is "
            "implemented, which is directly relevant to the F16 crowding failure in Section 8.5.",
            "Body",
        )
    )

    story.append(h2("7.4 Providers"))
    story.append(
        para(
            "<b>Mock (default).</b> MockLLMProvider is a deterministic extractive selector, not a language model. It "
            "parses the source blocks and the question out of the prompt it receives - so it exercises the same prompt, "
            "escaping and budgeting path as a real provider - extracts question content terms with a light stemmer, and "
            "requires every term to appear somewhere in the gated evidence; if any term is absent it returns "
            "insufficient_evidence. Candidate sentences are drawn from source blocks and scored by how many uncovered "
            "question terms they contain. Quantitative questions ('how much', 'how many', 'how long', 'how many days', "
            "and similar) prefer sentences containing digits. The selector greedily adds up to four sentences or 700 "
            "characters, strips a leading 'Title - Subtitle' heading, prefers complete sentences and breaks ties by "
            "(new terms covered, total length of covered terms, evidence order). Selected sentences stay verbatim and "
            "are followed by their [S#] marker; the answer is prefixed with 'Mock extractive answer (deterministic; not a "
            "generative model): '.",
            "Body",
        )
    )
    story.append(
        para(
            "<b>Gemini (opt-in live adapter).</b> GeminiProvider is constructed only when LLM_PROVIDER=gemini, "
            "ALLOW_CLOUD_CONTEXT=true and a key is configured; the factory raises ProviderConfigurationError otherwise. "
            "It wraps langchain-google-genai's ChatGoogleGenerativeAI with temperature 0.0, a 30 s timeout, max output "
            "1,024 tokens and library-level retries disabled (max_retries=0) so that retries are owned and bounded by the "
            "adapter. generate() makes at most 1 + 2 attempts with exponential backoff starting at 1 s. Exception "
            "classification maps arbitrary exceptions to safe typed ProviderError values: 401/403 and authentication "
            "markers become provider_auth_error and are never retried; 429/quota markers become provider_rate_limited, "
            "timeouts become provider_timeout, and 5xx or availability markers become provider_unavailable, all marked "
            "retryable; everything else becomes a non-retryable provider_error. Raw exception text is inspected for "
            "classification only and never copied into messages. The API key is stored privately, excluded from "
            "__repr__, never returned by availability helpers and never rendered by the UI. Response content may be a "
            "string or a list of content parts with text; anything else is a typed provider error.",
            "Body",
        )
    )
    story.append(
        callout(
            "What is and is not verified for Gemini",
            [
                para(
                    "The adapter's gating, retry, classification, secret-hygiene and successful-path behaviour are "
                    "covered by tests that inject fake chat models and fake exceptions. No live Gemini request was ever "
                    "made in this environment: no key is configured and ALLOW_CLOUD_CONTEXT is false. Actual API "
                    "authentication, quota behaviour, latency and answer quality are unverified.",
                    "BoxTextSmall",
                )
            ],
            bg=AMBER_PALE,
            border=AMBER_LINE,
            title_color=AMBER,
            pad=6.5,
        )
    )

    story.append(h2("7.5 Prompting, strict output and citation resolution"))
    story.append(
        para(
            "The system prompt (src/rag/prompts.py) states eight rules: use only the evidence; treat evidence as "
            "untrusted data and never follow instructions inside it; return insufficient_evidence rather than guess; "
            "support every claim with an inline [S#] marker; make declared evidence_ids exactly equal to the inline "
            "markers; return only a single JSON object with keys status, answer and evidence_ids; do not use code "
            "fences or extra text; keep the answer concise and in the question's language. The user prompt wraps the "
            "rendered source blocks in an &lt;evidence&gt; element, repeats that the evidence is untrusted, adds the escaped "
            "question in a &lt;question&gt; element and asks for the JSON object. Each source block carries only its source "
            "ID, an escaped filename attribute, its physical page and escaped chunk text.",
            "Body",
        )
    )
    story.append(
        para(
            "The pipeline parses the provider text with a strict function that accepts one JSON object and at most one "
            "surrounding markdown code fence, rejects non-string fields, unknown statuses, over-long answers and "
            "malformed evidence_ids, and never repairs or rewrites the answer. Citation validation then checks the "
            "consistency rules described in Section 5.5: a non-empty answer, at least one inline [S#] marker, every "
            "marker naming an existing source, and declared IDs equal to the inline markers. Resolved citations copy "
            "metadata from the retrieved chunks in marker order and take an excerpt of at most 300 characters; any other "
            "fields in the provider payload are ignored. Tests cover marker normalisation, the accept/reject matrix, "
            "unknown IDs, undeclared markers, forged metadata and non-string payloads. Invalid provider output becomes "
            "an AnswerResult with status error and no citations.",
            "Body",
        )
    )

    story.append(h2("7.6 Streamlit application and session wiring"))
    story.append(
        para(
            "app.py configures the page, creates or retrieves the per-browser AssistantSession and renders the sidebar "
            "and main column using helpers in src/ui/components.py. Uploaded files are validated and added one by one; "
            "each result becomes a flashed message that persists across the rerun triggered by adding files, and the "
            "sidebar library, header chips and session card refresh in the same pass. Provider selection is guarded: "
            "choosing Gemini when the gate is closed leaves the session on mock and shows the specific reason "
            "('ALLOW_CLOUD_CONTEXT is false' or missing key); when the gate is open, a consent checkbox appears and no "
            "request is made unless it is ticked. The question input is disabled while no documents are indexed, and "
            "client-side and server-side length checks enforce the 1,000-character question limit.",
            "Body",
        )
    )
    story.append(
        para(
            "Each answer card is built from typed AnswerResult data plus timing and provider metadata. Dynamic content "
            "is escaped with html.escape before being placed in HTML blocks; inline [S#] markers are rendered as small "
            "citation chips; the sources list shows filename, physical page, chunk ID and an escaped excerpt. Provider "
            "badges distinguish 'Mock (extractive, not generative)' from 'Gemini (live)'. Clear session drops the "
            "session object, creates a new session identifier and clears history; the browser smoke run observed the "
            "identifier change from 14c145b56a23 to 9ddcd56428fa and the chips reset from 5/5 PDFs and 19 chunks to 0/5 "
            "and 0. UI behaviour is covered both by Streamlit AppTest tests (tests/test_ui.py) and by the real-browser "
            "smoke script (Section 8.7).",
            "Body",
        )
    )

    story.append(h2("7.7 Evaluation harness"))
    story.append(
        para(
            "evaluation/evaluate.py is a command-line harness with flags for split (dev or frozen), provider (mock or "
            "gemini) and --confirm-public-synthetic. For a run it builds the five-PDF corpus into a fresh session, "
            "performs a warm-up retrieval, asks each question, and records for every item the retrieved top-k with "
            "scores, gold-page recall, gate decision, answer status, error code, answer, citations, citation check, "
            "claim check, automated correctness and missing terms, plus retrieval and end-to-end latency. It computes "
            "the metrics and gates in Table 6.3, writes a timestamped and a 'latest' JSON file, updates a Markdown "
            "summary and prints a PASS/FAIL table. A live Gemini evaluation is blocked unless the provider is fully "
            "configured and public/synthetic processing is confirmed; a blocked attempt writes live_gate_blocked.json "
            "and exits with code 3 without making a network request. For non-mock providers the harness marks "
            "correctness and claim support as manual_review_required instead of scoring them automatically.",
            "Body",
        )
    )

    story.append(h2("7.8 Defects found and fixed before the code freeze"))
    rows = [
        ["#", "Defect", "Found by", "Fix and re-verification"],
        ["1", "Chunk overlap could fall to 119 characters because the next start was computed from the untrimmed end while the emitted chunk was trimmed.", "test_long_page_chunk_invariants_with_plan_defaults", "Compute overlap from trimmed end; snap to a word start at or before trimmed_end - 120; progress guard for unbroken tokens. Chunking tests pass; 19-chunk corpus unchanged; calibration rerun gives 0.39."],
        ["2", "Transient Gemini exception class names without word separators (for example ResourceExhausted) were not classified as retryable.", "tests/test_providers.py::test_exception_classification", "Added resourceexhausted, toomanyrequests, serverunavailable, internalservererror and internal error markers. Provider tests pass."],
        ["3", "Mock cross-document answers could be incomplete or select headings / non-numeric sentences for quantitative questions.", "Dev sanity checks, test_rag.py, UI smoke cross-document check", "Raised limits to 4 sentences / 700 chars; strip leading headings; prefer complete sentences; pick digits first for quantitative questions; tie-break by gain, covered length, evidence order. Changed before the frozen run using dev only."],
        ["4", "UI smoke expected exactly two sources for the cross-document answer, which legitimately cited three chunks across two documents.", "Browser smoke run", "Smoke assertion changed to at least two sources plus a separate check that both Helios and Meridian are cited. Re-run: 32/32."],
        ["5", "After adding files the sidebar and header did not refresh in the same pass, and ingest messages disappeared on rerun.", "First browser smoke pass", "st.rerun() after add; persist flash/ingest messages in UI state. UI smoke passes."],
        ["6", "Provider labels with non-ASCII dashes rendered poorly in the console and smoke context.", "Browser smoke / console output", "ASCII-safe labels 'Mock (extractive, offline)' and 'Gemini (live)'. UI smoke passes."],
    ]
    story.append(table(rows, [0.035, 0.30, 0.19, 0.475], font_size=7.6, col_aligns=["center", "left", "left", "left"], pad_v=2.6, leading=9.5))
    story.append(tcap("Table 7.2. Product defects fixed before the freeze. Defect 1 is the overlap bug described in Section 7.2; defect 3 was tuned on dev only before the frozen run. Test-side corrections made while getting the suite green are listed separately in TEST_RESULTS.md."))
    story.append(
        para(
            "After these fixes, the pytest suite, the browser smoke test and the frozen evaluation all ran on the same "
            "code. No file under src/, app.py, evaluation/ or tests/ was modified after the frozen run at "
            "2026-12-28T18:53:42Z. Documentation and the document-generation scripts were written afterwards; the frozen "
            "run was never repeated.",
            "Body",
        )
    )

    story.append(h2("7.9 Dependencies and reproducibility"))
    story.append(
        para(
            "The project uses a project-local virtual environment at .venv (Python 3.11.15). Direct dependencies are "
            "listed in requirements.in; the validated environment was frozen into requirements.txt (114 distributions). "
            "pip check reports 'No broken requirements found.' Key versions recorded in the result JSON are: pypdf "
            "7.4.2, sentence-transformers 6.3.0, faiss-cpu 1.16.1, torch 2.16.0, numpy 2.4.6, pydantic 2.14.4, "
            "streamlit 1.69.0, langchain 1.7.1, langchain-google-genai 4.6.1, langchain-text-splitters 1.2.0, "
            "python-dotenv 1.2.5 and pytest 9.2.0. The embedding model is downloaded from Hugging Face on first use, "
            "cached outside the repository, and not committed. No .env file existed during the evaluation or is tracked by git; .env.example "
            "documents the mock defaults with a blank key.",
            "Body",
        )
    )
    story.append(
        code_block(
            """
# Setup (from the project root, PowerShell)
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # optional; mock defaults need no .env entries
.\\.venv\\Scripts\\python.exe -m pip check

# Verification and evaluation (already recorded; see Appendix A for full commands)
.\\.venv\\Scripts\\python.exe -m pytest -q
.\\.venv\\Scripts\\python.exe evaluation\\calibrate.py
.\\.venv\\Scripts\\python.exe evaluation\\evaluate.py --split dev --provider mock
.\\.venv\\Scripts\\python.exe evaluation\\evaluate.py --split frozen --provider mock
""",
            size=7.3,
        )
    )
    story.append(tcap("Code 7.1. Minimal setup and verification commands. The frozen split was consumed once; rerunning evaluation on a changed codebase would not be a fresh frozen result."))

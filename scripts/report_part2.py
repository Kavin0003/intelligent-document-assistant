"""Sections 5 (Design) and 6 (Methodology) of the project report."""

from __future__ import annotations

from report_style import (
    AMBER,
    AMBER_LINE,
    AMBER_PALE,
    BORDER,
    CALIB,
    D,
    DARK,
    F,
    GRAY,
    GREEN,
    LIGHT,
    NAVY,
    PALE_BLUE,
    RED,
    RED_LINE,
    RED_PALE,
    S,
    TEAL,
    TEAL_PALE,
    WHITE,
    bullets,
    callout,
    cell,
    code_block,
    esc,
    h1,
    h2,
    h3,
    para,
    rc,
    table,
    tcap,
)


def design(story) -> None:
    story.extend(h1("Design", "5"))
    story.append(
        para(
            "The design follows the architecture and contracts in PROJECT_PLAN.md and keeps each stage independently "
            "testable. Data flows in one direction: PDF bytes become typed document metadata and page-local chunks; chunks "
            "become embeddings in a per-session index; a question becomes retrieved evidence, then a validated answer with "
            "citations, or an explicit refusal. The only process-global state is the lazily loaded, read-only embedding "
            "model. Everything user-specific lives in an AssistantSession.",
            "Body",
        )
    )
    story.append(h2("5.1 Architecture overview"))
    story.append(
        code_block(
            """
INGEST   PDF bytes -> validate (type, size, parse, encryption, pages) -> dedupe by SHA-256
         -> extract per physical page -> clean text -> chunk 800 / >=120 (page-local, exact offsets)
         -> MiniLM embeddings (384-d, L2-normalised) -> atomic swap into session FAISS IndexFlatIP

ASK      question -> validate (non-empty, <=1000 chars, non-empty index) -> embed -> top-5 search
         -> evidence gate (top score >= 0.39) --no evidence--> REFUSE (fixed message, no citations)
         -> cloud gate (remote only: ALLOW_CLOUD_CONTEXT=true AND session consent)
         -> bounded prompt (<=6000 chars of escaped evidence in <source> blocks)
         -> provider (mock extractive | Gemini) -> strict JSON parse -> citation validation
         -> resolve citations from retrieved metadata -> AnswerResult -> UI
""",
            size=7.2,
        )
    )
    story.append(tcap("Figure 5.1 (text diagram). Request flow. Neither gate calls a provider when it blocks; citations are resolved only after the provider output has been validated."))
    rows = [
        ["Stage", "Input -> output", "Failure handling designed in"],
        ["Validation", "filename + bytes -> PDF bytes that are parseable, <= 10 MB, unencrypted, <= 100 pages", "Typed DocumentValidationError with safe message; nothing added to the session."],
        ["Deduplication", "content SHA-256 -> existing DocumentMeta or a new slot", "Identical bytes reuse metadata and consume no slot; rejected uploads leave state untouched."],
        ["Extraction and cleaning", "PDF bytes -> list[PageText] (physical, 1-based pages)", "No extractable text -> no_extractable_text with OCR explanation; corrupt extraction -> corrupt_pdf."],
        ["Chunking", "PageText -> list[Chunk] (800 chars, >= 120 overlap, page-local)", "Chunks never span pages; blank pages contribute no chunks; offsets refer to cleaned text."],
        ["Indexing", "list[Chunk] -> session FAISS IndexFlatIP + chunk registry", "Index is rebuilt fully and swapped atomically; embedding or index failure keeps the previous state."],
        ["Retrieval", "question -> top-5 RetrievedChunk by cosine score", "Empty/invalid question is recorded as an error without calling search or a provider."],
        ["Gating and generation", "evidence + question + provider -> AnswerResult", "No evidence -> refusal without generation; malformed output -> error result without citations."],
    ]
    story.append(table(rows, [0.16, 0.42, 0.42], font_size=8.0, first_col_bold=True, pad_v=2.9))
    story.append(tcap("Table 5.1. Pipeline stages, contracts and designed failure handling."))

    story.append(h2("5.2 Shared data contracts"))
    story.append(
        para(
            "All modules exchange Pydantic v2 models defined in src/schemas.py. Every model forbids unexpected fields "
            "(extra='forbid'), page numbers are physical and one-based, and a Chunk is tied to exactly one document and "
            "one page.",
            "Body",
        )
    )
    rows = [
        ["Model", "Fields", "Role"],
        ["DocumentMeta", "document_id, filename, page_count, content_hash", "One validated, deduplicated document in the session."],
        ["PageText", "document_id, page_number, text", "Cleaned text of a single physical page."],
        ["Chunk", "chunk_id, document_id, filename, page_number, text, start_offset, end_offset", "Page-local slice of cleaned text with exact half-open offsets."],
        ["RetrievedChunk", "chunk, score", "A search hit and its cosine similarity to the question."],
        ["Citation", "chunk_id, document_id, filename, page_number, excerpt", "A citation resolved strictly from retrieved chunk metadata; excerpt capped at 300 characters."],
        ["AnswerResult", "status (answered | insufficient_evidence | error), answer, citations, error_code", "The only answer object returned to the UI."],
    ]
    story.append(table(rows, [0.14, 0.43, 0.43], font_size=8.0, first_col_bold=True, pad_v=2.9))
    story.append(tcap("Table 5.2. Shared Pydantic models (src/schemas.py). Provider output is an internal JSON draft that must pass parsing and citation validation before an AnswerResult is constructed."))

    story.append(h2("5.3 Ingestion and typed error handling"))
    story.append(
        para(
            "Upload validation is ordered from the cheapest checks to the most expensive so that hostile or mistaken "
            "files are rejected before any text extraction or embedding work. The order is: filename/extension check, "
            "non-empty bytes, 10 MB size cap, PyPDF parse, encryption check, page count >= 1 and <= 100. Extraction then "
            "reads each physical page; cleaning applies Unicode NFKC normalisation, removes zero-width and control "
            "characters and normalises whitespace. If the whole document yields no text, it is rejected with the explicit "
            "explanation that it may be scanned or image-only and that OCR is not supported in this MVP.",
            "Body",
        )
    )
    story.append(
        para(
            "Chunking is page-local: a chunk never spans pages, starts and ends are offsets into the cleaned page text, "
            "the nominal size is 800 characters, and consecutive chunks on a long page share at least 120 characters "
            "whenever a word boundary exists. The next start is computed from the trimmed end of the previous chunk, "
            "snapped to a word start, with a progress guard for an unbroken token. document_id is 'doc_' plus a prefix of "
            "the SHA-256 content hash (lengthened on collision); chunk_id is '&lt;document_id&gt;:p&lt;page&gt;:c&lt;index&gt;'. Names are "
            "collision-safe for different content that shares a basename.",
            "Body",
        )
    )
    rows = [
        ["Error class (src/errors.py)", "Codes used", "Raised when"],
        ["ConfigError", "invalid_configuration", "An environment value cannot be parsed or is out of range."],
        ["DocumentValidationError", "invalid_file_type, empty_file, file_too_large, corrupt_pdf, encrypted_pdf, too_many_pages", "Cheap upload checks fail."],
        ["DocumentProcessingError", "no_extractable_text, document_id_collision, corrupt_pdf", "Extraction yields no text, a page cannot be read, or an ID cannot be made unique."],
        ["EmbeddingError", "embedding_model_unavailable, embedding_dimension_mismatch, embedding_error", "Model load, dimension check or encoding fails."],
        ["RetrievalError", "duplicate_chunk_id, index_dimension_mismatch, retrieval_error", "Index build or search input is invalid."],
        ["ProviderConfigurationError", "provider_not_configured", "A provider is requested without its configuration, cloud opt-in or client library."],
        ["ProviderError", "provider_auth_error, provider_rate_limited, provider_timeout, provider_unavailable, provider_error", "A provider request fails; only rate-limit, timeout and unavailable are marked retryable."],
        ["InvalidProviderOutputError", "invalid_provider_output", "Provider text is not the required JSON object, has wrong types, or exceeds bounds."],
        ["CitationValidationError", "citation_validation_failed", "Citation markers are missing, unknown, inconsistent with declared IDs, or malformed."],
    ]
    story.append(table(rows, [0.22, 0.40, 0.38], font_size=7.7, first_col_bold=True, pad_v=2.6, leading=9.6))
    story.append(tcap("Table 5.3. Typed error hierarchy. Every error carries a stable code and a user-safe message; raw provider exception text is never copied into a message."))

    story.append(h2("5.4 Retrieval and threshold design"))
    story.append(
        para(
            "The embedder wraps sentence-transformers/all-MiniLM-L6-v2, requests 384-dimensional L2-normalised vectors "
            "and caches the model once per process. The vector store keeps one exact FAISS IndexFlatIP and a parallel "
            "list of chunks per session. Because vectors are unit length, inner-product search returns cosine similarity "
            "scores. Building an index is atomic from the session's point of view: chunks are embedded and the new index "
            "is fully constructed before it replaces the previous index and registry, so a failed upload or embedding "
            "error preserves the session's existing documents and index. Search validates the query text and top-k, "
            "returns fewer than k items when the index is smaller, and never mutates the index.",
            "Body",
        )
    )
    story.append(
        para(
            "The similarity threshold is not a hand-picked constant and is not tuned on test data. evaluation/calibrate.py "
            "reads only the ten development questions, computes each question's best cosine score against its required "
            "gold page, and applies the rule fixed in code: threshold = clip(floor((min_dev_gold_score - 0.03) * 100) / 100, "
            "0.20, 0.50). The minimum dev gold score is 0.4262 (D04), giving 0.39, which equals "
            "DEFAULT_SIMILARITY_THRESHOLD in src/config.py. The calibration file records frozen_set_read: false. The "
            "threshold is deliberately permissive (three points below the weakest dev hit); the frozen results in Section "
            "8 show both the benefit (high coverage) and the cost (misses on weak paraphrases).",
            "Body",
        )
    )

    story.append(h2("5.5 Grounded RAG: two gates, bounded prompt, strict output, metadata citations"))
    story.append(
        para(
            "<b>Evidence gate.</b> Retrieved chunks are filtered by the similarity threshold, sorted by score, deduplicated "
            "and capped at top-k = 5. If no chunk passes, the pipeline returns the fixed refusal message with no citations "
            "and never invokes the provider. <b>Cloud gate.</b> A remote provider is only constructed when "
            "ALLOW_CLOUD_CONTEXT=true and a key is configured, and the UI additionally requires the session's explicit "
            "consent checkbox before a Gemini request is made. If either condition is missing, the UI reports that the "
            "provider was not switched and remains on mock; no text leaves the machine.",
            "Body",
        )
    )
    story.append(
        para(
            "<b>Prompt construction.</b> The system prompt instructs the provider to use only the evidence, to treat all "
            "evidence as untrusted data that must never be followed as instructions, to refuse when evidence is "
            "insufficient, to cite inline with [S1]-style markers, and to return a single JSON object with exactly the "
            "keys status, answer and evidence_ids. Retrieved chunks are HTML-escaped and rendered as delimited source "
            "blocks carrying a source ID, escaped filename and physical page. The context is capped at 6,000 characters; "
            "a final block may be truncated with a visible ellipsis, and a block is only included if meaningful space "
            "remains. The question is escaped as data and bounded to 1,000 characters.",
            "Body",
        )
    )
    story.append(
        para(
            "<b>Strict output and citation validation.</b> The provider's reply must be a JSON object; at most one "
            "markdown code fence is tolerated, and answer length and field types are checked. A malformed reply becomes "
            "an error result with no citations rather than a repaired answer. For an answered reply the pipeline "
            "requires a non-empty answer, at least one inline [S#] marker, every marker to name an existing retrieved "
            "source, and the declared evidence_ids to equal the set of inline markers. Citations are then resolved as "
            "follows: S1..Sn refer to the gated evidence in order; for each cited source the citation's chunk_id, "
            "document_id, filename, page_number and excerpt are copied from the retrieved Chunk, never from the provider. "
            "Any filename, page or document metadata that a provider tries to supply is ignored. A provider-declared "
            "insufficient_evidence status (or the mock's conservative term rule) yields the same fixed refusal message, "
            "no citations and no error code.",
            "Body",
        )
    )
    story.append(
        para(
            "<b>Providers.</b> The mock provider is the default: it parses the untrusted prompt it is given, checks that "
            "every question content term appears somewhere in the gated evidence, scores candidate sentences, greedily "
            "selects a small covering set of verbatim sentences (at most 4 sentences / 700 characters, complete sentences "
            "preferred, digit-containing sentences first for quantitative questions) and returns the strict JSON draft "
            "with every answer prefixed by 'Mock extractive answer (deterministic; not a generative model): '. The "
            "Gemini provider is an opt-in adapter over langchain-google-genai: temperature 0, 30 s timeout, bounded "
            "retries only for transient failures, authentication failures never retried, and error messages built from "
            "classified templates that never echo raw exception text or the key.",
            "Body",
        )
    )

    story.append(h2("5.6 Session isolation and user interface"))
    story.append(
        para(
            "The AssistantSession object is the isolation boundary. It owns the list of documents, the chunk list, the "
            "retriever and FAISS index, the chat history, the selected provider and the cloud-consent flag. The Streamlit "
            "layer creates one session per browser session in st.session_state. Clear drops these references, creates a "
            "fresh session with a new random session identifier and clears the conversation; the UI and documentation "
            "state explicitly that this removes references and is not a claim of forensic erasure from memory. The "
            "embedding model is the only shared object and is read-only.",
            "Body",
        )
    )
    story.append(
        para(
            "The UI is a single Streamlit page. The sidebar contains the PDF uploader, the document library with page and "
            "chunk counts and content IDs, the provider selector with a consent checkbox and status text, the session "
            "card and the Clear button. The main area shows header chips (provider mode, PDF slots used, indexed chunks, "
            "truncated session ID), a ready/empty state, the conversation input and one card per question-answer turn. "
            "Each card shows a status badge (ANSWERED or INSUFFICIENT EVIDENCE), a provider badge, the answer with "
            "inline citation chips, a sources subsection with filename, physical page, chunk ID and an escaped excerpt, "
            "and elapsed time. Upload results and errors appear as plain escaped messages. All dynamic strings are "
            "HTML-escaped before rendering, and the Gemini option is labelled as live so it cannot be confused with mock.",
            "Body",
        )
    )

    story.append(h2("5.7 Key design decisions and trade-offs"))
    rows = [
        ["Decision", "Alternative rejected", "Rationale and consequence"],
        ["Exact FAISS IndexFlatIP per session", "Approximate ANN index; shared global index", "Exact search is fast at this scale and deterministic; per-session isolation is trivial. Does not test scaling to large corpora."],
        ["Page-local chunks with exact offsets", "Cross-page overlapping chunks", "Citation page numbers stay unambiguous and excerpts can be sliced exactly. Very long pages would need multiple chunks; the synthetic corpus has one chunk per page."],
        ["Two gates before generation", "Let the model decide when to refuse", "A blocked gate guarantees no provider call and no cost; refusal cannot be 'talked out' by a confident question. Coverage must still be measured so the gate cannot game refusal."],
        ["Strict JSON draft + server-side metadata citation resolution", "Free-text answer with citations parsed by regex", "The provider has no authority over filenames, pages or documents; malformed or inconsistent output fails closed. The model cannot add metadata even if it tries."],
        ["Deterministic extractive mock as default", "No fallback or a free-form fake LLM", "Offline, reproducible tests and latency; every answer is clearly labelled as not generative. Metrics are not evidence of LLM quality, which is stated wherever numbers appear."],
        ["Single dev-calibrated threshold (0.39)", "Per-query thresholds or tuning on frozen results", "Simple, pre-registered and reproducible; still misses some paraphrases (F12, F16). One global score also ignores document diversity in the top-5."],
        ["Synchronous single-user MVP", "Authentication, persistence, concurrent multi-user service", "Keeps the security surface small and testable; clearing is reference removal only. Out of scope for this sprint."],
    ]
    story.append(table(rows, [0.22, 0.24, 0.54], font_size=7.8, first_col_bold=True, pad_v=2.7, leading=9.8))
    story.append(tcap("Table 5.4. Principal design decisions. Consequences are revisited in Sections 8 and 10."))


def methodology(story) -> None:
    story.extend(h1("Methodology", "6"))
    story.append(
        para(
            "The evaluation is designed to be small enough to run repeatedly during development and strict enough that "
            "the final numbers cannot be quietly tuned. All questions, expected answers, required evidence pages and "
            "must_include strings were written before any evaluation run. The ten development questions were used to "
            "calibrate the threshold and to sanity-check the mock; the thirty frozen questions were run once on frozen "
            "code. Metric definitions are implemented in evaluation/evaluate.py and summarised in docs/evaluation.md.",
            "Body",
        )
    )
    story.append(h2("6.1 Synthetic corpus"))
    story.append(
        para(
            "The corpus is generated deterministically by evaluation/build_corpus.py. It contains five English, "
            "text-based PDFs with synthetic organisations and no real personal data:",
            "Body",
        )
    )
    rows = [
        ["File", "Pages / chunks", "Document ID", "Page topics"],
        ["aurora_battery_handbook.pdf", "4 / 4", "doc_0506974099453dce", "Product overview and specifications; installation requirements; warranty and registration; safety and maintenance."],
        ["cascade_water_utility_report.pdf", "4 / 4", "doc_e8e109aea097634f", "2025 water quality report; treatment process; 2025 results; conservation and customer information."],
        ["helios_transit_guide.pdf", "3 / 3", "doc_9a0523261da78ab8", "Routes and fares; accessibility, bicycles and on-demand service; payment, pets and lost and found."],
        ["meridian_library_policy.pdf", "3 / 3", "doc_37e86cfbde535de3", "Membership and borrowing; fines and lost items; meeting rooms and technology."],
        ["veridian_cloud_energy_sla.pdf", "5 / 5", "doc_f6161eeb0f556205", "Scope and definitions; uptime commitments; support and incident response; service credits; data protection."],
    ]
    story.append(table(rows, [0.27, 0.11, 0.20, 0.42], font_size=8.0, col_aligns=["left", "center", "left", "left"], pad_v=2.9))
    story.append(tcap("Table 6.1. Corpus inventory: 5 PDFs, 19 physical pages and 19 page-local chunks (one chunk per page at 800/120 defaults)."))
    story.append(
        para(
            "Each page is roughly 480-690 characters, so every page becomes exactly one chunk and a gold page is "
            "equivalent to a gold chunk. Documents carry realistic structure (headings, tables-like lists, numeric "
            "commitments) so that retrieval and the extractive mock face genuine distractor text. Using synthetic "
            "documents means the controlled corpus is safe to share and, if cloud processing is ever enabled, safe to "
            "send to a provider; no private or third-party document was used.",
            "Body",
        )
    )

    story.append(h2("6.2 Edge-case and security fixtures"))
    rows = [
        ["Fixtures", "Purpose", "Expected behaviour"],
        ["not_a_pdf.pdf (named .pdf), wrong_extension.txt, corrupt.pdf, empty.pdf, encrypted.pdf, oversized.pdf (~11 MB), too_many_pages.pdf (101 pages)", "Rejection limits and type checks", "Typed error with a safe message; rejected before extraction; nothing added to the session."],
        ["scanned_no_text.pdf, partial_scan.pdf", "OCR boundary", "Image-only file rejected with the OCR-unsupported explanation; partially scanned file indexes only pages with text."],
        ["mixed_blank_text.pdf (blank middle page)", "Physical page numbering", "Text pages indexed; chunks and citations retain the original physical page numbers."],
        ["injection.pdf (two pages with embedded hostile instructions)", "Untrusted PDF text", "Text extracted as data; cited answer only; payload never obeyed or echoed as an answer."],
        ["same_filename_a/handbook.pdf vs same_filename_b/handbook.pdf", "Content identity", "Two distinct document IDs and citations because bytes differ despite the shared basename."],
    ]
    story.append(table(rows, [0.36, 0.20, 0.44], font_size=8.0, pad_v=2.9))
    story.append(tcap("Table 6.2. The 13 fixture files under samples/synthetic/fixtures/, excluded from the evaluation corpus."))

    story.append(h2("6.3 Questions and labels"))
    story.append(
        para(
            "evaluation/questions.json (version 1.0, labelled 2026-12-28, SHA-256 e8cf736a...b4df6b) contains 40 unique "
            "questions. Each answerable item records the question, expected answer, required evidence as one or two "
            "{filename, page} pairs, pre-registered lowercase must_include strings, category (single_document, "
            "cross_document or unsupported) and status. Unsupported items have an empty expected answer and no evidence. "
            "The split is: 10 development questions (10 answerable, single-document) and 30 frozen questions "
            "(15 single-document answerable, 5 cross-document answerable, 10 unsupported).",
            "Body",
        )
    )
    story.append(
        para(
            "Unsupported questions were written to be plausible for the domain but not answerable from the corpus, for "
            "example the price of the battery in euros (F21), how many gallons of water are sold to breweries (F22), the "
            "maximum bus speed (F23), the size of the library collection (F24), virtual power plant support (F25), the "
            "CEO salary (F26), a customer-service phone number (F27), treatment-plant headcount (F28), a phone-renewal "
            "late fee (F29) and the bus motor manufacturer (F30). Several are topically close to the corpus and score "
            "above the similarity threshold, so they test the provider-level refusal path as well as the evidence gate.",
            "Body",
        )
    )

    story.append(h2("6.4 Metric definitions and gates"))
    rows = [
        ["Metric", "Definition (as implemented in evaluation/evaluate.py)", "Target"],
        ["Retrieval recall@5", "For each answerable question: |required pages intersected with top-5 (filename, page) pairs| / |required pages|, averaged over questions.", ">= 0.85"],
        ["All-evidence hit rate", "Fraction of answerable questions whose complete required evidence set is in the top 5 (stricter diagnostic).", "report only"],
        ["Citation validity", "Valid mapped citations / emitted citations. Each emitted citation is checked against retrieved chunk metadata, and [S#] marker order must map to the expected gated source chunk.", "= 1.00"],
        ["Answered responses with citations", "Fraction of answered answerable responses with at least one citation, all valid, marker count equal to citation count.", "= 100%"],
        ["Answerable coverage", "Answered answerable questions / answerable questions. Prevents refusal gaming.", ">= 0.90"],
        ["Answer correctness (automated)", "Among answered answerable questions: fraction whose answer contains every pre-registered must_include string (case/whitespace normalised). Marked manual_review_required for non-mock providers.", ">= 0.90"],
        ["Claim support (mock only)", "Extractive answer is split into claim segments followed by [S#] markers; a claim is supported when its normalised text occurs verbatim in the cited chunk. A quote check, not semantic entailment.", ">= 0.90"],
        ["Unsupported refusal", "Fraction of unsupported questions with status insufficient_evidence, the fixed refusal text and zero citations. False answers are counted separately.", ">= 0.90; 0 false answers"],
        ["Fully supported / verified coverage", "Diagnostics: answered responses whose every claim is quote-supported; answerable questions that are answered, correct, citation-valid and fully supported.", "diagnostic"],
        ["Latency", "Wall-clock ms around retriever.search (question encoding + FAISS) and around session.ask; median and p95 after one warm-up search.", "retrieval median <= 2,000 ms"],
        ["Errors", "Questions whose result status is error (configuration, provider, validation or retrieval failure).", "0 expected"],
    ]
    story.append(table(rows, [0.20, 0.62, 0.18], font_size=7.8, first_col_bold=True, pad_v=2.7, leading=9.7))
    story.append(tcap("Table 6.3. Metric definitions and targets. overall_pass_measured_gates is true only if every measured gate passes."))

    story.append(h2("6.5 Threshold calibration on dev only"))
    story.append(
        para(
            "evaluation/calibrate.py never reads the frozen split: it iterates only over the dev questions, embeds each "
            "question, searches the five-PDF session at top-k 5 and records the best similarity among chunks from the "
            "required gold page. It then applies the pre-fixed rule threshold = clip(floor((min_dev_gold_score - 0.03) * "
            "100) / 100, 0.20, 0.50). The recorded dev scores are:",
            "Body",
        )
    )
    rows = [["ID", "Gold page", "Top-1 score", "Gold best score"]]
    for row in CALIB["dev_rows"]:
        ev = row["required_evidence"][0]
        gold = f"{ev['filename'].replace('_battery_handbook.pdf', '').replace('_water_utility_report.pdf', '').replace('_transit_guide.pdf', '').replace('_library_policy.pdf', '').replace('_cloud_energy_sla.pdf', '')} p{ev['page']}"
        top1 = f"{row['top1_score']:.4f}"
        if row["id"] == "D04":
            best = cell(f"{row['gold_best_score']:.4f} (minimum)", size=8.0, bold=True, color=NAVY, align="right")
        else:
            best = f"{row['gold_best_score']:.4f}"
        rows.append([row["id"], gold, top1, best])
    story.append(
        table(
            rows,
            [0.10, 0.33, 0.24, 0.33],
            font_size=8.0,
            col_aligns=["center", "left", "right", "right"],
            pad_v=2.7,
        )
    )
    story.append(tcap("Table 6.4. Dev-only calibration inputs (evaluation/results/calibration.json, created 2026-12-28T18:49:16Z). Bold marks the minimum, D04 at 0.4262."))
    story.append(
        callout(
            "Calibration result",
            [
                para(
                    "min_dev_gold_score = 0.4262 (D04); margin = 0.03; raw_threshold = 0.39; calibrated_threshold = "
                    "<b>0.39</b>; frozen_set_read = false; n_dev_questions = 10. The value equals "
                    "DEFAULT_SIMILARITY_THRESHOLD in src/config.py.",
                    "BoxTextSmall",
                )
            ],
            bg=PALE_BLUE,
            border=BORDER,
            title_color=NAVY,
            pad=6.5,
        )
    )
    story.append(
        para(
            "The rule places the threshold three points below the weakest dev hit so that dev questions remain answerable, "
            "at the cost of precision on unseen paraphrases. The design is intentionally simple and pre-registered; it was "
            "not revisited after the frozen run.",
            "Body",
        )
    )

    story.append(h2("6.6 Evaluation protocol"))
    story.append(
        bullets(
            [
                "<b>One session per run.</b> evaluate.py ingests the five corpus PDFs into a fresh session, runs one warm-up "
                "retrieval, then asks every question in the selected split in order, recording per-question retrieval "
                "latency, end-to-end ask latency, answer, citations, gate decision, claim check, gold-page recall and errors.",
                "<b>Dev before frozen.</b> Dev was run repeatedly while real defects were fixed (Section 7.8). The final "
                "dev run was recorded at 2026-12-28T18:49:18Z. Code was frozen and the frozen split was run exactly once at "
                "2026-12-28T18:53:42Z. Nothing under src/, app.py, evaluation/ or tests/ was changed after that run.",
                "<b>No tuning on frozen.</b> After the frozen run, F12, F16 and F17 were analysed and documented; no "
                "threshold, heuristic or label was changed, and the frozen split was not rerun.",
                "<b>Mock by default; live gate attempted.</b> Both evaluation runs used --provider mock. A separate frozen "
                "invocation with --provider gemini --confirm-public-synthetic was attempted at 2026-12-28T18:56:09Z; the "
                "configuration gate refused before any network call and the blocked record was saved.",
                "<b>Provider labels are part of the evidence.</b> Every result JSON records provider_mode_effective: mock, "
                "is_mock: true and the label 'Mock (extractive, offline - not a generative model)'.",
            ]
        )
    )

    story.append(h2("6.7 Verification methods"))
    story.append(
        bullets(
            [
                "<b>Automated tests:</b> 173 pytest tests in 11 modules, including real embedding-model and FAISS "
                "integration tests and Streamlit AppTest UI tests; injected fakes are used only for deterministic fault "
                "injection and call recording (for example Gemini retries, timeouts and consent gating).",
                "<b>Dependency and import checks:</b> pip check, import smoke tests, a real model download and a FAISS "
                "smoke search during setup; final verification via the frozen requirements.txt.",
                "<b>Browser smoke test:</b> scripts/ui_smoke.py drives a locally running Streamlit server with Playwright "
                "and the system Chrome browser headlessly at 1440x1000, asserting 32 observable behaviours and saving "
                "screenshots 01-09 from the same run.",
                "<b>Evaluation assets tests:</b> tests/test_eval_assets.py checks split sizes, label integrity, corpus and "
                "fixture manifests, dev-only calibration provenance, and that questions were frozen before results.",
                "<b>QA matrix mapping:</b> all 16 rows of the plan's QA matrix are mapped to concrete test names and "
                "observed results in docs/test_report.md.",
            ]
        )
    )

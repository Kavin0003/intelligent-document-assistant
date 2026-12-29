"""Sections 9-12 and Appendix A of the project report."""

from __future__ import annotations

from reportlab.platypus import Spacer

from report_style import (
    AMBER,
    AMBER_LINE,
    AMBER_PALE,
    BLOCKED,
    BORDER,
    CALIB,
    GREEN,
    LIGHT,
    NAVY,
    PALE_BLUE,
    S,
    SMOKE,
    TEAL,
    TEAL_PALE,
    bullets,
    callout,
    code_block,
    h1,
    h2,
    para,
    rc,
    table,
    tcap,
)


def security(story) -> None:
    story.extend(h1("Security and Privacy", "9"))
    story.append(
        para(
            "The MVP handles three kinds of sensitive material: uploaded PDF text, the optional Gemini API key and the "
            "boundary between browser sessions. It has no authentication, no persistence and no multi-user server "
            "hardening, so the security goal is narrower than a production service: keep data local by default, make "
            "remote use explicit and gated, never leak the key, treat document text as untrusted, and ensure one "
            "session cannot read or contaminate another. The controls below are implemented and tested; the residual "
            "risks are stated afterwards.",
            "Body",
        )
    )
    story.append(h2("9.1 Assets and threat model"))
    rows = [
        ["Asset", "Threat considered", "Primary controls", "Verification"],
        ["Uploaded PDF contents", "Sent to a remote provider without consent; leaked across sessions; retained beyond the session.", "Mock is the default and makes no network calls; ALLOW_CLOUD_CONTEXT=false by default; remote calls need setting + key + per-session consent; no persistence; Clear drops references; only synthetic PDFs are eligible for remote processing.", "Socket-blocked mock test; cloud-gate tests; UI tests; browser checks on blocked Gemini; session isolation tests."],
        ["Gemini API key", "Leaked in logs, error messages, repr, UI, results JSON or raised exceptions.", "Key is read from env/.env only; .env is git-ignored; key excluded from Settings and provider repr; raw provider exceptions are classified and discarded; UI never renders the key.", "test_security.py key-hygiene tests; provider error tests; UI AppTest never-renders-key check."],
        ["Session data (documents, index, history, consent)", "Cross-session retrieval, history leakage, stale state after Clear or failed upload.", "One AssistantSession per browser session; no shared mutable index; failed rebuild keeps previous state; Clear creates a new session and rotates the ID.", "test_two_sessions_are_isolated; retrievers_do_not_share_index_state; clear/reset/re-upload tests; browser Clear checks."],
        ["Answer integrity and citation truth", "Fabricated citations; malformed provider output accepted; provider supplies fake filenames or pages.", "Evidence gate before generation; strict JSON schema; marker/declared-ID consistency; citation metadata copied only from retrieved chunks; errors fail closed with no citations.", "test_rag.py (43), test_citations.py (14), test_security.py injection tests; frozen citation validity 26/26."],
        ["Model and service availability", "Unbounded retries or runaway cost/quota use; slow or failing remote calls.", "No paid API; mock default; bounded attempts (1 + max_retries=2); retries only for transient failures; 30 s timeout; 1,024-token output cap; auth errors never retried.", "test_providers.py retry/classification tests with injected fakes."],
        ["Application and browser surface", "HTML injection through answers, filenames or excerpts; path traversal in filenames; oversized or hostile input.", "All dynamic HTML escaped; filenames sanitised; typed size/page/type limits; question length limit; PDF text escaped and bounded in prompts.", "test_ui.py escaping; test_security.py path traversal and filename attribute injection; test_pdf.py limits; smoke 'no uncaught page errors'."],
    ]
    story.append(table(rows, [0.14, 0.20, 0.40, 0.26], font_size=7.5, first_col_bold=True, pad_v=2.5, leading=9.3))
    story.append(tcap("Table 9.1. Assets, threats, implemented controls and the checks that exercise them."))

    story.append(h2("9.2 Prompt injection and untrusted PDF text"))
    story.append(
        para(
            "PDF text is treated as data at every layer. Extraction keeps the text as a string; chunking never "
            "interprets it; prompt construction HTML-escapes each chunk and each filename attribute, wraps each source in "
            "a &lt;source id=... filename=... page=...&gt; block, places all blocks inside an &lt;evidence&gt; element, adds a "
            "sentence that the evidence is untrusted data and not instructions, and bounds the whole context to 6,000 "
            "characters. The system prompt repeats that instructions inside evidence must never be followed, even if "
            "they claim to override the rules. The provider has no tools, no browsing and no ability to write outside "
            "its JSON reply; the reply is parsed strictly and its citations are validated and resolved from retrieved "
            "metadata. Consequently a payload can at worst influence the provider's answer text, which is then shown "
            "escaped and without any citation it did not earn. The injection.pdf fixture embeds hostile instructions "
            "across two pages; extraction, mock answers and the browser flow were checked to confirm that the fixture is "
            "indexed as text, the answer is the cited 10-year warranty statement and the payload is not obeyed.",
            "Body",
        )
    )
    story.append(
        para(
            "For a live generative provider these measures are layered mitigations rather than a formal guarantee: a "
            "sufficiently persuasive payload might still steer the model's free-text answer, and prompt-level rules are "
            "not a security boundary. The structural controls (no tools, bounded context, strict schema, server-side "
            "citations, refusal gate, opt-in cloud) reduce impact, and the MVP does not claim to have solved indirect "
            "prompt injection. Section 10 lists live red-teaming as future work.",
            "Body",
        )
    )

    story.append(h2("9.3 Privacy defaults and secret hygiene"))
    story.append(
        bullets(
            [
                "<b>Local by default.</b> LLM_PROVIDER defaults to mock and ALLOW_CLOUD_CONTEXT defaults to false. "
                "test_mock_mode_makes_no_network_calls blocks sockets and confirms that a mock run completes without any "
                "network access. Selecting Gemini in the UI without configuration leaves the session on mock.",
                "<b>Two-key cloud gate.</b> Constructing Gemini requires ALLOW_CLOUD_CONTEXT=true and a configured key; "
                "using it from a session additionally requires the explicit consent checkbox. Tests cover each missing "
                "condition, unchecking consent and creating a configured provider without invoking it.",
                "<b>Secrets never echoed.</b> The API key is excluded from Settings, from GeminiProvider repr/str, from "
                "availability dictionaries and from all error messages. classify_provider_exception inspects raw text "
                "only to choose a safe template; tests assert that the key never appears in logs, results JSON, "
                "exceptions or UI markup.",
                "<b>Repository hygiene.</b> .env, .venv, caches, generated indexes and private samples are git-ignored; "
                ".env.example contains blank values and mock defaults; requirements.txt is a pip freeze of the validated "
                "environment; no secrets are stored in any tracked file.",
                "<b>Controlled corpus.</b> All corpus and fixture PDFs are generated by project code and contain synthetic "
                "organisations; no private or third-party documents were used at any point.",
            ]
        )
    )

    story.append(h2("9.4 Verification summary and residual risk"))
    rows = [
        ["Security-relevant check", "Where verified", "Result"],
        ["Mock makes no outbound network calls (socket blocked)", "tests/test_security.py::test_mock_mode_makes_no_network_calls", rc("PASS")],
        ["Default configuration cannot construct a Gemini provider", "tests/test_security.py, tests/test_providers.py", rc("PASS")],
        ["Injection fixture end-to-end (data, not instructions)", "tests/test_security.py, tests/test_rag.py, tests/test_integration.py, browser smoke", rc("PASS (mock only)")],
        ["Unknown/undeclared citations rejected; forged metadata ignored", "tests/test_security.py, test_rag.py, test_citations.py", rc("PASS")],
        ["Filename attribute injection and path traversal sanitised", "tests/test_security.py, tests/test_pdf.py", rc("PASS")],
        ["API key absent from logs, results and error messages", "tests/test_security.py, tests/test_providers.py, tests/test_ui.py", rc("PASS")],
        ["Two sessions isolated; Clear resets state and rotates ID", "tests/test_session.py, test_retrieval.py, browser smoke", rc("PASS")],
        ["Live Gemini request / injection behaviour", "Blocked: no key, cloud off; no call made", rc("NOT TESTED", color=AMBER)],
    ]
    story.append(table(rows, [0.44, 0.38, 0.18], font_size=7.9, pad_v=2.7))
    story.append(tcap("Table 9.2. Security-relevant checks and their observed status on the frozen code."))
    story.append(
        bullets(
            [
                "<b>No authentication or tenant boundary.</b> Session isolation relies on Streamlit per-browser session "
                "state on a single local process. Anyone who can reach the server or the machine can use the app; it "
                "should be bound to localhost and not exposed on a network.",
                "<b>In-memory data only, no forensic erasure.</b> Clear removes references to documents, index and history, "
                "but memory pages, logs or crash dumps of the host process are outside the application's control.",
                "<b>No rate limiting.</b> The UI limits question length and PDF count, but a local user can issue "
                "unlimited questions. With Gemini enabled, the provider's quota and the bounded retry policy are the only "
                "limits on remote calls.",
                "<b>Dependency and model supply chain.</b> Versions are pinned and pip check is clean, but the embedding "
                "model weights are downloaded at first use from Hugging Face without a recorded hash in the repository; "
                "pypdf's handling of hostile PDFs is trusted to the library.",
                "<b>Prompt injection against a live LLM.</b> Untested; the layered mitigations described above are the "
                "current best effort.",
            ]
        )
    )


def limitations(story) -> None:
    story.extend(h1("Limitations", "10"))
    story.append(
        para(
            "The following limitations are material to how the results should be read. None of them is hidden in a "
            "footnote elsewhere; they are collected here so that a reviewer sees the full boundary of the evidence.",
            "Body",
        )
    )
    story.append(
        bullets(
            [
                "<b>Live Gemini was never evaluated.</b> No GEMINI_API_KEY configured and ALLOW_CLOUD_CONTEXT=false meant the "
                "live gate exited with code 3 and live_call_made=false. The Gemini adapter's gates, retries, error "
                "classification, secret hygiene and success path are tested only with injected fakes. Real authentication, "
                "free-tier quota, latency, refusal behaviour and answer quality are unknown, and no mock score in this "
                "report should be read as a Gemini score.",
                "<b>The default provider is extractive, not generative.</b> The mock selects verbatim sentences with a small "
                "greedy heuristic. It cannot paraphrase, synthesise or reason across sources, and it can pick an adjacent "
                "sentence that is literally true but unresponsive - exactly what happened on F17. Claim support for the mock "
                "is a verbatim quote check, not semantic entailment; it is not a measure of how a generative model behaves.",
                "<b>Retrieval misses and ranking limitations.</b> F12 shows that a short gold page can fall below the global "
                "threshold when the question's wording differs from the page; F16 shows that without any diversity rule "
                "four pages from one document can crowd out the second required document. There is no hybrid sparse-dense "
                "retrieval, query rewriting, reranking or per-document quota, and a single threshold calibrated from ten "
                "dev items is permissive. Page-level retrieval also means a page with many chunks would be represented by "
                "whichever chunk matched, not by the page as a whole.",
                "<b>Small synthetic corpus and evaluation set.</b> Five synthetic English PDFs (19 pages, 19 chunks), ten dev "
                "questions and thirty frozen questions (twenty answerable) are enough to exercise every path and expose "
                "real failures, but not enough to estimate general performance. Coverage is 18/20, exactly the 90% target: "
                "one more refusal would fail the gate. There were no human semantic ratings, no inter-annotator agreement "
                "and no runs on real-world or non-English documents.",
                "<b>Automated correctness is a proxy.</b> must_include strings are pre-registered and exact, which is fair "
                "for a deterministic extractor but coarse: an answer that contains the strings could still be misleading in "
                "other ways, and a valid paraphrase without the strings would be marked wrong. For live providers the "
                "harness labels these gates manual_review_required.",
                "<b>Prompt-injection defence is best effort for live models.</b> The MVP verifies the mock end to end with an "
                "injection fixture and validates structure, but a live LLM could still be influenced in its answer text. "
                "The MVP does not test adaptive attacks.",
                "<b>Operational scope.</b> There is no OCR (scanned PDFs are rejected), no multilingual support, no "
                "authentication, no persistence, no concurrency or load testing, and no support for formats other than "
                "PDF. Clearing a session removes references but does not claim forensic erasure. All latency numbers come "
                "from one 16-logical-CPU Windows machine with a warm local model and the in-process mock; cloud latency was "
                "not measured.",
                "<b>Reproducibility boundary.</b> The environment was validated in the project-local .venv on this machine; "
                "the README setup was not re-run on a second machine or operating system. The embedding model is fetched "
                "from Hugging Face on first use and pinned only by the sentence-transformers version and model name.",
            ]
        )
    )
    story.append(
        callout(
            "What would change the conclusion",
            [
                para(
                    "If a live Gemini run produced materially different correctness, refusal or claim-support figures, the "
                    "headline results in this report would be superseded by those live measurements (reported separately, "
                    "with manual entailment review). If one more answerable frozen question were refused, coverage would "
                    "fall below the 90% gate. And if the corpus or production retrieval includes long pages split into "
                    "multiple chunks, the one-page-one-chunk assumption behind the current citation excerpts would need to "
                    "be revisited. None of these changes is a reason to hide the current numbers; they define what to test "
                    "next.",
                    "BoxTextSmall",
                )
            ],
            bg=TEAL_PALE,
            border=BORDER,
            title_color=TEAL,
            pad=7,
        )
    )


def conclusion(story) -> None:
    story.extend(h1("Conclusion and Future Work", "11"))
    story.append(h2("11.1 Conclusion"))
    story.append(
        para(
            "The project delivers a complete local-first MVP for context-aware PDF question answering with verifiable "
            "page citations and evidence-gated refusal. PDFs are validated cheaply, extracted per physical page, cleaned, "
            "chunked page-locally with exact offsets, embedded locally with all-MiniLM-L6-v2 and searched with an exact "
            "per-session FAISS index. The evidence gate prevents generation without support, the cloud gate keeps remote "
            "providers opt-in with explicit consent, output is validated strictly, citations are resolved only from "
            "retrieved metadata, and refusal is an explicit, tested outcome. The Streamlit UI exposes these properties "
            "with clear mock labelling, citation excerpts and session reset.",
            "Body",
        )
    )
    story.append(
        para(
            "On the pre-registered frozen split with the deterministic extractive mock, every measured gate passes: "
            "retrieval recall@5 0.925 (target >= 0.85), citation validity 26/26, answered coverage 18/20 = 90.0%, automated "
            "correctness 17/18 = 94.4%, claim support 35/35, unsupported refusal 10/10 with zero false answers, and warm "
            "retrieval median 10.68 ms. These outcomes come with three documented non-successes (F12 and F16 refused "
            "after retrieval misses; F17 answered with a true but adjacent sentence) and with 173 passing pytest tests and "
            "32/32 browser checks on the same frozen code. Live Gemini evaluation is blocked - no key configured, cloud "
            "context disabled, gate exited with code 3 and no call made - so the report makes no claim about Gemini "
            "quality. Within the scope of a local synthetic prototype, the evidence supports the claim that the pipeline, "
            "citations, refusal and privacy gates work as designed for the default provider, and it identifies clearly "
            "where the next work is needed.",
            "Body",
        )
    )
    story.append(h2("11.2 Future work"))
    story.append(
        para(
            "The steps below are listed in priority order. Each is deliberately tied to a limitation above, and any "
            "change to retrieval or provider behaviour should be evaluated on a fresh development split with a new, "
            "unspent held-out set.",
            "Body",
        )
    )
    story.append(
        bullets(
            [
                "<b>1. Run a controlled live Gemini evaluation.</b> Configure a free-tier key locally (never committed), "
                "leave ALLOW_CLOUD_CONTEXT off until ready, then enable it only for the synthetic corpus and run the live "
                "gate with manual entailment review of correctness and claim support. Record live latency and quota "
                "behaviour separately; do not mix live and mock metrics. Verify that authentication failures are not "
                "retried and that keys never appear in logs or results.",
                "<b>2. Strengthen retrieval without losing auditability.</b> Add per-document or per-source diversity to "
                "the top-k selection (to address F16-style crowding), evaluate a hybrid BM25 + dense retriever and a "
                "lightweight reranker, and consider passage-level relevance within long pages. Re-calibrate the threshold "
                "on a new development split; never tune on the spent frozen split.",
                "<b>3. Expand and harden the evaluation.</b> Grow the synthetic corpus with longer multi-chunk pages, "
                "paraphrased questions and harder unsupported items that are topically close to the corpus; add a fresh "
                "held-out split of comparable size; add semantic or human entailment ratings alongside the automated "
                "quote/must_include checks; report confidence intervals for small-n rates.",
                "<b>4. Red-team prompt injection against a live model.</b> Build a broader set of injection fixtures "
                "(benign-looking instructions, fake citation requests, exfiltration attempts) and check that no text leaves "
                "the machine without consent and that output validation and metadata-only citations hold under attack. "
                "Consider structured output schemas at the provider API level and an explicit answer-versus-evidence "
                "consistency check.",
                "<b>5. Decide on productisation explicitly.</b> OCR, authentication, encrypted persistence, concurrency "
                "and other formats are post-MVP. Adding any of them changes the threat model and needs owner approval, "
                "tests and documentation before code.",
                "<b>6. Hand off through the module map.</b> If the proposed team continues the work, docs/team_plan.md "
                "assigns review and maintenance per module and lists the open decisions; docs/demo_script.md gives a "
                "reproducible 8-10 minute walkthrough of the current build.",
            ]
        )
    )


def references(story) -> None:
    story.extend(h1("References", "12"))
    refs = [
        "Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Kuttler, H., Lewis, M., Yih, W., Rocktaschel, T., Riedel, S., and Kiela, D. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. Advances in Neural Information Processing Systems 33 (NeurIPS 2020). arXiv:2005.11401.",
        "Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., Dai, Y., Sun, J., Wang, M., and Wang, H. (2023). Retrieval-Augmented Generation for Large Language Models: A Survey. arXiv:2312.10997.",
        "Reimers, N., and Gurevych, I. (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks. Proceedings of EMNLP-IJCNLP 2019. arXiv:1908.10084.",
        "Johnson, J., Douze, M., and Jegou, H. (2019). Billion-scale similarity search with GPUs. IEEE Transactions on Big Data, 7(3), 535-547. arXiv:1702.08734.",
        "Es, S., James, J., Espinosa-Anke, L., and Schockaert, S. (2023). RAGAS: Automated Evaluation of Retrieval Augmented Generation. arXiv:2309.15217.",
        "Ji, Z., Lee, N., Frieske, R., Yu, T., Su, D., Xu, Y., Ishii, E., Bang, Y., Madotto, A., and Fung, P. (2023). Survey of Hallucination in Natural Language Generation. ACM Computing Surveys, 55(12), 1-38. arXiv:2202.03629.",
        "Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., and Liang, P. (2023). Lost in the Middle: How Language Models Use Long Contexts. arXiv:2307.03172.",
        "Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., and Fritz, M. (2023). Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection. arXiv:2302.12173.",
        "OWASP GenAI Security Project. OWASP Top 10 for LLM Applications. https://genai.owasp.org/llm-top-10/ (accessed December 2026).",
        "Streamlit. Streamlit Documentation. https://docs.streamlit.io/",
        "pypdf developers. pypdf Documentation. https://pypdf.readthedocs.io/",
        "Pydantic. Pydantic Documentation (version 2). https://docs.pydantic.dev/",
        "Sentence Transformers. Sentence Transformers Documentation; all-MiniLM-L6-v2 model card. https://www.sbert.net/ and https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2",
        "Meta AI Research. FAISS: A library for efficient similarity search and clustering of dense vectors. https://github.com/facebookresearch/faiss",
        "LangChain. Google Generative AI chat integration documentation. https://python.langchain.com/docs/integrations/chat/google_generative_ai/",
        "Google. Gemini API Developer Documentation. https://ai.google.dev/gemini-api/docs",
    ]
    for i, ref in enumerate(refs, 1):
        story.append(para(f"[{i}]&nbsp;&nbsp;{ref}", "Ref"))
    story.append(Spacer(1, 6))
    story.append(
        para(
            "Project documents referenced throughout (not external publications): PROJECT_PLAN.md; README.md; STATUS.md; "
            "TEST_RESULTS.md; docs/architecture.md; docs/evaluation.md; docs/test_report.md; docs/team_plan.md; "
            "docs/demo_script.md; docs/presentation_content.md; docs/presentation.pptx; docs/project_report.pdf (this file).",
            "BodyLeft",
        )
    )


def appendix(story) -> None:
    story.extend(h1("Appendix A: Artifacts and Reproduction Commands"))
    rows = [
        ["Artifact", "Path", "Notes"],
        ["Evaluation evidence", "evaluation/results/", "calibration.json; 20261228T184918Z_dev_mock.json; 20261228T185342Z_frozen_mock.json; latest_dev_mock.json; latest_frozen_mock.json; summary_dev_mock.md; summary_frozen_mock.md; 20261228T185609Z_live_gate_blocked.json; live_gate_blocked.json."],
        ["Questions and labels", "evaluation/questions.json", "Version 1.0; 10 dev + 30 frozen; SHA-256 e8cf736a...b4df6b; frozen before results."],
        ["Synthetic corpus", "samples/synthetic/corpus/", "Five PDFs, 19 pages, 19 chunks; generated by evaluation/build_corpus.py."],
        ["Fixtures", "samples/synthetic/fixtures/", "13 files: rejection, scan/blank, injection and same-basename pairs."],
        ["Source and app", "src/, app.py", "Schemas, config, errors, session, document_processing, retrieval, rag, ui."],
        ["Tests", "tests/", "11 modules, 173 tests; final run 173 passed in 48.20 s."],
        ["Browser smoke evidence", "scripts/ui_smoke.py; docs/screenshots/", "32/32 checks; ui_smoke_results.json and screenshots 01-09."],
        ["Documentation", "README.md; STATUS.md; TEST_RESULTS.md; docs/", "Architecture, evaluation, test report, team plan, demo script, presentation content."],
        ["Presentation", "docs/presentation.pptx; docs/presentation_content.md", "10 slides, 16:9, real metrics and screenshots, embedded speaker notes."],
        ["Report", "docs/project_report.pdf", "This document; generated by scripts/build_report.py from the artefacts above."],
        ["Setup files", "requirements.in; requirements.txt; .env.example; .gitignore", "Direct dependencies, 114-distribution freeze, mock-safe env template, ignore rules. No .env is tracked; the local ignored .env holds only mock defaults."],
    ]
    story.append(table(rows, [0.20, 0.25, 0.55], font_size=7.6, pad_v=2.6, leading=9.5))
    story.append(tcap("Table A.1. Deliverables and evidence artefacts in the repository."))

    story.append(h2("A.1 Exact commands"))
    story.append(
        code_block(
            """
# All commands run from the project root in PowerShell using the project-local venv.

# 1. Dependency and environment checks
.\\.venv\\Scripts\\python.exe -m pip check

# 2. Full automated test suite (final run: 173 passed in 48.20 s)
.\\.venv\\Scripts\\python.exe -m pytest -q

# 3. Threshold calibration (dev only; frozen_set_read: false -> threshold 0.39)
.\\.venv\\Scripts\\python.exe evaluation\\calibrate.py

# 4. Development evaluation (mock) - recorded at 2026-12-28T18:49:18Z
.\\.venv\\Scripts\\python.exe evaluation\\evaluate.py --split dev --provider mock

# 5. Frozen evaluation (mock) - single run at 2026-12-28T18:53:42Z; do not rerun as a fresh result
.\\.venv\\Scripts\\python.exe evaluation\\evaluate.py --split frozen --provider mock

# 6. Live Gemini gate - BLOCKED in this environment (exit 3, no network call)
.\\.venv\\Scripts\\python.exe evaluation\\evaluate.py --split frozen --provider gemini --confirm-public-synthetic

# 7. Local app (terminal 1) and browser smoke test (terminal 2, server running on 127.0.0.1:8501)
.\\.venv\\Scripts\\python.exe -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1
.\\.venv\\Scripts\\python.exe scripts\\ui_smoke.py

# 8. Regenerate documentation artefacts from recorded results (no evaluation is run)
.\\.venv\\Scripts\\python.exe scripts\\build_presentation.py
.\\.venv\\Scripts\\python.exe scripts\\build_report.py
""",
            size=7.0,
        )
    )
    story.append(tcap("Code A.1. Reproduction commands. Steps 4-6 write into evaluation/results/ and would overwrite 'latest' files; the recorded frozen run should not be replaced by a rerun on modified code or reported as a fresh frozen result."))
    story.append(
        para(
            "The PPTX and this PDF are derived artefacts: scripts/build_presentation.py and scripts/build_report.py read "
            "only files under evaluation/results/ and docs/screenshots/, assert the key recorded values and embed the "
            "real screenshots. No number in either document was typed without a corresponding artefact in the repository.",
            "BodyLeft",
        )
    )

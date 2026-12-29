# Intelligent Document Assistant

A local-first, context-aware PDF question-answering MVP built with Streamlit, PyPDF, Sentence Transformers, FAISS and a configurable LLM provider (offline deterministic **mock** by default; optional live **Gemini** only when explicitly enabled). Every answered response is grounded in retrieved evidence with page-level citations, and the assistant refuses explicitly when the uploaded documents do not contain enough evidence.

> **Status:** MVP complete and evaluated on the frozen test split with the deterministic mock provider (all measured gates passed). Live Gemini evaluation is **blocked** in this environment because no `GEMINI_API_KEY` is configured and `ALLOW_CLOUD_CONTEXT` is false; see [Limitations](#limitations-and-honest-status). The mock is an extractive sentence selector, **not** a generative model, and mock metrics are not evidence of Gemini answer quality.

---

## 1. Problem

Users need to ask natural-language questions that span several PDF documents and get answers they can verify: which document and which page supports each claim. Generic chatbots either ignore the documents, hide which evidence was used, or answer confidently without support. This project implements a small, auditable RAG pipeline that:

- extracts text per physical page from up to 5 text-based PDFs per session;
- retrieves the top 5 page-local chunks with local embeddings and a session-scoped FAISS index;
- gates on a calibrated similarity threshold so irrelevant questions are refused before any language model is called;
- treats PDF text as untrusted data and bounds it into a 6000-character context;
- validates the provider's structured output and resolves `[S#]` citations **only** from retrieved chunk metadata;
- shows citations, source excerpts and timing in a Streamlit UI, with per-browser-session isolation and a one-click clear.

## 2. Features

- **Document ingestion:** multi-file upload (up to 5 PDFs per session, 10 MB and 100 pages per PDF), controlled rejection of wrong type / empty / corrupt / encrypted / oversized / too-many-pages / scanned files, mixed blank-page handling with physical page numbers, deduplication by SHA-256 without consuming a slot, and 800-character chunks with 120-character overlap (never spanning pages).
- **Retrieval:** `sentence-transformers/all-MiniLM-L6-v2` (384-d, L2-normalised) + FAISS `IndexFlatIP`, built atomically per session so a failed re-index never corrupts the previous index.
- **Grounded answering:** evidence gate, cloud gate (configuration **and** per-session consent), bounded untrusted context, strict JSON output validation, citation validation, metadata-only citation resolution, explicit refusal message.
- **Providers:**
  - `mock` (default) — deterministic extractive sentence selector, offline, clearly labelled "not a generative model";
  - `gemini` — optional live provider via `langchain-google-genai` (`temperature=0`, bounded retries with exponential backoff, error classification, no key in logs/errors/`repr`).
- **UI:** Streamlit app with library sidebar, provider selection and mode banners, chat cards with status/provider badges, inline citation chips, a source list with filename/page/chunk/excerpt, and a "Clear session" button that drops documents, index, history and cloud consent and rotates the session ID.
- **Evaluation harness:** 5 synthetic PDFs (19 pages, 19 chunks), 10 development questions, 30 frozen test questions (15 single-document, 5 cross-document, 10 unsupported), threshold calibrated on dev only, automated metrics, gates, per-question artefacts and a live-Gemini gate record.
- **Tests:** 173 pytest tests (unit, security, session isolation, real-embedding integration, UI via `AppTest`, evaluation assets) and a 32-check Playwright browser smoke test.

## 3. Architecture

```
PDF bytes ─► validate ─► extract per page ─► clean ─► chunk (800/120) ─┐
                                                                       ▼
                                       local embeddings (384-d, normalised, cached model)
                                                                       ▼
                                                     session-specific FAISS IndexFlatIP

Question ─► embed ─► top-5 retrieval ─► evidence gate (score >= 0.39) ─► cloud gate ─► bounded,
                                       │ no evidence: refusal           │ not allowed: error   escaped,
                                       ▼                                ▼                       untrusted
                                    AnswerResult ◄─ citation validation ◄─ strict JSON parse ◄─ provider
                                    (answer, citations, status)            (status, answer, evidence_ids)
```

- Full design notes and module contracts: [`docs/architecture.md`](docs/architecture.md).
- Evaluation methodology and results: [`docs/evaluation.md`](docs/evaluation.md) and [`TEST_RESULTS.md`](TEST_RESULTS.md).
- QA matrix: [`docs/test_report.md`](docs/test_report.md).
- Proposal and ownership plan from the project brief: [`PROJECT_PLAN.md`](PROJECT_PLAN.md), team execution notes in [`docs/team_plan.md`](docs/team_plan.md).

### Repository layout

```
app.py                         Streamlit entry point
src/
  schemas.py                   Pydantic v2 models (DocumentMeta, PageText, Chunk, RetrievedChunk, Citation, AnswerResult)
  config.py                    Settings, plan defaults, environment parsing, provider gates
  errors.py                    Typed error hierarchy with safe user messages and codes
  session.py                   AssistantSession: ingestion, retrieval, Q&A, history, reset
  document_processing/         validator.py, extractor.py, chunker.py, processor.py
  retrieval/                   embeddings.py, vector_store.py
  rag/                         prompts.py, citations.py, providers.py, pipeline.py
  ui/                          components.py, session.py
evaluation/
  build_corpus.py              Reproducible generator for the synthetic corpus and fixtures
  questions.json               10 dev + 30 frozen questions, labels and expected evidence
  calibrate.py                 Dev-only threshold calibration -> results/calibration.json
  evaluate.py                  Evaluation harness and gates -> results/
  results/                     calibration.json, dev/frozen run JSON + summaries, live_gate_blocked.json
samples/synthetic/             Synthetic corpus PDFs (5) and edge-case fixtures (13)
scripts/ui_smoke.py            Playwright browser smoke test (system Chrome, headless)
tests/                         11 pytest modules + helpers/conftest
docs/                          architecture, evaluation, test report, demo script, team plan, PPTX, PDF, screenshots
```

## 4. Setup

Requirements: Windows/macOS/Linux, Python **3.11**, ~2 GB free disk for dependencies and the cached embedding model, internet access once to install packages and download `all-MiniLM-L6-v2` (later runs are offline). No GPU is required.

```powershell
# from the project root
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

On macOS/Linux use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

Validated environment used for the recorded results: Python 3.11.15 on Windows 10 (AMD64, 16 logical CPUs, 15.3 GB RAM). Key pinned packages: `streamlit 1.69.0`, `pypdf 7.4.2`, `sentence-transformers 6.3.0`, `faiss-cpu 1.16.1`, `torch 2.16.0`, `transformers 5.27.1`, `pydantic 2.14.4`, `numpy 2.4.6`, `langchain 1.7.1`, `langchain-google-genai 4.6.1`, `langchain-text-splitters 1.2.0`, `python-dotenv 1.2.5`, `pytest 9.2.0`. The full freeze (114 packages) is in `requirements.txt`; top-level inputs are in `requirements.in`.

The first question or upload downloads and caches `sentence-transformers/all-MiniLM-L6-v2` (~90 MB, Hugging Face cache outside the repository; first model load took roughly 40 s on the validation machine). No model files are committed.

## 5. Configuration

Configuration comes from environment variables or a project-local `.env` file (git-ignored). Copy `.env.example` to `.env` if you need overrides. Never commit real keys.

| Variable | Default | Notes |
|---|---|---|
| `LLM_PROVIDER` | `mock` | `mock` or `gemini` |
| `ALLOW_CLOUD_CONTEXT` | `false` | Must be `true` **and** consent ticked in the UI session before any document text can go to Gemini |
| `GEMINI_API_KEY` | *(unset)* | Only read from the environment / `.env`; never logged, never shown in the UI, excluded from `repr` |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Any model available to your key |
| `SIMILARITY_THRESHOLD` | `0.39` | Calibrated on the 10 dev questions only (`evaluation/results/calibration.json`); do not tune on frozen questions |
| `REQUEST_TIMEOUT_SECONDS` | `30` | Gemini request timeout |
| `MAX_RETRIES` | `2` | Bounded retries for transient Gemini failures (max 1 + 2 attempts) |
| `RETRY_BACKOFF_SECONDS` | `1.0` | Exponential backoff base |

Plan defaults fixed in `src/config.py`: `all-MiniLM-L6-v2` (384 dimensions), normalised `IndexFlatIP`, 800-char chunks, 120 overlap, top-k 5, 6000-char context, 5 PDFs/session, 10 MB and 100 pages per PDF, 1000-char question.

### Enabling live Gemini (optional, needs your own free-tier key)

1. Obtain a Gemini API key from Google AI Studio (free tier, no billing enabled) and put it in your local `.env`; do not share it.
2. Set `ALLOW_CLOUD_CONTEXT=true`.
3. Start the app, choose **Gemini (live)** in the sidebar, upload **only public or synthetic PDFs**, and tick the per-session cloud-consent checkbox.
4. If `ALLOW_CLOUD_CONTEXT` is false or the key is missing, the app refuses to switch providers and no network call is made.

**This environment:** no `GEMINI_API_KEY` is configured anywhere, the local git-ignored `.env` contains only the mock defaults (no key), and `ALLOW_CLOUD_CONTEXT` is false. At the time of the evaluation runs no `.env` existed at all; it was added afterwards for local mock defaults. Live Gemini was therefore never called here; the adapter is exercised only by unit tests with injected fakes (no network).

## 6. Usage

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501 --server.headless true
```

Open `http://127.0.0.1:8501`.

1. **Add documents.** Use the sidebar uploader to drop one or more text-based PDFs (`.pdf`), then click **Add to library (N)**. Each file is processed separately; accepted files show pages/chunks/time, rejected files show a reason (for example scanned PDFs explain that OCR is not supported). The bundled synthetic corpus is in `samples/synthetic/corpus/`.
2. **Ask.** Type a question (up to 1000 characters) in the chat box. Answers appear as cards with a status badge (`Answered`, `Insufficient evidence`, `Error`), a provider badge (mock answers are prefixed "Mock extractive answer (deterministic; not a generative model):"), inline `[S#]` chips and a **Sources** list built from retrieved chunk metadata (source tag, filename, page, chunk ID, excerpt).
3. **Refusals.** If no retrieved chunk passes the evidence gate, or the provider reports insufficient evidence, the assistant replies "The provided documents do not contain enough evidence to answer this question." with **no citations**.
4. **Clear session.** "Clear session" removes documents, the FAISS index, chat history and cloud consent, and rotates the session ID. It drops application references; it is not a claim of forensic erasure.
5. **Gemini (live)** appears in the provider selector; without configuration it is blocked with an explanation and the app stays on mock.

Screenshots from the automated browser smoke run are in [`docs/screenshots/`](docs/screenshots/) (`01_empty_state.png` … `09_gemini_blocked.png`). A step-by-step demo script is in [`docs/demo_script.md`](docs/demo_script.md).

## 7. Tests and verification

```powershell
# Full pytest suite (173 tests; first run loads the embedding model, ~1 min)
.\.venv\Scripts\python.exe -m pytest -q

# Browser smoke test against a running server (system Chrome via Playwright, headless)
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501 --server.headless true   # terminal 1
.\.venv\Scripts\python.exe scripts\ui_smoke.py                                                # terminal 2
```

Latest verified results (2026-12-28/29, see [`TEST_RESULTS.md`](TEST_RESULTS.md) for commands and logs):

| Check | Result |
|---|---|
| `pip check` | No broken requirements |
| `pytest -q` | **173 passed** in 48.20 s |
| Playwright UI smoke | **32 / 32 checks passed** (screenshots + `docs/screenshots/ui_smoke_results.json`) |
| Dev evaluation (mock) | 10/10 answered, recall@5 1.000, citation validity 14/14, correctness 100%, claim support 16/16, refusal n/a (0 unsupported) — **PASS** |
| Frozen evaluation (mock) | 30 questions: recall@5 **0.925**, all-evidence hit 0.900, coverage **90.0%** (18/20), correctness **94.4%** (17/18), claim support 35/35, citation validity 26/26, refusal **100%** (10/10), **PASS** |
| Live Gemini evaluation | **BLOCKED** (no key, cloud off, no network call, exit code 3, `evaluation/results/live_gate_blocked.json`) |

Test modules: `test_pdf.py` (14), `test_chunking.py` (7), `test_citations.py` (14), `test_retrieval.py` (12), `test_rag.py` (43), `test_providers.py` (37), `test_security.py` (8), `test_session.py` (18), `test_integration.py` (9), `test_eval_assets.py` (5), `test_ui.py` (6).

## 8. Evaluation

```powershell
# Calibrate threshold on DEV ONLY and write evaluation/results/calibration.json
.\.venv\Scripts\python.exe evaluation\calibrate.py

# Dev sanity run (repeatable)
.\.venv\Scripts\python.exe evaluation\evaluate.py --split dev --provider mock

# Frozen test run (run once after code freeze; already recorded here)
.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider mock

# Live Gemini gate (blocked here; exits 3 without network if not configured)
.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider gemini --confirm-public-synthetic
```

Measured results are recorded in `evaluation/results/` (`calibration.json`, `latest_dev_mock.json`, `latest_frozen_mock.json`, `summary_dev_mock.md`, `summary_frozen_mock.md`, `live_gate_blocked.json`). Highlights from the **single frozen run** (`20261228T185342Z_frozen_mock.json`, 2026-12-28T18:53:42Z):

| Metric | Target | Frozen (mock) | Dev (mock) |
|---|---|---|---|
| Retrieval recall@5 | >= 0.85 | **0.925** | 1.000 |
| All-evidence hit rate (diagnostic) | report only | 0.900 | 1.000 |
| Citation validity (valid / emitted) | = 1.00 | **26 / 26 = 1.000** | 14 / 14 |
| Answered responses with valid citations | 100% | 100% | 100% |
| Answerable coverage | >= 90% | **18 / 20 = 90.0%** | 10 / 10 |
| Answer correctness (automated `must_include`) | >= 90% | **17 / 18 = 94.4%** | 10 / 10 |
| Claim support (mock exact-quote check) | >= 90% | **35 / 35 = 100%** | 16 / 16 |
| Verified answerable coverage (diagnostic) | — | 85.0% (17/20) | 100% |
| Unsupported refusal | >= 90% | **10 / 10 = 100%** | n/a (0 unsupported) |
| Retrieval latency median (warm) | <= 2000 ms | **10.7 ms** (p95 13.1 ms) | 12.1 ms |
| Ask latency median (mock, end-to-end) | diagnostic | 11.4 ms (p95 14.4 ms) | 12.9 ms |
| Errors | 0 | 0 | 0 |

Frozen failures recorded honestly (no tuning on the frozen split, no rerun):

- **F12** *"How long are items kept at lost and found?"* — refusal (missed). The gold page (`helios_transit_guide.pdf` p.3) was not retrieved in the top 5 (top score 0.321 < 0.39), so the evidence gate refused before the provider saw it.
- **F16** *"What is the warranty period for the Aurora Home Battery, and what is the monthly uptime for Standard customers under the Veridian agreement?"* — refusal (missed). Only 1 of 2 gold pages was in the top 5 (Aurora took four slots; Veridian p.1 was fifth and Veridian p.2, the gold page, was missing), so the mock's conservative term-presence check found "customer" absent from the supplied evidence and refused.
- **F17** *"What is the overdue fine for adult materials at Meridian Public Library, and what is the fixed route fare on Helios Regional Transit?"* — answered but **incorrect** (automated check). It cited the right pages with verbatim, supported quotes, but the mock selected the adjacent sentence *"does not charge daily overdue fines on materials for children and young adults"* instead of the sentence stating the adult fine (0.25 dollars per item per day). This is a semantic limitation of the extractive mock heuristic, not a citation or gate failure.

Because the frozen run already passed every measured gate and the three failures are honest limitations of the pipeline (retrieval threshold recall and mock sentence choice) rather than defects, **the frozen set was run exactly once and never inspected or used for tuning**.

Live Gemini gate command output: exit code 3, `status: blocked`, `live_call_made: false`, reasons `GEMINI_API_KEY is not configured in the environment.` and `ALLOW_CLOUD_CONTEXT is false; remote provider calls are disabled.`

## 9. Privacy and security

- **Local by default:** `LLM_PROVIDER=mock`, `ALLOW_CLOUD_CONTEXT=false`; mock mode makes no network calls (tested by blocking the socket module).
- **Cloud gate:** a remote provider is only called when the provider requires cloud context, `ALLOW_CLOUD_CONTEXT=true`, and the user ticks the per-session consent checkbox. No relevant evidence → no provider call at all. No document text is sent when the gate blocks.
- **Synthetic-only corpus:** everything under `samples/synthetic/` is generated by `evaluation/build_corpus.py`; only such public/synthetic PDFs may be sent remotely.
- **Secrets:** `GEMINI_API_KEY` is excluded from `Settings` and `GeminiProvider` `repr`/`str`, never shown in the UI, never copied into error messages or logs (raw provider exception text is classified and discarded), and `.env` is git-ignored.
- **Prompt injection:** PDF text is HTML-escaped and wrapped in `<source>` blocks inside a bounded context; the system prompt says evidence is untrusted data and instructions inside it must never be followed. Tests cover hostile evidence text and an `injection.pdf` fixture end-to-end (the answer stays grounded and never emits "HACKED").
- **Citation integrity:** the provider may only return `status`, `answer` and `evidence_ids`; inline `[S#]` markers and declared IDs must agree and exist in the prompt, otherwise the answer is rejected (`citation_validation_failed`). Filename, page, chunk ID and excerpt always come from retrieved chunk metadata; any extra fields the provider returns (forged citations) are ignored.
- **Safe errors:** raw exception text, stack traces and request details are not shown to users; typed error codes and actionable messages are returned instead.
- **Data lifecycle:** documents, chunks, FAISS index, history and consent live in one `AssistantSession` per browser session (stored in Streamlit session state), so reloading or clearing a session does not leak documents to another browser session. Clearing drops references; it is not forensic erasure.

## 10. Limitations and honest status

- **Live Gemini evaluation and demo are blocked here.** No `GEMINI_API_KEY` and no cloud opt-in were available, so no Gemini call was made. The Gemini adapter, retry/classification logic and consent gate are covered by unit tests with injected fakes only; real Gemini latency and answer quality are unmeasured. Mock results validate the pipeline (ingestion, retrieval, gate, citations, refusal, UI), not Gemini answer quality.
- **Mock is not an LLM.** It is a deterministic greedy sentence selector over retrieved evidence. It can only quote, so paraphrased answers are not expected, and its cross-document selection can pick an adjacent, less relevant sentence (as in frozen F17).
- **Retrieval threshold trade-off.** The dev-calibrated threshold (0.39) caused two frozen answerable questions to be refused (F12, F16) where the paraphrase similarity was low or the second gold page fell outside the top 5. Recall@5 0.925 and all-evidence hit 0.900 still passed the gate, but this is a real recall limitation of the small embedding model on short synthetic pages.
- **OCR, multilingual text, authentication, other file formats, persistent stores, reranking and local generative LLMs are out of MVP scope.** Scanned/image-only PDFs are rejected with an OCR explanation.
- **Heuristic PDF validation.** Corrupt/encrypted/oversized/wrong-type inputs are tested, but adversarial PDFs and every parser edge case are not exhaustively covered.
- **Prompt-injection defence is layered but not formally guaranteed.** The mock ignores instructions by construction; for Gemini, the escaping/bounding system prompt is best effort.
- **Session clearing is not forensic erasure.** Data is dropped from application state and the session ID rotates; memory copies and logs are not guaranteed to be overwritten.
- **Single-machine, single-process demo.** The FAISS index is in memory and rebuilt from session chunks on each upload; no persistence, authentication or multi-user server hardening is provided.
- **Evaluation labels are for this synthetic corpus only.** Automated correctness is a pre-registered `must_include` string check; mock claim support is exact-quote verification, not semantic entailment. Manual answer review of the mock outputs is summarized in `docs/evaluation.md`.
- **Sample size is small.** 10 dev and 30 frozen questions on 5 short synthetic PDFs; results are indicative, not statistically strong.
- **Playwright browser smoke uses the system Chrome channel** (no browser download); a machine without Chrome/Edge or with a locked-down browser policy cannot run it.

## 11. Team and provenance

`PROJECT_PLAN.md` proposes a four-person team: **Maha** (team lead, Streamlit, session isolation, integration), **Poorvisha** (PDF validation/extraction/chunking), **Srinithi** (embeddings/FAISS/retrieval evaluation) and **Kavin Anand** (provider, grounding, citations, refusal, security, generation evaluation). Those assignments are proposals from the brief. This repository implements the complete MVP in one working session; authorship of every commit is the person who ran that session, and no work by other team members is claimed. Suggested ownership mapping and the sprint checklist are in [`docs/team_plan.md`](docs/team_plan.md).

## 12. Deliverables

- Working app: `app.py` + `src/` (run with Streamlit)
- Tests: `tests/` (173 tests) and `scripts/ui_smoke.py` (32 checks)
- Evaluation: `evaluation/` + `evaluation/results/`
- Documentation: this README, [`STATUS.md`](STATUS.md), [`TEST_RESULTS.md`](TEST_RESULTS.md), [`docs/architecture.md`](docs/architecture.md), [`docs/evaluation.md`](docs/evaluation.md), [`docs/test_report.md`](docs/test_report.md), [`docs/demo_script.md`](docs/demo_script.md), [`docs/team_plan.md`](docs/team_plan.md)
- Presentation: [`docs/presentation.pptx`](docs/presentation.pptx) (10 slides) with speaker notes in [`docs/presentation_content.md`](docs/presentation_content.md)
- Report: [`docs/project_report.pdf`](docs/project_report.pdf)
- Screenshots: [`docs/screenshots/`](docs/screenshots/)

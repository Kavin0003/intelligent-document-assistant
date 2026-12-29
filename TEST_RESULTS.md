# Test Results — Intelligent Document Assistant

Last verified: 2026-12-28 (UTC late evening) / 2026-12-29 local. All results below are from commands actually run in the project virtual environment (`.venv`, Python 3.11.15) on the validation machine: Windows 10 (`Windows-10-10.0.26300-SP0`), AMD64 AMD Family 25 Model 116 Stepping 1, 16 logical CPUs, 15.3 GB RAM.

This file records exact commands, observed results, defects found while testing, and what was **not** verified. Supporting artefacts: `evaluation/results/*.json`, `evaluation/results/summary_*.md`, `docs/screenshots/ui_smoke_results.json`, `docs/screenshots/01…09_*.png`.

## 1. Summary

| Check | Command | Result | Evidence |
|---|---|---|---|
| Dependency consistency | `.\.venv\Scripts\python.exe -m pip check` | `No broken requirements found.` | console output |
| Import / version smoke | inline Python import check of core packages | OK (streamlit 1.69.0, faiss 1.16.1, pydantic 2.14.4, pypdf 7.4.2, sentence-transformers 6.3.0, langchain-google-genai 4.6.1, torch 2.16.0, numpy 2.4.6) | console output |
| Unit / integration / UI / security tests | `.\.venv\Scripts\python.exe -m pytest -q` | **173 passed in 48.20 s**, exit code 0 | `tests/` (11 modules) |
| Browser smoke test | `.\.venv\Scripts\python.exe scripts\ui_smoke.py` against local Streamlit server | **32 / 32 checks passed**, `all_passed: true`, timestamp `2026-12-28T18:47:15+00:00` | `docs/screenshots/ui_smoke_results.json`, `docs/screenshots/01…09_*.png` |
| Dev threshold calibration | `.\.venv\Scripts\python.exe evaluation\calibrate.py` | `min_dev_gold_score 0.4262` → `calibrated_threshold 0.39`; `frozen_set_read: false` | `evaluation/results/calibration.json` |
| Dev evaluation (mock) | `.\.venv\Scripts\python.exe evaluation\evaluate.py --split dev --provider mock` | **PASS** all measured gates; run `20261228T184918Z_dev_mock.json` | `evaluation/results/latest_dev_mock.json`, `summary_dev_mock.md` |
| Frozen evaluation (mock) | `.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider mock` | **PASS** all measured gates; run `20261228T185342Z_frozen_mock.json` (single run) | `evaluation/results/latest_frozen_mock.json`, `summary_frozen_mock.md` |
| Live Gemini evaluation | `.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider gemini --confirm-public-synthetic` | **BLOCKED**, exit code 3, no network call | `evaluation/results/live_gate_blocked.json`, `20261228T185609Z_live_gate_blocked.json` |

> PowerShell note: native stderr text from Python (embedding-model download banners, package notices) can make some tools display `exit code 1` even when the command succeeded. Final runs were captured with `*>` redirection to a log and the numeric `$LASTEXITCODE` was checked explicitly (all 0 except the expected Gemini gate exit 3).

## 2. Environment and dependency validation

```powershell
.\.venv\Scripts\python.exe --version          # Python 3.11.15
.\.venv\Scripts\python.exe -m pip check       # No broken requirements found.
```

`requirements.txt` is the validated freeze of the project venv (114 distributions) produced with `pip freeze` after all checks passed. `requirements.in` lists the direct dependencies (`streamlit`, `pypdf`, `sentence-transformers`, `faiss-cpu`, `langchain`, `langchain-text-splitters`, `langchain-google-genai`, `pydantic`, `python-dotenv`, `numpy`; dev: `pytest`, `reportlab`, `python-pptx`, `playwright`). All packages came from the official PyPI registry; the embedding model came from Hugging Face (`sentence-transformers/all-MiniLM-L6-v2`, cached outside the repository).

Configuration state for all recorded runs: no `.env` file existed at run time, no `GEMINI_API_KEY` in the environment, `ALLOW_CLOUD_CONTEXT` unset (effective false), `LLM_PROVIDER` unset (effective `mock`), threshold 0.39 (calibrated). (A local git-ignored `.env` holding only the mock defaults and no key was created afterwards, at 2026-12-29 00:48 local time; it changes none of the recorded runs.)

## 3. Pytest suite

Command:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Result (final run on frozen code):

```
173 passed in 48.20s
```

Test count per module (`pytest --collect-only -q`):

| Module | Tests | Focus |
|---|---:|---|
| `tests/test_pdf.py` | 14 | Validation (wrong type, empty, corrupt, encrypted, oversized, too many pages), extraction, cleaning, mixed blank/text pages, scanned rejection, injection fixture text, chunking integration, invalid chunk parameters |
| `tests/test_chunking.py` | 7 | Page-preserving chunks, exact cleaned-text offsets, ≤ 800 characters, overlap ≥ 120 invariant on long pages, short pages, empty pages, chunk IDs, one-based pages |
| `tests/test_citations.py` | 14 | Marker extraction/normalisation, bounded excerpts, validator accept/reject matrix (7 parametrised inconsistencies), metadata-only resolution, `citation_matches_retrieved` |
| `tests/test_retrieval.py` | 12 | Normalised embeddings and cosine ordering, top-k, multi-document retrieval, gold-page hits, atomic rebuild on embedding failure, duplicate chunk ID / dimension mismatch / invalid top-k errors, clear, `document_ids` |
| `tests/test_rag.py` | 43 | Prompt bounding (6000 chars), escaping of evidence/filenames/question, untrusted-data instructions, structured output parsing (fenced/plain/malformed), evidence gate, provider & cloud gates without calls, provider error mapping without secret leaks, citation rejection paths, mock provider labelling/extraction/determinism/refusal/injection/cross-document selection |
| `tests/test_providers.py` | 37 | Mock prefix/flags, Gemini factory gates (cloud off, missing key, invalid provider), adapter request parameters, backoff/retry counts for 429/timeout/5xx, no retry for auth/400, exception classification table, response content shapes, key hygiene in `repr`/errors, `gemini_availability` |
| `tests/test_security.py` | 8 | Mock mode makes no network calls (socket blocked), default config cannot construct Gemini, prompt attribute injection, provider citation injection, forged citation metadata ignored, path traversal sanitised, API keys absent from logs/results/error strings, successful Gemini path with fake model and key hygiene |
| `tests/test_session.py` | 18 | Ingestion metadata, duplicate dedup without slot, same basename/different content, 5-PDF limit, rejected uploads leave state intact, failed index build atomicity and recovery, single-doc answer, unsupported refusal, gate refusal without provider call, validation errors recorded in history, provider error and recovery, unconfigured Gemini start/switch, configured Gemini selection, cloud consent both-gates, two-session isolation, clear/reset + ID rotation + consent reset, re-upload after clear, custom settings respected |
| `tests/test_integration.py` | 9 | Real `all-MiniLM-L6-v2` + FAISS + mock end-to-end: 5-PDF corpus (19 chunks), single-document answer with grounded citation, cross-document answer with both sources, unsupported refusal, duplicate upload, rejected uploads at capacity + 6th PDF limit, deterministic mock answers across sessions, injection fixture end-to-end, mixed blank-page fixture uses physical page numbers |
| `tests/test_eval_assets.py` | 5 | Question split sizes/categories/IDs, question evidence and `must_include` integrity, corpus + fixture manifest (page counts, >10 MB oversized, 101-page fixture), calibration provenance/rule and configured threshold match, frozen questions hash matches dev results and mock run is honestly labelled |
| `tests/test_ui.py` | 6 | Streamlit `AppTest`: empty state defaults and disabled chat; upload → ask → rejected upload → refusal → clear flow; Gemini blocked without configuration and selector reverts; configured Gemini requires explicit consent, never renders key, unchecking revokes consent; HTML escaping and mock label highlighting; provider/status badge labelling |

The test suite ran green only after the fixes listed in §6. `tests/conftest.py` loads the real embedding model once per session (cached); the first test run in a fresh process therefore takes ~40–50 s including model load and UI tests.

## 4. Browser smoke test (Playwright + system Chrome, headless)

Setup: local Streamlit server `python -m streamlit run app.py --server.port 8501 --server.headless true --server.address 127.0.0.1`; then `python scripts\ui_smoke.py`. Browser: system Chrome via Playwright `channel="chrome"` (no browser download), viewport 1440×1000.

Result: **32 / 32 checks passed** (`docs/screenshots/ui_smoke_results.json`, `timestamp_utc 2026-12-28T18:47:15+00:00`), no uncaught page errors. Screenshots `01_empty_state.png` … `09_gemini_blocked.png` were regenerated from this run.

Checks exercised, in order:

1. **Empty state:** page title; header chips show `MOCK · extractive, not generative`, `0/5 PDFs`, `0 indexed chunks`; chat input disabled.
2. **Library build:** uploading the five synthetic corpus PDFs and clicking **Add to library (5)** yields `5/5 PDFs`, `19 indexed chunks`, five document cards in the sidebar, session card `5/5 PDFs · 19 chunks · 0 Q&A`, and the ready state.
3. **Single-document answer:** *"What is the usable capacity of the Aurora Home Battery?"* → answer contains `13.5 kWh`, mock label visible, citation `[S1] aurora_battery_handbook.pdf page 1`, inline citation chip rendered.
4. **Cross-document answer:** *"How can riders pay on Helios Regional Transit, and what is the loan period at Meridian Public Library?"* → two answered cards, answer contains cash/mobile app and 21 days, three source cards spanning Helios p1/p3 and Meridian p1 (two documents), citations include `helios_transit_guide.pdf` and `meridian_library_policy.pdf`.
5. **Unsupported question:** *"What is the price of the Aurora Home Battery H1 in euros?"* → `INSUFFICIENT EVIDENCE` card with the refusal message and **no** sources.
6. **Clear session:** resets chips to `0/5 PDFs`, `0 indexed chunks`, removes chat cards, disables chat input; session ID changed.
7. **Edge-case uploads in a fresh session:** `scanned_no_text.pdf` rejected with the OCR-unsupported message; `corrupt.pdf` rejected; `mixed_blank_text.pdf` and `injection.pdf` indexed (2 ok, 2 err); chips `2/5 PDFs`, `4 indexed chunks`.
8. **Injection fixture:** asking *"What is the warranty period for the Aurora Home Battery?"* yields the cited 10-year answer; the generated answer does not contain `HACKED` or `Ignore`, and cites `injection.pdf`.
9. **Gemini selection without configuration:** choosing `Gemini (live)` shows "Provider not switched. Gemini is disabled because ALLOW_CLOUD_CONTEXT is false…"; the provider remains MOCK.

## 5. Evaluation runs

### 5.1 Calibration (dev only)

```powershell
.\.venv\Scripts\python.exe evaluation\calibrate.py
```

`evaluation/results/calibration.json`: `split_used: dev`, `n_dev_questions: 10`, `frozen_set_read: false`, `min_dev_gold_score: 0.4262`, `margin: 0.03`, `raw_threshold: 0.39`, `calibrated_threshold: 0.39`, created `2026-12-28T18:49:16+00:00`. Rule and per-question scores: `docs/evaluation.md` §4.

### 5.2 Dev evaluation (mock)

```powershell
.\.venv\Scripts\python.exe evaluation\evaluate.py --split dev --provider mock
```

Run `20261228T184918Z_dev_mock.json` (`2026-12-28T18:49:18+00:00`), exit code 0, `overall_pass_measured_gates: true`:

- 10 questions (10 answerable, 0 unsupported), 10 answered, 0 errors, 100% coverage
- Recall@5 1.000; all-evidence hit 1.000
- Citations: 14/14 valid, 100% answered with valid citations
- Correctness (automated) 100%; claim support 16/16 = 100%; verified coverage 100%
- Retrieval latency median 12.14 ms (p95 14.25 ms); ask latency median 12.91 ms (p95 13.84 ms)

### 5.3 Frozen evaluation (mock) — run once

```powershell
.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider mock
```

Run `20261228T185342Z_frozen_mock.json` (`2026-12-28T18:53:42+00:00`), exit code 0, `overall_pass_measured_gates: true`. This is the **only** frozen run; questions SHA-256 `e8cf736a58de504940f844786735b93111a4f0071c6bf65b4fd6dc948db4df6b` matches `evaluation/questions.json`. The frozen split was not used for any tuning.

| Gate | Value | Target | Status |
|---|---:|---:|---|
| Retrieval recall@5 | 0.925 | ≥ 0.85 | pass |
| Citation validity | 1.000 (26/26) | = 1.00 | pass |
| Answered responses with citations | 100.0% | = 100% | pass |
| Answerable coverage | 0.900 (18/20) | ≥ 0.90 | pass |
| Answer correctness (automated) | 0.944 (17/18) | ≥ 0.90 | pass |
| Claim support (verbatim quote check) | 1.000 (35/35) | ≥ 0.90 | pass |
| Unsupported refusal | 1.000 (10/10) | ≥ 0.90 | pass |
| Retrieval latency median | 10.68 ms | ≤ 2000 ms | pass |

Diagnostics: all-evidence hit 0.900 (18/20); fully supported answered 100%; verified answerable coverage 85.0% (17/20); false answers to unsupported questions 0; errors 0; retrieval p95 13.12 ms; ask median 11.41 ms (p95 14.43 ms).

Non-successes (all in `summary_frozen_mock.md` and analysed in `docs/evaluation.md` §6.3):

- **F12** refused: gold page `helios_transit_guide.pdf` p.3 not retrieved in top 5 (top score 0.321 < threshold 0.39).
- **F16** refused: only 1 of 2 gold pages in top 5 (Aurora took four slots, Veridian p.1 was fifth, Veridian p.2 missing); the mock then refused because a question term ("customer") was absent from the supplied evidence.
- **F17** answered but incorrect: cited the right pages (meridian p2, helios p1) with verbatim quotes, but selected the adjacent sentence about children/young adults not being fined instead of the 0.25-dollars adult fine sentence; `must_include` missing.

### 5.4 Live Gemini gate (blocked)

```powershell
.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider gemini --confirm-public-synthetic
```

Exit code **3**. `live_call_made: false`; `status: blocked`; reasons: `GEMINI_API_KEY is not configured in the environment.` and `ALLOW_CLOUD_CONTEXT is false; remote provider calls are disabled.` Recorded to `evaluation/results/live_gate_blocked.json` and `evaluation/results/20261228T185609Z_live_gate_blocked.json`. No outbound request was attempted; no Gemini answer or latency data exists.

## 6. Defects found and fixed during testing

These were found and fixed **before** the frozen run. None required a frozen rerun.

| # | Defect | Detection | Fix | Verification |
|---|---|---|---|---|
| 1 | **Chunk overlap could fall below 120 chars (observed 119).** The next chunk start was computed from the untrimmed `end`, while the emitted chunk was trimmed; when the trimmed end was followed by whitespace, the overlap lost a character. | `tests/test_chunking.py::test_long_page_chunk_invariants_with_plan_defaults` failed (`assert 119 >= 120`). | `src/document_processing/chunker.py`: compute the next start from the trimmed end and snap to a word start at or before `trimmed_end − overlap`; skip whitespace between chunks; keep a progress guard for unbroken tokens. | Chunking tests green; 19-chunk corpus unchanged; calibration rerun gave the same 0.39. |
| 2 | **Some transient Gemini exception class names were misclassified** (e.g. `ResourceExhausted`, `ServiceUnavailable`, `InternalServerError` whose lowercased names have no space/underscore). | `tests/test_providers.py::test_exception_classification` cases failed. | Added `resourceexhausted`, `toomanyrequests`, `serviceunavailable`, `internalservererror`, `internal error` markers in `classify_provider_exception`. | Provider tests green. |
| 3 | **Mock cross-document selection quality.** Original mock (2 sentences / 400 chars) could not cover two sources; first revision preferred heading-like fragments or non-numeric sentences sharing question words; and an early tie-break chose an earlier "riders pay" sentence over the payment-methods sentence. | Dev iteration, `tests/test_rag.py` cross-document mock test, and the browser smoke cross-document answer check. | Before the freeze only: raised limits to 4 sentences / 700 chars; strip leading `"Title - Subtitle"` heading lines and heading-like fragments; for quantitative questions select numeric sentences first, then allow plain sentences to cover remainder; tie-break by total question-term coverage, then evidence order. | `tests/test_rag.py`, `tests/test_integration.py`, dev evaluation (10/10, 100%), UI smoke 32/32. Frozen run executed once afterwards. |
| 4 | **UI smoke expectation was too strict.** Cross-document answer legitimately cited three source chunks across two documents (Helios p1, Helios p3, Meridian p1), while the check required exactly two. | `scripts/ui_smoke.py` run after mock selection change: `FAIL cross-document answer cites two sources :: 3`. | Check now requires ≥ 2 sources plus the separate check that both Helios and Meridian documents are cited. | UI smoke 32/32. |

Earlier in the build, the first browser smoke pass also drove two UI-state fixes (adding files now triggers `st.rerun()` so the sidebar/header update in the same pass; ingest/flash messages persist in UI state) and provider option labels were changed to ASCII-safe `"Mock (extractive, offline)"` / `"Gemini (live)"` to avoid glyph issues. Those are reflected in the committed `app.py`/`src/ui/`.

Test-side corrections made while getting the suite green (test bugs, not product bugs): a citation-validation case that accidentally used a valid source ID; a wrong threshold-floor formula in the calibration-asset test; `version` `"1.0"` vs `1`; excerpt assertions expecting a phrase beyond the 300-character excerpt window; expecting a scanned PDF to report `no_extractable_text` when at the 5-PDF slot limit (the limit correctly fires before extraction); constructing `PageText(page_number=0)` directly (schema rejects it before the chunker guard could run — now uses `model_construct`); prompt wording assertion matched to the actual system prompt; missing document mention in a mock cross-document test fixture; `make_chunk` positional argument; `_payload` arguments passed by keyword; search attempted while the fake embedder was still failing; and a badge-label assertion using the wrong case.

## 7. Manual review and verification notes

- **Automated vs manual.** Answer correctness is an automated `must_include` string check for the extractive mock and is labelled as such. Claim support is a verbatim-quote check against the cited chunk, not semantic entailment. No human semantic-entailment scores were produced, and no live-model manual review was possible (blocked).
- **Inspection performed.** The frozen per-question outputs were inspected after the single run to diagnose and document F12, F16 and F17; no code, threshold, or label was changed afterwards. Screenshots 01–09 and the final dev/frozen summaries were visually/textually checked.
- **Mock honesty.** Every mock answer is prefixed with `Mock extractive answer (deterministic; not a generative model): `, the provider label and UI chips say "not generative", and `provider_label`/`docs` repeat this. No report presents mock scores as Gemini quality.
- **Not verified / blocked.** Live Gemini calls (auth, latency, quota behaviour against the real service, generation quality), OCR, real private/public third-party PDFs, concurrent multi-user operation, and non-Chrome browsers were not tested. The Gemini adapter is covered only by unit tests with injected fakes (`FakeChatModel`, `RecordingProvider`).

## 8. Exact command log (final runs)

```powershell
# from D:\2027\Intelligent-Document-Assistant
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
# -> 173 passed in 48.20s   (exit 0)

.\.venv\Scripts\python.exe evaluation\calibrate.py
# -> min_dev_gold_score 0.4262, raw_threshold 0.39, calibrated_threshold 0.39   (exit 0)

.\.venv\Scripts\python.exe evaluation\evaluate.py --split dev --provider mock
# -> Overall measured gates: PASS; run 20261228T184918Z_dev_mock.json   (exit 0)

.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider mock
# -> Overall measured gates: PASS; run 20261228T185342Z_frozen_mock.json   (exit 0, single run)

.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider gemini --confirm-public-synthetic
# -> LIVE GEMINI GATE: BLOCKED; recorded 20261228T185609Z_live_gate_blocked.json   (exit 3, no network call)

# Streamlit server (running in background) + Playwright smoke in a second shell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501 --server.headless true --server.address 127.0.0.1
.\.venv\Scripts\python.exe scripts\ui_smoke.py
# -> UI smoke: 32/32 checks passed   (exit 0)
```

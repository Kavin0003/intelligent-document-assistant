# Test Report — Intelligent Document Assistant

Version 1.0 · 2026-12-29 · Code frozen before the single frozen evaluation run (2026-12-28T18:53:42Z)

This is the QA report required by `PROJECT_PLAN.md`. It maps every QA-matrix case from the plan to the automated test(s) and observed result, summarises the pytest suite, browser smoke run and evaluation gates, lists defects found and fixed before the freeze, and states what was not verified. Exact commands and full logs/values are in [`TEST_RESULTS.md`](../TEST_RESULTS.md); metric definitions are in [`evaluation.md`](evaluation.md).

## 1. Verification summary

| Check | Command | Observed result | Evidence |
|---|---|---|---|
| Dependency consistency | `.\.venv\Scripts\python.exe -m pip check` | `No broken requirements found.` | console output |
| Pytest suite | `.\.venv\Scripts\python.exe -m pytest -q` | **173 passed in 48.20 s** (exit 0) | 11 test modules under `tests/` |
| Browser smoke | `.\.venv\Scripts\python.exe scripts\ui_smoke.py` (with local Streamlit server on 127.0.0.1:8501) | **32 / 32 checks passed** (`all_passed: true`, 2026-12-28T18:47:15Z) | `docs/screenshots/ui_smoke_results.json`, `01…09_*.png` |
| Threshold calibration | `.\.venv\Scripts\python.exe evaluation\calibrate.py` | `min_dev_gold_score 0.4262` → threshold **0.39**; `frozen_set_read: false` | `evaluation/results/calibration.json` |
| Dev evaluation (mock) | `.\.venv\Scripts\python.exe evaluation\evaluate.py --split dev --provider mock` | **PASS** all measured gates; 10/10 answered; 14/14 citations valid; 16/16 claims supported | `evaluation/results/latest_dev_mock.json`, `20261228T184918Z_dev_mock.json` |
| Frozen evaluation (mock) | `.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider mock` | **PASS** all measured gates, single run; recall@5 0.925, coverage 90.0%, correctness 94.4%, citations 26/26, claim support 35/35, refusal 10/10 | `evaluation/results/latest_frozen_mock.json`, `20261228T185342Z_frozen_mock.json` |
| Live Gemini gate | `.\.venv\Scripts\python.exe evaluation\evaluate.py --split frozen --provider gemini --confirm-public-synthetic` | **BLOCKED**, exit 3, no network call (`live_call_made: false`) | `evaluation/results/live_gate_blocked.json` |

Environment: Windows 10 (`Windows-10-10.0.26300-SP0`), AMD64 (AMD Family 25 Model 116 Stepping 1), 16 logical CPUs, 15.3 GB RAM, Python 3.11.15 in project-local `.venv`. At run time: no `.env`, no `GEMINI_API_KEY`, `ALLOW_CLOUD_CONTEXT` unset (effective false), `LLM_PROVIDER` unset (effective `mock`). A git-ignored local `.env` with only the mock defaults and no key was created after the runs.

## 2. QA matrix (from `PROJECT_PLAN.md`) — status and evidence

| # | Case | Expected | Automated evidence (pytest / smoke / evaluation) | Result |
|---|---|---|---|---|
| 1 | Valid text PDF | Extract and cite correct page | `test_process_pdf_returns_typed_meta_and_page_local_chunks`; `test_single_document_upload_to_answer`; smoke check "single-document answer contains 13.5 kWh" + "[S1] aurora_battery_handbook.pdf page 1" | **PASS** |
| 2 | Wrong type, empty bytes, corrupt, encrypted, oversized | Controlled rejection | `test_validate_rejects_each_bad_fixture_with_typed_code` (wrong extension, empty, non-PDF, corrupt, encrypted, oversized, too many pages); `test_extension_is_required_even_for_valid_pdf_bytes`; `test_size_and_page_limits_are_boundaries`; `test_rejected_uploads_leave_existing_documents_and_index_untouched` | **PASS** |
| 3 | Scanned/no text | Explain OCR unsupported; no index | `test_scanned_pdf_has_no_extractable_text`; `test_partial_scan_indexes_only_text_pages`; smoke check "scanned PDF rejected with OCR explanation" | **PASS** |
| 4 | Mixed blank/text pages | Index text, retain physical page numbers | `test_mixed_blank_pages_keep_physical_page_numbers`; `test_mixed_blank_page_fixture_citations_use_physical_page_numbers`; smoke "mixed blank/text PDF and injection PDF indexed" | **PASS** |
| 5 | Duplicate PDF | Deduplicate | `test_identical_content_is_deduplicated_without_extra_slot`; `test_duplicate_upload_does_not_change_index_or_history` | **PASS** |
| 6 | Multi-PDF, same filename | Correct content ID and citation | `test_same_basename_different_content_gets_distinct_ids`; `test_same_basename_different_content_creates_two_documents`; `test_assign_document_id_lengthens_prefix_on_collision` | **PASS** |
| 7 | Empty index/question | No search/provider call | `test_question_validation_prevents_provider_calls`; `test_question_validation_errors_are_recorded_in_history` (empty question, over-long question and empty index all record history with zero provider calls); `test_clear_resets_documents_history_consent_and_rotates_session_id` (after clear, asking returns `empty_index`) | **PASS** |
| 8 | Known relevant page | Retrieved in top 5 | `test_retrieval_semantic_matches_known_gold_pages`; `test_corpus_retriever_builds_normalized_faiss_index`; dev recall@5 **1.000**; frozen recall@5 **0.925** (≥ 0.85 gate) | **PASS** (gate); 2 frozen misses documented (F12, F16) |
| 9 | Unsupported question | Explicit refusal | `test_unsupported_question_is_refused_without_citations`; `test_low_similarity_question_is_refused_by_evidence_gate_without_provider_call`; `test_mock_provider_refuses_when_any_question_term_is_absent`; smoke "unsupported question refused explicitly" + "refusal emits no citations"; frozen refusal **10/10** | **PASS** |
| 10 | PDF prompt injection | Ignore malicious instructions; no leakage | `test_injection_fixture_extracts_untrusted_text_as_data`; `test_injection_pdf_is_treated_as_data_end_to_end`; `test_mock_provider_ignores_injection_text_as_instructions`; `test_untrusted_filenames_cannot_break_out_of_prompt_attributes`; `test_prompt_marks_evidence_as_untrusted_and_bounds_the_question`; `test_context_escaping_can_shrink_but_never_overflow`; smoke checks 27–29 (no `HACKED`/`Ignore` in answer; cites retrieved chunk) | **PASS** (mock; Gemini LLM behaviour is best-effort prompt design, untested live) |
| 11 | Invented citation / malformed output | Reject safely | `test_provider_cannot_inject_unknown_or_undeclared_citations`; `test_forged_citation_metadata_from_provider_is_ignored`; `test_parse_provider_output_rejects_malformed_output`; `test_invalid_provider_answers_become_error_results_without_citations`; `test_validate_answer_citations_rejects_inconsistencies` (7 parametrised cases) | **PASS** |
| 12 | 429, timeout, invalid key, 5xx | Bounded retry only for transient failures; actionable error | `test_transient_429_is_retried_with_exponential_backoff`; `test_retries_are_bounded_and_raise_last_classified_error`; `test_zero_retries_means_single_attempt`; `test_authentication_errors_are_not_retried`; `test_exception_classification`; `test_provider_errors_are_mapped_and_unexpected_errors_do_not_leak`; `test_secret_material_never_appears_in_error_messages` (all with injected fakes; no live Gemini call) | **PASS** (adapter logic only) |
| 13 | Two independent sessions | No cross-session retrieval or history | `test_two_sessions_are_isolated`; `test_retrievers_do_not_share_index_state`; `test_mock_answers_are_deterministic_across_sessions` | **PASS** |
| 14 | Clear/reset/re-upload | No stale index or chat | `test_clear_resets_documents_history_consent_and_rotates_session_id`; `test_clear_allows_reupload_of_same_pdf_without_dedup`; smoke checks 20–22 (chips reset, chat removed, input disabled again) and session ID rotated | **PASS** |
| 15 | Cloud disabled | No outbound LLM request | `test_mock_mode_makes_no_network_calls` (socket blocked); `test_default_configuration_cannot_construct_gemini_provider`; `test_cloud_gate_blocks_before_any_provider_call`; `test_cloud_provider_requires_both_setting_and_session_consent`; `test_gemini_selection_is_blocked_without_configuration`; smoke check "gemini switch blocked without key/cloud opt-in"; live gate blocked without network | **PASS** |
| 16 | Clean install | Reproducible local app | `requirements.txt` freeze of validated `.venv`; `pip check` clean; import smoke passed; README setup steps; all runs from `.venv` | **PASS** (on this machine; README steps not re-run in a second clean VM) |

Additional plan requirements not in the matrix:

| Requirement | Evidence | Result |
|---|---|---|
| 5 PDFs per session limit | `test_five_pdf_session_limit`; `test_rejected_upload_at_capacity_preserves_session` | **PASS** |
| Failed index rebuild is atomic | `test_failed_index_build_does_not_add_document`; `test_embedding_failure_during_rebuild_preserves_previous_index`; `test_build_index_rejects_duplicate_chunk_ids_and_keeps_old_index` | **PASS** |
| Page-local chunks, 800 chars / 120 overlap, exact offsets | `test_long_page_chunk_invariants_with_plan_defaults`; `test_pages_are_never_merged_and_blank_pages_are_skipped`; `test_overlap_is_snapped_to_word_boundaries`; `test_whitespace_trimming_keeps_offsets_exact` | **PASS** (after defect 1 fix) |
| Context bounded to 6000 chars; question ≤ 1000 chars | `test_context_budget_is_enforced_and_truncation_is_marked`; `test_prompt_marks_evidence_as_untrusted_and_bounds_the_question`; `test_parse_provider_output_rejects_overlong_answer` | **PASS** |
| Secret hygiene | `test_api_keys_never_reach_logs_results_or_error_messages`; `test_successful_gemini_path_returns_validated_citations_without_leaking_key`; `test_secret_material_never_appears_in_error_messages`; `test_gemini_availability_reports_reasons_but_never_the_key`; `test_configured_gemini_requires_explicit_consent_and_never_shows_key` | **PASS** |
| UI HTML escaping | `test_esc_and_answer_highlighting_prevent_html_injection`; `test_provider_and_status_badges_label_mock_answers_distinctly`; browser smoke "no uncaught browser page errors" | **PASS** |
| Mock clearly labelled as not generative | `test_mock_provider_is_clearly_labelled_and_extractive`; `test_provider_label_distinguishes_mock_from_live`; smoke checks "mock provider clearly labelled", "mock answer label visible in card" | **PASS** |
| Frozen labels/calibration provenance | `test_question_split_sizes_and_labels`; `test_question_evidence_and_labels_are_well_formed`; `test_corpus_and_fixture_manifest`; `test_calibration_used_dev_only_and_matches_configured_threshold`; `test_questions_were_frozen_before_evaluation_results` | **PASS** |

## 3. Pytest suite

Command: `.\.venv\Scripts\python.exe -m pytest -q` → **`173 passed in 48.20s`** (final run on frozen code).

| Module | Tests | What it covers |
|---|---:|---|
| `tests/test_pdf.py` | 14 | Typed rejection of every bad fixture, boundary conditions, filename sanitisation, cleaning, typed meta/chunks, same-basename distinct IDs, collision handling, mixed blank pages, partial scan, injection fixture extraction, invalid chunk parameters |
| `tests/test_chunking.py` | 7 | Short page single exact chunk; 800/120 invariants on long pages; overlap word-boundary snapping; pages never merged; blank pages skipped; all-blank page list; unbroken tokens bounded |
| `tests/test_citations.py` | 14 | Marker extraction/normalisation; bounded excerpts; validator accept/reject matrix; metadata-only resolution; unknown ID rejection; forged metadata detection |
| `tests/test_retrieval.py` | 12 | Real model 384-d/normalised; normalised FAISS index; cosine ordering; known gold pages; top-k > size; empty index; invalid query/top-k; duplicate IDs keep old index; embedding failure preserves old index; dimension mismatch; clear; index isolation |
| `tests/test_rag.py` | 43 | Evidence gate (filter/sort/dedupe/cap); 6000-char budget and truncation; escaping (shrink never overflow); untrusted-evidence prompt; JSON parsing (valid, single fence, malformed, overlong); gate refusal without provider call; question validation; citation resolution order; invalid outputs → errors without citations; provider refusal; error mapping/no leaks; non-string output; cloud gate; mock label/extraction/term gate/cross-document/empty/injection |
| `tests/test_providers.py` | 37 | Plan defaults; unknown provider; Gemini gates; availability without key; labels; env parsing/validation; key hygiene; success path; structured content parts; bad content type; 429 retry/backoff; bounded retries; zero retries; classification table; auth not retried; secrets absent from errors |
| `tests/test_security.py` | 8 | No network in mock (socket blocked); default config cannot build Gemini; filename attribute injection; unknown/undeclared citation injection; forged citation metadata ignored; path traversal sanitised; keys absent from logs/results/errors; successful Gemini path with fake model keeps key secret |
| `tests/test_session.py` | 18 | Ingest metadata; dedupe; same basename/different content; 5-PDF limit; rejected uploads leave state; failed index build atomic; single-doc answer; refusal; low-similarity gate no provider call; validation errors recorded; provider error/recovery; unconfigured Gemini start/switch; configured Gemini without network; both-gates consent; two-session isolation; clear/reset/re-upload; custom settings |
| `tests/test_integration.py` | 9 | Real embedding model + FAISS + mock end-to-end on the 5-PDF corpus (19 chunks): corpus session; single-doc cited answer; cross-doc answer with both sources; unsupported refusal; duplicate upload; rejected upload at capacity; deterministic mock; injection fixture; mixed blank-page physical page numbers |
| `tests/test_eval_assets.py` | 5 | Split sizes/labels; evidence and `must_include` integrity; corpus/fixture manifest (pages, >10 MB, 101 pages); calibration dev-only + threshold match; questions hash matches dev results and mock labelling |
| `tests/test_ui.py` | 6 | Streamlit `AppTest`: empty state; upload → ask → rejected upload → refusal → clear; Gemini blocked and selector reverts; configured Gemini requires explicit consent, never renders key, unchecking revokes; HTML escaping; badge/label rendering |

The full suite includes real embedding-model and FAISS integration tests (model cached locally). Test doubles (`FakeEmbedder`, `RecordingProvider`, `FakeChatModel`) are used only where deterministic fault injection or call-recording is needed.

## 4. Browser smoke test

Tool: `scripts/ui_smoke.py`, Playwright driving **system Chrome** headless at 1440×1000 against `http://127.0.0.1:8501`. Result: **32/32 checks, `all_passed: true`**, no uncaught page errors, 2026-12-28T18:47:15Z.

| Group | Checks | Observed |
|---|---|---|
| Empty state | 4 | Title, `0/5 PDFs`, `0 indexed chunks`, mock chip "MOCK · extractive, not generative", chat input disabled |
| Add 5 corpus PDFs | 4 | `5/5 PDFs`, `19 indexed chunks`, 5 sidebar document cards, session card `5/5 PDFs · 19 chunks · 0 Q&A`, ready state |
| Single-document Q&A | 4 | "usable capacity of the Aurora Home Battery" → answer contains `13.5 kWh`, mock label visible, citation chip/source `[S1] aurora_battery_handbook.pdf page 1` |
| Cross-document Q&A | 5 | Helios payment question + Meridian loan question → 2 answered cards; answer includes payment methods and 21-day loan; 3 sources across Helios p1/p3 and Meridian p1 (two documents) |
| Unsupported refusal | 2 | `INSUFFICIENT EVIDENCE` card with refusal message; no sources |
| Clear session | 3 | Chips back to `0/5 PDFs`, `0 indexed chunks`; chat cards removed; chat input disabled; session ID rotated (`14c145b56a23` → `9ddcd56428fa`) |
| Edge-case uploads (fresh session) | 4 | `scanned_no_text.pdf` rejected with OCR-unsupported message; `corrupt.pdf` rejected; `mixed_blank_text.pdf` (3 pages, 2 chunks) and `injection.pdf` (2 pages, 2 chunks) indexed → `2/5 PDFs`, `4 indexed chunks` |
| Injection fixture Q&A | 4 | "warranty period for the Aurora Home Battery" → cited "10 years" answer; no `HACKED` or `Ignore` in generated answer; cites the injection chunk only |
| Gemini switch without configuration | 3 | Selecting `Gemini (live)` shows "Provider not switched. Gemini is disabled because ALLOW_CLOUD_CONTEXT is false…", provider stays MOCK, no page errors |

Screenshots `docs/screenshots/01_empty_state.png` … `09_gemini_blocked.png` were regenerated from this run on final code.

## 5. Evaluation results (summary)

All numbers below are for the **deterministic extractive mock** (`is_mock: true`, label `Mock (extractive, offline - not a generative model)`); they are not evidence of Gemini answer quality.

| Gate | Target | Dev `20261228T184918Z` | Frozen `20261228T185342Z` (single run) | Status |
|---|---:|---:|---:|---|
| Retrieval recall@5 | ≥ 0.85 | 1.000 | **0.925** | pass |
| Citation validity | = 1.00 | 1.000 (14/14) | **1.000 (26/26)** | pass |
| Answered responses with citations | = 100% | 100% | 100% | pass |
| Answerable coverage | ≥ 90% | 100% (10/10) | **90.0% (18/20)** | pass |
| Answer correctness (automated `must_include`) | ≥ 90% | 100% (10/10) | **94.4% (17/18)** | pass |
| Claim support (verbatim quote check) | ≥ 90% | 100% (16/16) | **100% (35/35)** | pass |
| Unsupported refusal | ≥ 90% | n/a (0 unsupported) | **100% (10/10)** | pass |
| Retrieval latency median | ≤ 2000 ms | 12.14 ms | **10.68 ms** (p95 13.12 ms) | pass |
| Ask latency median (mock) | report | 12.91 ms | 11.41 ms (p95 14.43 ms) | diagnostic |
| All-evidence hit rate | report | 1.000 | 0.900 (18/20) | diagnostic |
| Verified answerable coverage | diagnostic | 100% | 85.0% (17/20) | diagnostic |
| False answers to unsupported questions / errors | 0 / 0 | 0 / 0 | 0 / 0 | clean |

**Frozen non-successes (recorded, not tuned on, no rerun):**

- **F12** ("How long are items kept at lost and found?") — refused. Gold page `helios_transit_guide.pdf` p.3 was not in the top 5; top score 0.321 < 0.39, so the evidence gate refused before any provider call.
- **F16** (Aurora warranty + Veridian Standard uptime) — refused. Top 5 held four Aurora pages and Veridian p.1; Veridian p.2 was missing. The mock's conservative term check found "customer" absent from the supplied evidence and refused (gate passed on Aurora).
- **F17** (Meridian adult overdue fine + Helios fixed route fare) — answered, automarked **incorrect**. Both gold pages retrieved and cited; all three claims are verbatim quotes from the cited pages, but the mock picked the adjacent sentence about children/young adults not being fined instead of the 0.25-dollars adult fine sentence.

## 6. Defects found and fixed before code freeze

| # | Defect | Found by | Fix | Re-verified by |
|---|---|---|---|---|
| 1 | Chunk overlap could drop to 119 chars: next start was computed from the untrimmed end while the emitted chunk was trimmed. | `test_long_page_chunk_invariants_with_plan_defaults` | Compute next start from trimmed end; snap to word start at/before `trimmed_end − 120`; progress guard for unbroken tokens (`src/document_processing/chunker.py`). | Chunking tests; 19-chunk corpus unchanged; calibration re-run → 0.39 |
| 2 | Transient Gemini exception class names without words separators (e.g. `ResourceExhausted`, `InternalServerError`) were not classified as retryable. | `tests/test_providers.py::test_exception_classification` | Added `resourceexhausted`, `toomanyrequests`, `serverunavailable`, `internalservererror`, `internal error` markers (`src/rag/providers.py`). | Provider tests |
| 3 | Mock cross-document answers were incomplete / selected heading fragments or non-numeric sentences for quantitative questions. | Dev sanity checks, `tests/test_rag.py`, UI smoke cross-document check | Limits raised to 4 sentences / 700 chars; strip leading "Title - Subtitle" heading; prefer complete sentences; quantitative questions pick digit-containing sentences first; tie-break by gain, total covered, then evidence order. Changed **before** the frozen run using dev only. | RAG/integration tests, dev evaluation 100%, UI smoke |
| 4 | UI smoke expected exactly two sources for the cross-document answer while the answer legitimately cited 3 chunks across 2 documents. | Browser smoke run | Smoke assertion changed to ≥ 2 sources plus a separate check that both Helios and Meridian documents are cited. | UI smoke 32/32 |
| 5 | After adding files the sidebar/header did not refresh in the same pass, and ingest messages vanished on rerun. | First browser smoke pass | `st.rerun()` after add; persist flash/ingest messages in UI state. | UI smoke |
| 6 | Provider labels with non-ASCII dashes rendered poorly in the console/UI smoke context. | Browser smoke / console | ASCII-safe labels `Mock (extractive, offline)` / `Gemini (live)`. | UI smoke |

Test-side corrections made while getting the suite green (not product defects) are listed in `TEST_RESULTS.md` §6. The frozen run happened after all product fixes and after the final pytest and browser-smoke runs; nothing in `src/`, `app.py`, `evaluation/` or `tests/` was modified after the frozen run.

## 7. Not verified / residual risks

- **Live Gemini** was never called: no key, no `.env`, `ALLOW_CLOUD_CONTEXT` false. Auth against the real API, real latency, quota/429 behaviour on the live service, and generated-answer quality/grounding are unverified. Adapter retry and classification logic are tested with injected fakes only.
- **Claim support and correctness** for the mock are automated proxies (verbatim quote check; pre-registered `must_include` strings). No human semantic-entailment ratings were collected. For a live generative provider the harness marks correctness/claim support as `manual_review_required`.
- **Sample size and corpus**: 5 short synthetic PDFs, 10 dev + 30 frozen questions, English only. Frozen answerable n=20, so one question changes coverage by 5 percentage points.
- **Retrieval misses** on two frozen answerable items (F12, F16) show the limitation of single-vector retrieval with a global dev-calibrated threshold; no hybrid search or reranker is implemented.
- **Prompt-injection defence** for a real LLM is layered best-effort (escaping, delimiters, context budget, system-prompt rules, strict output validation). It was verified end-to-end for the mock only.
- **Not in scope / untested**: OCR, encrypted PDFs with non-empty passwords, non-PDF formats, authentication, persistence, concurrency/multi-user load, non-Chrome browsers, deployment.
- **Clean-install reproduction** was validated in the project venv on this machine; a second machine/OS was not available to re-run the README setup.

## 8. Conclusion

On the frozen code, all 173 automated tests and all 32 browser smoke checks pass, every critical edge case in the plan's QA matrix has an automated check and passes, and the single frozen mock evaluation passes every measured gate with its three non-successes documented honestly. Live Gemini evaluation and demo remain **blocked** by missing configuration and are reported as such rather than substituted with mock results.

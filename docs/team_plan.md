# Team Plan and Ownership

This document maps the proposed ownership in `PROJECT_PLAN.md` to the modules that actually exist, records how the work was really done, and gives each proposed owner a handoff sheet for presenting and maintaining their module.

## 1. Honest provenance

`PROJECT_PLAN.md` proposes a four-person team (Maha, Poorvisha, Srinithi, Kavin Anand) with a seven-day sprint and a branch/PR workflow. **That team process was not what happened.** The complete MVP in this repository was implemented in a single working session for **Kavin Anand** (with AI coding assistance), and every local Git commit is authored by that session. No code, tests or documentation written by Maha, Poorvisha or Srinithi is claimed or implied.

The proposed ownership below is therefore a **maintenance and presentation map**, not a claim of authorship:

- it shows which part of the implemented system corresponds to each proposed module;
- it lets a real team split review, presentation and follow-up work along the original plan boundaries;
- if the team adopts this codebase, each owner should review their module before presenting it as their own and record any changes they make in Git.

## 2. Module ownership map

| Proposed owner | Plan module | Files implementing it | Tests covering it | Docs to read first |
|---|---|---|---|---|
| **Maha** (team lead) | Streamlit UI, session isolation, integration, release coordination | `app.py`, `src/ui/session.py`, `src/ui/components.py`, `src/session.py`, `.streamlit/config.toml` | `tests/test_ui.py` (6), `tests/test_session.py` (18), UI smoke `scripts/ui_smoke.py` | `README.md` §2/§6, `docs/architecture.md` §7–8, `docs/demo_script.md` |
| **Poorvisha** | PDF validation, extraction, cleaning, page-preserving chunking, metadata | `src/document_processing/validator.py`, `extractor.py`, `chunker.py`, `processor.py`, `src/schemas.py` | `tests/test_pdf.py` (14), `tests/test_chunking.py` (7), `tests/test_integration.py` (ingestion cases) | `docs/architecture.md` §3–4, `TEST_RESULTS.md` §6 defect 1 |
| **Srinithi** | Local embeddings, FAISS, retrieval evaluation | `src/retrieval/embeddings.py`, `vector_store.py`, `evaluation/calibrate.py`, `evaluation/evaluate.py` (retrieval metrics) | `tests/test_retrieval.py` (12), `tests/test_eval_assets.py` (5), `tests/test_integration.py` (retrieval cases) | `docs/architecture.md` §5, `docs/evaluation.md` §4–5 |
| **Kavin Anand** | Provider adapter (Gemini/mock), grounding, structured responses, citations, refusal, security, generation evaluation | `src/rag/{prompts,providers,pipeline,citations}.py`, `src/config.py`, `src/errors.py`, `evaluation/evaluate.py`, `evaluation/questions.json` | `tests/test_rag.py` (43), `tests/test_providers.py` (37), `tests/test_citations.py` (14), `tests/test_security.py` (8) | `docs/architecture.md` §6, §9–10, §13; `docs/evaluation.md` |

Shared contracts (`src/schemas.py`, `src/config.py`, `src/errors.py`) were listed in the plan as requiring agreement from affected owners. Since a single session implemented them, any real team should review every shared-contract change together (`CODEOWNERS`-style rule: all four approve changes to those three files).

## 3. Planned vs actual delivery (seven-day sprint in the brief)

| Plan day | Planned focus | What is true in this repository |
|---|---|---|
| Day 1 | Scope, contracts, clean env, corpus feasibility, FAISS smoke, provider check | Done: plan copied, schemas/contracts, clean `.venv` with pinned deps, synthetic corpus and labels, embedding/FAISS smoke. **Provider check: live Gemini blocked (no key; cloud off).** |
| Day 2 | Uploader/state, validation/extraction/cleaning, embeddings/index, adapters/prompts/parsing | Done: all modules implemented and unit-tested. |
| Day 3 | Chat/sources/reset, chunking/dedupe/scanned, top-k/multi-PDF, gate/citations/refusal/errors | Done: integrated pipeline and tests. |
| Day 4 | Connect layers, cloud consent, edge cases, tune on dev, injection tests | Done in one session: integration, consent gate, dev calibration (threshold 0.39), injection tests. Feature freeze before frozen run. |
| Day 5 | E2E integration and fixes | Done: upload → cited answer flow, UI smoke, defect fixes (chunk overlap, Gemini exception names, mock selection). |
| Day 6 | UI/isolation QA, README, PDF QA, frozen retrieval benchmark, grounding/security QA, measured results, docs drafts | Done: browser smoke 32/32, 173 pytest tests, **single frozen run PASS**, docs written. |
| Day 7 | Clean run, final report/PPT/demo | Done in the same session: clean verification, presentation and report generated from measured artefacts. |

The dates in the brief (29 Dec 2026 – 4 Jan 2027) are the planned sprint window. The implementation and recorded runs were completed on 2026-12-28/29; the frozen corpus and labels were fixed before any evaluation run.

## 4. Collaboration workflow for a real team

The plan's Git workflow was not used with teammates (the repository was pushed to a private GitHub remote only after the MVP was completed, for backup and handoff). If the team continues this project, the following keeps the plan's intent:

1. Create a private remote (not done here) and push `main`; protect `main`.
2. Branch per module: `feature/pdf-processing`, `feature/retrieval`, `feature/rag`, `feature/streamlit-ui` — all already present in `main` as initial implementation, so use `fix/*` or `feat/*` branches from here on.
3. One reviewer per PR as in the plan (Poorvisha ↔ Srinithi, Srinithi ↔ Kavin, Kavin ↔ Maha, Maha ↔ Poorvisha); shared-contract changes need all affected owners.
4. Every PR states scope, tests run with counts, known issues, and confirms no secrets, no `.env`, no private PDFs. `git diff --cached` and CI-like local checks (`pytest -q`, `pip check`) before merge.
5. Keep the frozen split frozen. If code changes, publish a new held-out split; do not re-run the existing frozen set as a release gate after tuning on it.

## 5. Handoff sheets (for presenting each module)

### 5.1 Chair / integration lead — Maha (proposed)

- **One-line summary:** one `AssistantSession` per browser session owns documents, chunks, FAISS index, chat history and cloud consent; the Streamlit UI renders only from that object; `Clear session` drops references and rotates the session ID.
- **Files:** `app.py`, `src/ui/components.py`, `src/ui/session.py`, `src/session.py`.
- **Demo:** run the app, upload five corpus PDFs in one batch, ask a question, show sources and badges, press Clear session, show chips reset and session ID changed.
- **Tests to quote:** `test_two_sessions_are_isolated`, `test_clear_resets_documents_history_consent_and_rotates_session_id`, `tests/test_ui.py`, browser smoke 32/32.
- **Be honest about:** clearing drops references (not forensic erasure); no authentication or persistence; no real multi-user load test.

### 5.2 PDF pipeline — Poorvisha (proposed)

- **One-line summary:** validate cheaply first, deduplicate by SHA-256, extract per physical page with `pypdf`, clean deterministically, and cut page-local 800/120-character chunks whose text is an exact slice of the cleaned page.
- **Files:** `src/document_processing/*`, `src/schemas.py`.
- **Demo:** upload `scanned_no_text.pdf`, `corrupt.pdf`, `mixed_blank_text.pdf` with the UI; or show `tests/test_pdf.py` and `tests/test_chunking.py`.
- **Tests to quote:** 14 PDF tests + 7 chunking tests; overlap invariant fixed at ≥120 after a real test failure (see `TEST_RESULTS.md` §6).
- **Be honest about:** no OCR; heuristic validation not exhaustive against adversarial PDFs; blank pages are kept in the page list but produce no chunks so physical page numbers stay truthful.

### 5.3 Retrieval — Srinithi (proposed)

- **One-line summary:** `all-MiniLM-L6-v2` (384-d, L2-normalised) + exact FAISS `IndexFlatIP` rebuilt atomically per session; threshold 0.39 calibrated on dev only.
- **Files:** `src/retrieval/*`, `evaluation/calibrate.py`, `evaluation/evaluate.py`.
- **Demo:** show `evaluation/results/calibration.json` (dev-only, `frozen_set_read: false`) and frozen recall@5 0.925 / all-evidence hit 0.900.
- **Tests to quote:** `tests/test_retrieval.py` (12) including `test_embedding_failure_during_rebuild_preserves_previous_index` and `test_retrievers_do_not_share_index_state`, plus `tests/test_integration.py` (cross-document retrieval).
- **Be honest about:** single-vector dense retrieval only, no hybrid/reranker; F12 missed top-5; F16 second gold page fell outside top-5; n=20 answerable frozen items is small.

### 5.4 RAG, providers, security — Kavin Anand (proposed)

- **One-line summary:** gate before generation; bound and escape untrusted evidence; strict JSON output; `[S#]` citations validated and resolved only from retrieved metadata; explicit refusal; mock is deterministic extractive and labelled so; Gemini is opt-in and gated.
- **Files:** `src/rag/*`, `src/config.py`, `src/errors.py`, `evaluation/evaluate.py`, `evaluation/questions.json`.
- **Demo:** show dev/frozen claim support (16/16, 35/35), citation validity (14/14, 26/26), refusal 10/10, the injection fixture answer, and the blocked live-Gemini gate JSON.
- **Tests to quote:** `test_cloud_gate_blocks_before_any_provider_call`, `test_mock_mode_makes_no_network_calls`, `test_injection_pdf_is_treated_as_data_end_to_end`, `test_forged_citation_metadata_from_provider_is_ignored`, `test_api_keys_never_reach_logs_results_or_error_messages`, plus `tests/test_providers.py` retry/classification table.
- **Be honest about:** no live Gemini call was made (no key); mock claim support is verbatim quoting, not semantic entailment; F17 picked an adjacent wrong sentence; prompt-injection defence for a real LLM is best-effort, not a guarantee.

## 6. Definition of done used for this repository

- [x] Code runs locally from a clean project venv with pinned `requirements.txt`; `pip check` clean.
- [x] 173 pytest tests pass; 32/32 browser smoke checks pass; screenshots regenerated from final code.
- [x] Corpus and 40 labels fixed before runs; dev-only calibration recorded; frozen set run exactly once with results and failures recorded.
- [x] Live Gemini gate attempted and recorded as BLOCKED without a network call; mock mode clearly labelled everywhere.
- [x] README, architecture, evaluation, test report, demo script, team plan, PPTX and PDF report use measured values only.
- [x] No secrets, no tracked `.env` (the local `.env` is git-ignored and has no key), no private PDFs, no public repository or deployment (the completed MVP is in a private GitHub repository).

## 7. Open decisions for the team (if continued)

1. Decide whether to use the proposed roles/branches for future work or a different split; record it in this file.
2. Decide whether to obtain a free-tier Gemini key for a controlled live evaluation on the synthetic corpus (requires explicit approval and cloud opt-in).
3. Decide whether post-freeze improvements (per-document retrieval diversity, hybrid search, semantic judge) justify a fresh held-out question set.
4. Decide whether persistence/authentication is in scope; the current MVP deliberately keeps everything in per-session memory.

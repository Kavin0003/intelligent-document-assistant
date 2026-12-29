# Status — Intelligent Document Assistant

Last updated: 2026-12-29 (local) · Phase: **MVP complete; code frozen; final verification done** · Live Gemini: **BLOCKED (not configured; no network call made)**

This file is the running checkpoint log for the build. It records what exists, what was actually verified, what is blocked, and what remains. `TEST_RESULTS.md` holds the detailed test/evaluation evidence; `evaluation/results/` holds the machine-readable artefacts.

## 1. Current state at a glance

| Area | State | Evidence |
|---|---|---|
| Project-local venv (Python 3.11.15) and pinned dependencies | Done | `requirements.txt` (114 distributions from `pip freeze`), `requirements.in`, `pip check` → `No broken requirements found.` |
| Core config, schemas, errors | Done | `src/config.py`, `src/schemas.py`, `src/errors.py` |
| PDF pipeline (validate, extract, clean, chunk, metadata) | Done | `src/document_processing/{validator,extractor,chunker,processor}.py`; 14 + 7 tests |
| Local retrieval (MiniLM-L6-v2 + FAISS IndexFlatIP) | Done | `src/retrieval/{embeddings,vector_store}.py`; 12 tests |
| RAG (gate, prompts, mock + Gemini adapters, validation, citations) | Done (Gemini unit-tested with fakes only) | `src/rag/{prompts,providers,pipeline,citations}.py`; 43 + 37 + 14 + 8 tests |
| Session isolation / reset | Done | `src/session.py`; 18 tests + UI smoke checks |
| Streamlit UI | Done and browser-smoke verified | `app.py`, `src/ui/`, `.streamlit/config.toml`; Playwright 32/32 |
| Synthetic corpus + questions | Done and frozen | `samples/synthetic/` (5 PDFs, 13 fixture files), `evaluation/questions.json` (10 dev + 30 frozen) |
| Threshold calibration (dev only) | Done | `evaluation/results/calibration.json` → 0.39 |
| Dev evaluation (mock) | Done — PASS | `evaluation/results/20261228T184918Z_dev_mock.json`, `latest_dev_mock.json`, `summary_dev_mock.md` |
| Frozen evaluation (mock) | Done — PASS, **run exactly once** | `evaluation/results/20261228T185342Z_frozen_mock.json`, `latest_frozen_mock.json`, `summary_frozen_mock.md` |
| Live Gemini evaluation gate | **BLOCKED** (expected in this environment) | `evaluation/results/live_gate_blocked.json`, `20261228T185609Z_live_gate_blocked.json`; exit 3; `live_call_made: false` |
| Pytest suite | 173 passed in 48.20 s | `tests/` (11 modules + helpers/conftest) |
| Browser smoke test | 32/32 checks passed | `docs/screenshots/ui_smoke_results.json` + screenshots 01–09 |
| Documentation | Complete | `README.md`, `TEST_RESULTS.md`, `docs/{architecture,evaluation,test_report,demo_script,team_plan,presentation_content}.md`, `docs/presentation.pptx`, `docs/project_report.pdf` |
| Git | Local repository with commits on `main`; pushed to private GitHub remote `origin` (`Kavin0003/intelligent-document-assistant`) after completion | `git log`, `git remote -v` |
| Live Gemini demo / live metrics | Not available | See §4 |

## 2. Frozen-code declaration

The application code under `src/`, `app.py`, `evaluation/` and `tests/` was effectively frozen before the single frozen evaluation run at **2026-12-28T18:53:42Z**. After that run:

- no code, threshold, prompt, mock heuristic, label or corpus file was changed;
- the per-question outputs were inspected only to diagnose and document the three non-successes (F12 refusal, F16 refusal, F17 answered-but-incorrect);
- documentation and artefact-generation scripts were added, but they do not change runtime behaviour.

Frozen run count: **1**. If a future bug fix changes behaviour, it must be recorded transparently here and in `TEST_RESULTS.md` with a fresh frozen run and an explanation; do not tune on the frozen split.

## 3. What was verified (final code)

- `pip check` → no broken requirements; import smoke of the pinned stack passed.
- `pytest -q` → **173 passed in 48.20 s** (unit, security, session isolation, real embedding integration, Streamlit `AppTest`, evaluation-asset checks).
- Headless system-Chrome smoke against the running app → **32/32 checks**, no uncaught page errors; screenshots regenerated from final code.
- Dev mock evaluation → all measured gates PASS (10/10 answered, 100% correct, 14/14 citations valid, 16/16 claims supported).
- Frozen mock evaluation → all measured gates PASS: recall@5 0.925, all-evidence hit 0.900, coverage 90.0% (18/20), correctness 94.4% (17/18), claim support 35/35, citation validity 26/26, unsupported refusal 10/10, retrieval median 10.68 ms, ask median 11.41 ms, errors 0.
- Live Gemini gate → BLOCKED, exit code 3, no network call, reasons recorded.

Full commands, counts, defect log and honest caveats: `TEST_RESULTS.md`.

## 4. Blocked / not verified

| Item | Status | Honest note |
|---|---|---|
| Live Gemini evaluation | BLOCKED | `GEMINI_API_KEY` is absent; the local git-ignored `.env` (created after the evaluation runs, for local mock defaults) contains no key and sets `ALLOW_CLOUD_CONTEXT=false`. The live gate refuses before any provider call and writes `live_gate_blocked.json`. |
| Live Gemini adapter against the real API | Not verified live | `GeminiProvider`, retry/backoff and error classification are covered only by unit tests with injected fakes (`FakeChatModel`, `RecordingProvider`). Real latency, quota behaviour and answer quality are unmeasured. |
| Real generative answer quality | Not measured | All recorded scores are for the deterministic extractive mock. The mock is not an LLM and its metrics are not evidence of Gemini quality. |
| OCR, private/public third-party PDFs, other formats, auth, persistence, reranking | Out of MVP scope | Scanned PDFs are rejected with an explicit OCR-unsupported message. |
| Multi-user / concurrent load, non-Chrome browsers | Not tested | Local single-process MVP; browser smoke uses system Chrome via Playwright. |

## 5. Checkpoint log

| When (UTC) | Checkpoint |
|---|---|
| 2026-12-28 (build) | Spec copied and hash-verified; project venv created (Python 3.11.15); dependencies installed and validated; embedding model cached; corpus + questions written with labels frozen before runs. |
| 2026-12-28 (build) | Core modules, UI, evaluation scripts and tests implemented; defects fixed before freeze: chunk-overlap trimming (119 → ≥120), transient Gemini exception class-name classification, mock cross-document/quantitative selection, UI smoke source-count expectation. Test-side corrections listed in `TEST_RESULTS.md` §6. |
| 2026-12-28T18:47:15Z | Playwright browser smoke: 32/32 checks passed; screenshots 01–09 saved in `docs/screenshots/`; Streamlit smoke server stopped afterwards. |
| 2026-12-28T18:49:16Z | Dev-only threshold calibration re-run on final chunker: `min_dev_gold_score 0.4262`, margin 0.03, calibrated threshold **0.39**; `frozen_set_read: false`. |
| 2026-12-28T18:49:18Z | Dev mock evaluation on final code: PASS (10/10 answered; 14/14 citations; 16/16 claims). |
| 2026-12-28 (final pytest) | `pytest -q` → **173 passed in 48.20 s** on frozen code. |
| 2026-12-28T18:53:42Z | **Frozen mock evaluation, single run**: PASS all measured gates (recall@5 0.925, coverage 90.0%, correctness 94.4%, claim support 35/35, citations 26/26, refusal 10/10). Non-successes documented: F12, F16, F17. No rerun. |
| 2026-12-28T18:56:09Z | Live Gemini gate run with `--confirm-public-synthetic`: **BLOCKED**, exit 3, `live_call_made: false`; recorded in `evaluation/results/live_gate_blocked.json`. |
| 2026-12-29 | Root files (`requirements.txt`, `.env.example`, `.gitignore`, `README.md`, `TEST_RESULTS.md`, this file) and documentation artefacts (`docs/*`, PPTX, PDF report) written; local git repository initialised and committed; final consistency check done. |

## 6. Repository hygiene and privacy posture

- No real credentials anywhere: `GEMINI_API_KEY` was never present; tests use clearly fake values only. `.env` is git-ignored; `.env.example` has blank values.
- `.venv/`, caches, generated indexes and private samples are git-ignored. The cached Hugging Face embedding model lives outside the repository and is not committed.
- Only synthetic PDFs generated by `evaluation/build_corpus.py` are in `samples/synthetic/`. No private or third-party PDFs were used.
- No public deployment, no outbound Gemini call, no external message. The completed repository was pushed to a private GitHub remote at the owner's request.

## 7. Next steps (post-MVP, only if requested)

1. To unblock live Gemini: copy `.env.example` to `.env`, set a free-tier `GEMINI_API_KEY`, set `ALLOW_CLOUD_CONTEXT=true`, run the live gate/evaluation on the synthetic corpus only, and manually review generated answers (the harness marks correctness/claim support as manual-review for non-mock providers).
2. If behaviour changes after review, treat the frozen set as spent: record the change transparently, create a fresh held-out split, and report both.
3. Optional improvements not implemented here: hybrid lexical + dense retrieval or reranking, per-document retrieval diversity for cross-document questions, semantic-entailment judging, OCR, persistence/authentication.

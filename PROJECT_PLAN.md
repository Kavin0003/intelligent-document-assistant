# Intelligent Document Assistant — Context-Aware PDF Question Answering System

Version 1.0 | Planning only | 29 Dec 2026–4 Jan 2027 | One seven-day Scrum sprint

## Goal and scope
Build a local-first Streamlit RAG prototype for natural-language questions over multiple text PDFs, with verifiable page citations and refusal when evidence is insufficient. Separate from ProofDiag-AI. No implementation, repository creation, deployment or external messages authorized by this plan. OCR, multilingual support, reranking, authentication, other formats, local generative LLMs and persistent stores are post-MVP. No paid API required.

## Ownership
- Maha (proposed module 4): team lead, Streamlit, session isolation, integration, release coordination.
- Poorvisha (proposed module 1): PDF validation, extraction, cleaning, page-preserving chunking, metadata.
- Srinithi (proposed module 2): local embeddings, FAISS, retrieval evaluation.
- Kavin Anand (recommended module 3): configurable Gemini/mock provider, grounding, structured responses, citations, refusal, security and generation evaluation.
Each owner writes tests, documentation and presents their module. Confirm proposed assignments on Day 1.

## Architecture and contracts
PDF bytes → validate → extract per page → clean → chunk → normalized local embeddings → session-specific FAISS index. Question → embedding → top-k retrieval → evidence gate → bounded prompt → provider → validate response → map citations → UI.

Shared Pydantic models (field:type):
- DocumentMeta: document_id:str, filename:str, page_count:int, content_hash:str.
- PageText: document_id:str, page_number:int, text:str.
- Chunk: chunk_id:str, document_id:str, filename:str, page_number:int, text:str, start_offset:int, end_offset:int.
- RetrievedChunk: chunk:Chunk, score:float.
- Citation: chunk_id:str, document_id:str, filename:str, page_number:int, excerpt:str.
- AnswerResult: status:Literal[answered, insufficient_evidence, error], answer:str, citations:list[Citation], error_code:str|None.

Interfaces: process_pdf(bytes, filename) -> tuple[DocumentMeta,list[Chunk]]; DocumentRetriever.build_index(list[Chunk])->None; search(question:str,top_k:int=5)->list[RetrievedChunk]; clear()->None; LLMProvider.generate(system_prompt:str,user_prompt:str)->str; generate_answer(question:str,evidence:list[RetrievedChunk],provider:LLMProvider)->AnswerResult.

Use content hash IDs with collision checks and deduplication, physical one-based page numbers, page-local chunk IDs and cleaned-text offsets. Never span pages. LLM returns answer, status and evidence IDs (S1 etc.); resolve IDs against retrieved metadata, reject unknown or missing citations. Manual entailment review is still required. Treat PDF text as untrusted data, never as instructions. No relevant evidence means no cloud call. Mock is explicitly labeled, not a generative model.

Defaults: Python 3.11; all-MiniLM-L6-v2 (384 dimensions); normalized FAISS IndexFlatIP; 800-character chunks, 120 overlap, k=5, 6000-character context, 5 PDFs/session, 10 MB and 100 pages/PDF, 1000-character question. Calibrate threshold on development questions only. These are proposed defaults, not measured optima.

## Stack and setup
Python, Streamlit, PyPDF, Sentence Transformers, FAISS CPU, LangChain, langchain-text-splitters, langchain-google-genai, Pydantic, python-dotenv, numpy, pytest. Install in clean venv on Day 1, pip check, import smoke tests, model download and FAISS smoke search, then freeze validated versions into requirements.txt. Verify Gemini free access and model availability; do not enable billing. Default LLM_PROVIDER=mock, ALLOW_CLOUD_CONTEXT=false; GEMINI_API_KEY and GEMINI_MODEL configured locally. Use only controlled public/synthetic corpus for cloud tests. Never send real private PDFs. Ignore .env, .venv, caches, private samples and generated indexes in Git. No secret logging. Keep documents, index and chat in session state; only read-only embedding model globally cached. Clear session removes references; no claim of forensic erasure. Bound retries and show errors.

## Folder layout
```
app.py
README.md
PROJECT_PLAN.md
requirements.in
requirements.txt
.env.example
.gitignore
src/{schemas.py,config.py,errors.py}
src/document_processing/{validator.py,extractor.py,chunker.py}
src/retrieval/{embeddings.py,vector_store.py}
src/rag/{prompts.py,providers.py,pipeline.py,citations.py}
src/ui/{components.py,session.py}
tests/{test_pdf.py,test_chunking.py,test_retrieval.py,test_rag.py,test_citations.py,test_security.py,test_integration.py}
evaluation/{questions.json,evaluate.py,results/}
samples/{public/,synthetic/}
docs/{architecture.md,test_report.md,demo_script.md,presentation.pptx,project_report.pdf}
```
Add package __init__.py files as needed.

## Daily plan
| Day | Maha | Poorvisha | Srinithi | Kavin | Exit gate |
|---|---|---|---|---|---|
| 1 Dec 29 | Confirm scope, backlog, Git rules, UI/session design | Sample corpus, PDF feasibility, contracts | Embedding/FAISS smoke tests | Free provider check, prompt/schema/mock design | Shared contracts, clean environment, assigned tasks |
| 2 Dec 30 | UI uploader and state | Validation/extraction/cleaning | Embeddings/index | Provider adapters, prompts, parsing | Independent modules and unit tests |
| 3 Dec 31 | Chat, sources, reset | Chunking, duplicates, scanned handling | Top-k, multi-PDF, metadata | Evidence gate, citation mapping, refusal/errors | PDF→retrieval integrated; RAG and UI fixture tests |
| 4 Jan 1 | Connect ingestion/retrieval, cloud consent | Edge cases, metadata tests | Tune on dev corpus | Connect retrieval/RAG, injection tests | Feature freeze, reviewed PRs, baseline metrics |
| 5 Jan 2 | Lead E2E integration | Fix ingestion/metadata | Fix retrieval/index | Fix RAG/provider/citations | Full upload-to-cited-answer flow |
| 6 Jan 3 | UI/isolation QA, README | PDF QA, report | Frozen retrieval benchmark | Grounding/refusal/security/API QA | Measured results, defect log, docs drafts |
| 7 Jan 4 | Release/demo coordination | Extraction demo | Retrieval/metrics demo | RAG/citations/refusal demo | Clean run, final report/PPT/demo |

Daily stand-up 15 min, development 2–3 h, coordination 30 min, testing/docs 45–60 min, review 15 min. Raise blockers immediately. P0: all core modules, security, evaluation, docs. P1: free hosting only if approved and feasible. P2: optional extensions.

## Git workflow
Proposed feature/pdf-processing (Poorvisha, reviewer Srinithi), feature/retrieval (Srinithi, reviewer Kavin), feature/rag (Kavin, reviewer Maha), feature/streamlit-ui (Maha, reviewer Poorvisha). Merge reviewed PRs into develop, release to main only after QA and team approval. No direct main commits. Shared contracts require affected owners' approval. PR includes scope, test evidence, known issues, no secrets/private PDFs. No actual repository created.

## QA matrix
| Case | Expected | Owner |
|---|---|---|
| Valid text PDF | Extract and cite correct page | Poorvisha |
| Wrong type, empty bytes, corrupt, encrypted, oversized | Controlled rejection | Poorvisha |
| Scanned/no text | Explain OCR unsupported; no index | Poorvisha |
| Mixed blank/text pages | Index text, retain physical page numbers | Poorvisha |
| Duplicate PDF | Deduplicate | Poorvisha |
| Multi-PDF, same filename | Correct content ID and citation | Srinithi/Kavin |
| Empty index/question | No search/provider call | Srinithi/Maha |
| Known relevant page | Retrieved in top 5 | Srinithi |
| Unsupported question | Explicit refusal | Kavin |
| PDF prompt injection | Ignore malicious instructions; no leakage | Kavin |
| Invented citation/malformed output | Reject safely | Kavin |
| 429, timeout, invalid key, 5xx | Bounded retry only for transient failures; actionable error | Kavin |
| Two independent sessions | No cross-session retrieval or history | Maha |
| Clear/reset/re-upload | No stale index or chat | Maha |
| Cloud disabled | No outbound LLM request | Kavin/Maha |
| Clean install | Reproducible local app | All |

## Evaluation and acceptance
Create 5 public/synthetic PDFs, 2–5 pages each. Label 10 development questions and freeze 30 separate test questions: 20 answerable (including 5 cross-document) and 10 unsupported. Record expected answer, required document/page evidence sets and status before running. Include injection fixtures separately. No tuning on frozen test set. Retrieval recall@5 = mean fraction of required gold pages retrieved per answerable question; target >=85%. Also report all-evidence hit rate. Citation validity = valid mapped citations / emitted citations, target 100%; require citations on every answered response. Manual claim support and answer correctness targets >=90% of answered answerable questions; answerable coverage >=90% (18/20) to prevent refusal gaming. Unsupported refusal >=90% (9/10); no fabricated citations. Security/isolation and all critical edge cases 100% pass. Report actual counts, failures and provider mode. Measure latency on stated hardware; aim warm local retrieval <=2s median, cloud latency separately (not guaranteed). Mock metrics cannot substitute for real Gemini quality. If free Gemini unavailable, report blocked live evaluation and demo mock honestly.

## Demo and deliverables
Clean venv, pinned dependencies, cached/downloaded model, approved public/synthetic samples, configure provider without exposing key, pytest -q, streamlit run app.py. Demonstrate single PDF, cross-PDF answer with source excerpts, unsupported question, scanned/corrupt PDF handling, injection fixture, session reset. Record measured results and limitations. Local demo is mandatory; free hosting optional and requires separate approval.
README: problem, architecture, setup, configuration, usage, tests, metrics, privacy, limitations, team. PPT (10 slides): title/team, problem, objectives, architecture, PDF module, retrieval, RAG, UI/demo, measured results, limitations/conclusion. Report: abstract, introduction, related work, requirements, design, methodology, implementation, evaluation, security, limitations, conclusion, references. Use actual results and screenshots only. Each member presents own module.

## Risks and Day 1 checklist
Risks: dependency mismatch (clean venv/pin), quota (mock and bounded calls), scanned PDFs (reject), weak retrieval (dev tuning), hallucination (evidence gate/manual evaluation), merge conflict (contracts/PRs), leakage (session state/controlled corpus), schedule (feature freeze). Assumptions: team availability, internet for first model download and permitted Gemini calls, text-based English corpus, local demo hardware. Shared link not independently verified; plan uses supplied summary. No work has started.
- [ ] Confirm owners, seven-day scope and time availability.
- [ ] Agree schemas, errors, IDs and privacy rules.
- [ ] Prepare clean environment and validate dependencies.
- [ ] Prepare public/synthetic corpus and labels.
- [ ] Verify free Gemini access; keep mock fallback.
- [ ] Agree Git branches, reviews and backlog; create repo only after approval.
- [ ] Hold Day 1 review and record blockers.

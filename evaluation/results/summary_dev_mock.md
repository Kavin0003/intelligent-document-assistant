# Evaluation summary — dev — mock

- Run timestamp (UTC): 2026-12-28T18:49:18+00:00
- Provider: Mock (extractive, offline - not a generative model)
- Provider mode: **mock** (mock = deterministic extractive, not a generative model)
- Split: dev (10 questions: 10 answerable, 0 unsupported)
- Threshold: 0.39 | top_k: 5 | max context: 6000 chars
- Overall measured gates: **PASS**

## Metrics and gates

| Metric | Value | Target | Gate |
|---|---:|---:|---|
| Retrieval recall@5 | 1.000 | >= 0.85 | pass |
| All-evidence hit rate (diagnostic) | 1.000 | report only | n/a |
| Citation validity (valid/emitted) | 1.000 (14/14) | = 1.0 | pass |
| Answered responses with valid citations | 100.0% | = 100% | pass |
| Answerable coverage (answered/answerable) | 100.0% (10/10) | >= 90% | pass |
| Answer correctness (automated) | 100.0% | >= 90% | pass |
| Claim support (extractive quote check) | 100.0% (16/16 claims) | >= 90% | pass |
| Fully supported answered responses | 100.0% | diagnostic | n/a |
| Verified answerable coverage (correct + supported + cited) | 100.0% | diagnostic | n/a |
| Unsupported refusal rate | n/a (0/0) | >= 90% | n/a |
| Retrieval latency median (warm) | 12.1 ms | <= 2000 ms | pass |
| Retrieval latency p95 | 14.2 ms | diagnostic | n/a |
| End-to-end ask latency median (mock) | 12.9 ms | diagnostic | n/a |
| Errors | 0 | 0 expected | diagnostic |

## Per-question results

| ID | Category | Status | Top score | Gold pages in top-5 | Citations | Check |
|---|---|---|---:|---|---|---|
| D01 | single_document | answered, correct, cited-ok, supported | 0.680 | 1/1 | aurora_battery_handbook.pdf p.1 | What is the peak power output of the Aurora Home Battery? |
| D02 | single_document | answered, correct, cited-ok, supported | 0.722 | 1/1 | aurora_battery_handbook.pdf p.2 | Where must the Aurora Home Battery H1 be mounted? |
| D03 | single_document | answered, correct, cited-ok, supported | 0.617 | 1/1 | cascade_water_utility_report.pdf p.2, cascade_water_utility_report.pdf p.1 | How often are the granular activated carbon filters replaced at the Riverside Treatment Plant? |
| D04 | single_document | answered, correct, cited-ok, supported | 0.426 | 1/1 | cascade_water_utility_report.pdf p.1 | What is the maximum capacity of the Riverside Treatment Plant? |
| D05 | single_document | answered, correct, cited-ok, supported | 0.647 | 1/1 | meridian_library_policy.pdf p.1, meridian_library_policy.pdf p.3 | How many times may a Meridian Public Library member renew an item? |
| D06 | single_document | answered, correct, cited-ok, supported | 0.686 | 1/1 | meridian_library_policy.pdf p.3 | How much does it cost to print a color page at Meridian Public Library? |
| D07 | single_document | answered, correct, cited-ok, supported | 0.786 | 1/1 | helios_transit_guide.pdf p.1 | What is the one-way fixed route fare on Helios Regional Transit? |
| D08 | single_document | answered, correct, cited-ok, supported | 0.681 | 1/1 | helios_transit_guide.pdf p.2 | When does the Helios On-Demand zone operate on weekday evenings? |
| D09 | single_document | answered, correct, cited-ok, supported | 0.656 | 1/1 | veridian_cloud_energy_sla.pdf p.5, veridian_cloud_energy_sla.pdf p.1, veridian_cloud_energy_sla.pdf p.3 | How often are backups taken for the Veridian Climate Data Platform? |
| D10 | single_document | answered, correct, cited-ok, supported | 0.585 | 1/1 | veridian_cloud_energy_sla.pdf p.1 | How many hours of advance notice does Veridian give for scheduled maintenance? |

## Notes and limitations

- Mock mode is a deterministic extractive provider, not a generative model.
- Mock metrics cannot substitute for real Gemini answer quality evaluation.
- Unsupported refusal is measured on the 10 frozen unsupported questions.
- Claim support in mock mode is a verbatim quote check, not semantic entailment.
- This run used the deterministic mock. It validates the pipeline, citations, refusal gate, retrieval and wiring; it is not evidence of Gemini answer quality or Gemini groundedness.
- Labels were frozen before evaluation; see `evaluation/questions.json`.

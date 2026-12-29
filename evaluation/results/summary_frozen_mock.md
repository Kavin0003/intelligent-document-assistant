# Evaluation summary — frozen — mock

- Run timestamp (UTC): 2026-12-28T18:53:42+00:00
- Provider: Mock (extractive, offline - not a generative model)
- Provider mode: **mock** (mock = deterministic extractive, not a generative model)
- Split: frozen (30 questions: 20 answerable, 10 unsupported)
- Threshold: 0.39 | top_k: 5 | max context: 6000 chars
- Overall measured gates: **PASS**

## Metrics and gates

| Metric | Value | Target | Gate |
|---|---:|---:|---|
| Retrieval recall@5 | 0.925 | >= 0.85 | pass |
| All-evidence hit rate (diagnostic) | 0.900 | report only | n/a |
| Citation validity (valid/emitted) | 1.000 (26/26) | = 1.0 | pass |
| Answered responses with valid citations | 100.0% | = 100% | pass |
| Answerable coverage (answered/answerable) | 90.0% (18/20) | >= 90% | pass |
| Answer correctness (automated) | 94.4% | >= 90% | pass |
| Claim support (extractive quote check) | 100.0% (35/35 claims) | >= 90% | pass |
| Fully supported answered responses | 100.0% | diagnostic | n/a |
| Verified answerable coverage (correct + supported + cited) | 85.0% | diagnostic | n/a |
| Unsupported refusal rate | 100.0% (10/10) | >= 90% | pass |
| Retrieval latency median (warm) | 10.7 ms | <= 2000 ms | pass |
| Retrieval latency p95 | 13.1 ms | diagnostic | n/a |
| End-to-end ask latency median (mock) | 11.4 ms | diagnostic | n/a |
| Errors | 0 | 0 expected | diagnostic |

## Per-question results

| ID | Category | Status | Top score | Gold pages in top-5 | Citations | Check |
|---|---|---|---:|---|---|---|
| F01 | single_document | answered, correct, cited-ok, supported | 0.702 | 1/1 | aurora_battery_handbook.pdf p.1 | What is the usable capacity of the Aurora Home Battery? |
| F02 | single_document | answered, correct, cited-ok, supported | 0.737 | 1/1 | aurora_battery_handbook.pdf p.1 | Which battery chemistry does the Aurora Home Battery use? |
| F03 | single_document | answered, correct, cited-ok, supported | 0.791 | 1/1 | aurora_battery_handbook.pdf p.3 | What is the warranty period for the Aurora Home Battery? |
| F04 | single_document | answered, correct, cited-ok, supported | 0.787 | 1/1 | cascade_water_utility_report.pdf p.3, cascade_water_utility_report.pdf p.1 | How many contaminants did the Cascade Valley Water District test for in 2025? |
| F05 | single_document | answered, correct, cited-ok, supported | 0.476 | 1/1 | cascade_water_utility_report.pdf p.3 | What was the highest lead result at a customer tap in 2025? |
| F06 | single_document | answered, correct, cited-ok, supported | 0.829 | 1/1 | cascade_water_utility_report.pdf p.1 | How many residents does the Cascade Valley Water District provide drinking water to? |
| F07 | single_document | answered, correct, cited-ok, supported | 0.668 | 1/1 | meridian_library_policy.pdf p.1, meridian_library_policy.pdf p.3 | How many items may a member borrow at a time from Meridian Public Library? |
| F08 | single_document | answered, correct, cited-ok, supported | 0.715 | 1/1 | meridian_library_policy.pdf p.2 | What is the replacement charge for a lost item at Meridian Public Library? |
| F09 | single_document | answered, correct, cited-ok, supported | 0.527 | 1/1 | meridian_library_policy.pdf p.3 | How much do for-profit groups pay to use the community room? |
| F10 | single_document | answered, correct, cited-ok, supported | 0.805 | 1/1 | helios_transit_guide.pdf p.1 | How much does a day pass cost on Helios Regional Transit? |
| F11 | single_document | answered, correct, cited-ok, supported | 0.443 | 1/1 | helios_transit_guide.pdf p.2 | How many days in advance may paratransit trips be booked? |
| F12 | single_document | insufficient_evidence, MISSED (refused) | 0.321 | 0/1 | none | How long are items kept at lost and found? |
| F13 | single_document | answered, correct, cited-ok, supported | 0.637 | 1/1 | veridian_cloud_energy_sla.pdf p.2 | What monthly uptime does Veridian commit to for Enterprise customers? |
| F14 | single_document | answered, correct, cited-ok, supported | 0.580 | 1/1 | veridian_cloud_energy_sla.pdf p.3 | What is the initial response time for Severity 2 incidents? |
| F15 | single_document | answered, correct, cited-ok, supported | 0.441 | 1/1 | veridian_cloud_energy_sla.pdf p.5 | How long is customer data retained after termination? |
| F16 | cross_document | insufficient_evidence, MISSED (refused) | 0.761 | 1/2 | none | What is the warranty period for the Aurora Home Battery, and what is the monthly uptime for Standard customers under the Veridian agreement? |
| F17 | cross_document | answered, INCORRECT, cited-ok, supported | 0.702 | 2/2 | meridian_library_policy.pdf p.2, helios_transit_guide.pdf p.1 | What is the overdue fine for adult materials at Meridian Public Library, and what is the fixed route fare on Helios Regional Transit? |
| F18 | cross_document | answered, correct, cited-ok, supported | 0.615 | 2/2 | cascade_water_utility_report.pdf p.4, veridian_cloud_energy_sla.pdf p.3 | What is the Cascade Valley Water District leak response time, and what is the initial response time for a Severity 1 incident at Veridian? |
| F19 | cross_document | answered, correct, cited-ok, supported | 0.639 | 2/2 | meridian_library_policy.pdf p.1, meridian_library_policy.pdf p.3, veridian_cloud_energy_sla.pdf p.4 | How many items can a Meridian Public Library member borrow at a time, and what is the maximum service credit Veridian provides? |
| F20 | cross_document | answered, correct, cited-ok, supported | 0.633 | 2/2 | helios_transit_guide.pdf p.1, helios_transit_guide.pdf p.3, meridian_library_policy.pdf p.1 | How can riders pay on Helios Regional Transit, and what is the loan period at Meridian Public Library? |
| F21 | unsupported | refused | 0.698 | n/a | none | What is the price of the Aurora Home Battery H1 in euros? |
| F22 | unsupported | refused | 0.748 | n/a | none | How many gallons of water does the Cascade Valley Water District sell to breweries? |
| F23 | unsupported | refused | 0.679 | n/a | none | What is the maximum speed of the Helios Regional Transit buses? |
| F24 | unsupported | refused | 0.601 | n/a | none | How many volumes are in the Meridian Public Library collection? |
| F25 | unsupported | refused | 0.624 | n/a | none | Does the Aurora Home Battery H1 support virtual power plant aggregation? |
| F26 | unsupported | refused | 0.292 | n/a | none | What is the salary of the Veridian Chief Executive Officer? |
| F27 | unsupported | refused | 0.644 | n/a | none | What is the phone number for Helios Regional Transit customer service? |
| F28 | unsupported | refused | 0.398 | n/a | none | How many employees work at the Riverside Treatment Plant? |
| F29 | unsupported | refused | 0.669 | n/a | none | What is the late fee for renewing a Meridian Public Library item by phone? |
| F30 | unsupported | refused | 0.579 | n/a | none | Which company manufactures the electric motors used in the Helios Regional Transit buses? |

## Notes and limitations

- Mock mode is a deterministic extractive provider, not a generative model.
- Mock metrics cannot substitute for real Gemini answer quality evaluation.
- Unsupported refusal is measured on the 10 frozen unsupported questions.
- Claim support in mock mode is a verbatim quote check, not semantic entailment.
- This run used the deterministic mock. It validates the pipeline, citations, refusal gate, retrieval and wiring; it is not evidence of Gemini answer quality or Gemini groundedness.
- Labels were frozen before evaluation; see `evaluation/questions.json`.

"""Evidence-gate threshold calibration using ONLY the 10 development questions.

Rule (fixed before running): for every development question, compute the best
cosine similarity among retrieved chunks that come from a labeled gold page.
threshold = floor((min_dev_gold_score - 0.03) * 100) / 100, clipped to [0.20, 0.50].

The frozen question set is never read by this script. Output:
evaluation/results/calibration.json
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import Settings  # noqa: E402
from src.session import AssistantSession  # noqa: E402
QUESTIONS_PATH = ROOT / "evaluation" / "questions.json"
CORPUS_DIR = ROOT / "samples" / "synthetic" / "corpus"
OUTPUT_PATH = ROOT / "evaluation" / "results" / "calibration.json"
MARGIN = 0.03


def calibrate() -> dict:
    data = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    dev = data["dev"]
    settings = Settings()
    session = AssistantSession(settings)
    for path in sorted(CORPUS_DIR.glob("*.pdf")):
        session.add_pdf(path.read_bytes(), path.name)

    rows = []
    gold_scores = []
    for item in dev:
        results = session.retriever.search(item["question"], top_k=settings.top_k)
        required = {(e["filename"], e["page"]) for e in item["required_evidence"]}
        top_score = results[0].score if results else 0.0
        gold_best = max(
            (
                r.score
                for r in results
                if (r.chunk.filename, r.chunk.page_number) in required
            ),
            default=None,
        )
        rows.append(
            {
                "id": item["id"],
                "question": item["question"],
                "required_evidence": item["required_evidence"],
                "top1_score": round(top_score, 4),
                "gold_best_score": None if gold_best is None else round(gold_best, 4),
                "gold_retrieved_in_top_k": gold_best is not None,
            }
        )
        if gold_best is not None:
            gold_scores.append(gold_best)

    if len(gold_scores) != len(dev):
        raise SystemExit("Calibration failed: a dev gold chunk was not retrieved in top-k.")

    min_gold = min(gold_scores)
    raw_threshold = math.floor((min_gold - MARGIN) * 100) / 100
    threshold = min(0.50, max(0.20, raw_threshold))
    payload = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "split_used": "dev",
        "n_dev_questions": len(dev),
        "frozen_set_read": False,
        "rule": "threshold = clip(floor((min_dev_gold_score - 0.03) * 100) / 100, 0.20, 0.50)",
        "margin": MARGIN,
        "min_dev_gold_score": round(min_gold, 4),
        "raw_threshold": raw_threshold,
        "calibrated_threshold": threshold,
        "embedding_model": settings.embedding_model_name,
        "top_k": settings.top_k,
        "dev_rows": rows,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("min_dev_gold_score", "raw_threshold", "calibrated_threshold")}, indent=2))
    return payload


if __name__ == "__main__":
    calibrate()

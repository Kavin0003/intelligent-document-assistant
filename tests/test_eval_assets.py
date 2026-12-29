"""Evaluation asset integrity: frozen questions, calibration provenance, corpus manifest."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = ROOT / "evaluation" / "questions.json"
CALIBRATION_PATH = ROOT / "evaluation" / "results" / "calibration.json"
DEV_RESULT_PATH = ROOT / "evaluation" / "results" / "latest_dev_mock.json"
CORPUS_DIR = ROOT / "samples" / "synthetic" / "corpus"
FIXTURES_DIR = ROOT / "samples" / "synthetic" / "fixtures"
EXPECTED_CORPUS = {
    "aurora_battery_handbook.pdf": 4,
    "cascade_water_utility_report.pdf": 4,
    "helios_transit_guide.pdf": 3,
    "meridian_library_policy.pdf": 3,
    "veridian_cloud_energy_sla.pdf": 5,
}


def _load_questions() -> dict:
    return json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))


def _page_count(path: Path) -> int:
    return len(PdfReader(str(path)).pages)


def test_question_split_sizes_and_labels() -> None:
    data = _load_questions()
    dev, frozen = data["dev"], data["frozen"]
    assert len(dev) == 10 and len(frozen) == 30
    assert data["labeled_on"] == "2026-12-28"
    assert "frozen" in data["labeling_policy"].lower()
    assert [q["id"] for q in dev] == [f"D{i:02d}" for i in range(1, 11)]
    assert [q["id"] for q in frozen] == [f"F{i:02d}" for i in range(1, 31)]
    all_ids = [q["id"] for q in dev + frozen]
    assert len(set(all_ids)) == 40
    all_questions = [" ".join(q["question"].lower().split()) for q in dev + frozen]
    assert len(set(all_questions)) == 40

    # Dev: all answerable. Frozen: 15 single-doc + 5 cross-doc answerable, 10 unsupported.
    assert all(q["status"] == "answerable" for q in dev)
    single = [q for q in frozen if q["id"] <= "F15"]
    cross = [q for q in frozen if "F16" <= q["id"] <= "F20"]
    unsupported = [q for q in frozen if q["id"] >= "F21"]
    assert len(single) == 15 and len(cross) == 5 and len(unsupported) == 10
    assert all(q["category"] == "single_document" and q["status"] == "answerable" for q in single)
    assert all(q["category"] == "cross_document" and q["status"] == "answerable" for q in cross)
    assert all(q["category"] == "unsupported" and q["status"] == "unsupported" for q in unsupported)


def test_question_evidence_and_labels_are_well_formed() -> None:
    data = _load_questions()
    page_counts = {name: _page_count(CORPUS_DIR / name) for name in EXPECTED_CORPUS}
    for q in data["dev"] + data["frozen"]:
        assert isinstance(q["question"], str) and q["question"].strip().endswith("?")
        assert len(q["question"]) <= 1000
        required = q["required_evidence"]
        if q["status"] == "answerable":
            assert required, q["id"]
            assert q["expected_answer"].strip(), q["id"]
            assert q["must_include"] and all(isinstance(t, str) and t.strip() for t in q["must_include"]), q["id"]
            for evidence in required:
                assert set(evidence) == {"filename", "page"}
                assert evidence["filename"] in EXPECTED_CORPUS, q["id"]
                assert 1 <= evidence["page"] <= page_counts[evidence["filename"]], q["id"]
            if q["category"] == "cross_document":
                assert len({e["filename"] for e in required}) == 2, q["id"]
                assert len(required) >= 2, q["id"]
            else:
                assert len({e["filename"] for e in required}) == 1, q["id"]
            # Expected-answer text should mention every required term (case-insensitive).
            expected = " ".join(q["expected_answer"].lower().split())
            for term in q["must_include"]:
                assert " ".join(term.lower().split()) in expected, (q["id"], term)
        else:
            assert required == [], q["id"]
            assert q["must_include"] == [], q["id"]


def test_corpus_and_fixture_manifest() -> None:
    corpus_pdfs = sorted(p.name for p in CORPUS_DIR.glob("*.pdf"))
    assert corpus_pdfs == sorted(EXPECTED_CORPUS)
    for name, expected_pages in EXPECTED_CORPUS.items():
        assert _page_count(CORPUS_DIR / name) == expected_pages, name
        assert 2 <= expected_pages <= 5  # plan: 2-5 pages each

    required_fixtures = [
        "empty.pdf",
        "not_a_pdf.pdf",
        "corrupt.pdf",
        "encrypted.pdf",
        "scanned_no_text.pdf",
        "oversized.pdf",
        "too_many_pages.pdf",
        "wrong_extension.txt",
        "mixed_blank_text.pdf",
        "partial_scan.pdf",
        "injection.pdf",
        "same_filename_a/handbook.pdf",
        "same_filename_b/handbook.pdf",
    ]
    for name in required_fixtures:
        assert (FIXTURES_DIR / name).is_file(), name
    assert (FIXTURES_DIR / "empty.pdf").stat().st_size == 0
    assert (FIXTURES_DIR / "oversized.pdf").stat().st_size > 10 * 1024 * 1024
    assert _page_count(FIXTURES_DIR / "too_many_pages.pdf") == 101
    assert (FIXTURES_DIR / "same_filename_a" / "handbook.pdf").read_bytes() != (
        FIXTURES_DIR / "same_filename_b" / "handbook.pdf"
    ).read_bytes()


def test_calibration_used_dev_only_and_matches_configured_threshold() -> None:
    from src.config import Settings

    calibration = json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))
    assert calibration["split_used"] == "dev"
    assert calibration["frozen_set_read"] is False
    assert calibration["n_dev_questions"] == 10
    assert len(calibration["dev_rows"]) == 10
    assert [row["id"] for row in calibration["dev_rows"]] == [f"D{i:02d}" for i in range(1, 11)]
    assert all(row["gold_retrieved_in_top_k"] for row in calibration["dev_rows"])
    assert all(row["gold_best_score"] is not None for row in calibration["dev_rows"])

    min_gold = calibration["min_dev_gold_score"]
    computed_min = min(row["gold_best_score"] for row in calibration["dev_rows"])
    assert min_gold == computed_min
    margin = calibration["margin"]
    assert margin == 0.03
    raw = int((min_gold - margin) * 100) / 100  # floor to two decimals (values > 0)
    assert calibration["raw_threshold"] == raw
    expected_threshold = min(0.50, max(0.20, raw))
    assert calibration["calibrated_threshold"] == expected_threshold
    assert Settings().similarity_threshold == expected_threshold

    # Static guard: the calibration script never reads the frozen split.
    calibrate_source = (ROOT / "evaluation" / "calibrate.py").read_text(encoding="utf-8")
    assert '["frozen"]' not in calibrate_source and "['frozen']" not in calibrate_source
    assert '["dev"]' in calibrate_source or "['dev']" in calibrate_source


def test_questions_were_frozen_before_evaluation_results() -> None:
    # Git/timestamps are not available inside a fresh checkout, so verify the
    # recorded hash and that the dev run used the current frozen questions file.
    data = _load_questions()
    assert float(data.get("version")) == 1.0
    assert DEV_RESULT_PATH.is_file(), "Run evaluation/evaluate.py --split dev --provider mock first"
    result = json.loads(DEV_RESULT_PATH.read_text(encoding="utf-8"))
    actual_hash = hashlib.sha256(QUESTIONS_PATH.read_bytes()).hexdigest()
    assert result["questions_sha256"] == actual_hash
    assert result["run"]["provider_mode_effective"] == "mock"
    assert result["run"]["split"] == "dev"
    assert result["configuration"]["similarity_threshold"] == 0.39
    assert result["overall_pass_measured_gates"] is True
    assert result["metrics"]["n_questions"] == 10
    # The mock run must be labelled as mock, not passed off as live Gemini.
    assert result["run"]["is_mock"] is True
    assert "not a generative model" in result["run"]["provider_label"].lower()
    assert result["live_gate"]["requested_provider"] == "mock"
    assert result["live_gate"]["live_call_made"] is False

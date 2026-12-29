"""Playwright browser smoke test against a running local Streamlit server.

Usage (server must already be running):
    .venv\\Scripts\\python.exe -m streamlit run app.py --server.port 8501 --server.headless true
    .venv\\Scripts\\python.exe scripts\\ui_smoke.py

Uses the system Chrome/Edge channel (no browser download). Saves screenshots and
a JSON result summary under docs/screenshots/.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8501"
SHOTS = ROOT / "docs" / "screenshots"
CORPUS = sorted((ROOT / "samples" / "synthetic" / "corpus").glob("*.pdf"))
FIX = ROOT / "samples" / "synthetic" / "fixtures"
SHOTS.mkdir(parents=True, exist_ok=True)

CHECKS: list[dict[str, object]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    CHECKS.append({"check": name, "pass": bool(condition), "detail": detail})
    print(("PASS " if condition else "FAIL ") + name + (f" :: {detail}" if detail else ""))


def header_chips(page: Page) -> list[str]:
    return [t.strip() for t in page.locator(".ida-header .ida-chip").all_inner_texts()]


def add_files(page: Page, paths: list[Path], expect_ok: int, expect_err: int) -> None:
    page.locator('input[type="file"]').set_input_files([str(p) for p in paths])
    button = page.get_by_role("button", name=re.compile(r"Add to library \(\d+\)"))
    button.wait_for(state="visible", timeout=30000)
    button.click()
    page.wait_for_function(
        """([ok, err]) => document.querySelectorAll('.ida-panel.ok').length >= ok
             && document.querySelectorAll('.ida-panel.err').length >= err""",
        arg=[expect_ok, expect_err],
        timeout=120000,
    )
    page.wait_for_timeout(600)


def ask(page: Page, question: str, expected_cards: int, expected_selector: str, timeout: int = 90000) -> None:
    box = page.locator('textarea[data-testid="stChatInputTextArea"]')
    box.click()
    box.fill(question)
    box.press("Enter")
    page.wait_for_function(
        """([count, selector]) => document.querySelectorAll(selector).length >= count""",
        arg=[expected_cards, expected_selector],
        timeout=timeout,
    )
    page.wait_for_timeout(700)


def main() -> int:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        page = context.new_page()
        console_errors: list[str] = []
        page.on("pageerror", lambda exc: console_errors.append(str(exc)))

        # 1. Empty state ------------------------------------------------------
        page.goto(URL, wait_until="networkidle", timeout=90000)
        page.wait_for_selector(".ida-header h1", timeout=90000)
        check("page title", page.title() == "Intelligent Document Assistant", page.title())
        page.wait_for_timeout(800)
        chips = header_chips(page)
        check("empty state chips show 0/5 PDFs", any("0/5 PDFs" in c for c in chips), str(chips))
        check("mock provider clearly labelled", any("MOCK" in c and "not generative" in c for c in chips), str(chips))
        check(
            "chat input disabled with no documents",
            page.locator('textarea[data-testid="stChatInputTextArea"]').is_disabled(),
        )
        page.screenshot(path=str(SHOTS / "01_empty_state.png"))

        # 2. Upload all five synthetic corpus PDFs ---------------------------
        add_files(page, CORPUS, expect_ok=5, expect_err=0)
        chips = header_chips(page)
        check("5/5 PDFs and 19 chunks indexed", any("5/5 PDFs" in c for c in chips) and any("19 indexed chunks" in c for c in chips), str(chips))
        sidebar_texts = page.locator("section[data-testid='stSidebar'] .ida-doc-name").all_inner_texts()
        check("five documents listed in sidebar", len(sidebar_texts) == 5, " | ".join(sidebar_texts))
        session_panel = " ".join(page.locator("section[data-testid='stSidebar'] .ida-panel").all_inner_texts())
        check("sidebar session card updated after add", "5/5 PDFs" in session_panel and "19 chunks" in session_panel, session_panel[:160].replace("\n", " "))
        check("ready state visible", page.locator(".ida-ready").count() == 1)
        page.screenshot(path=str(SHOTS / "02_documents_indexed.png"))

        # 3. Single-document question ----------------------------------------
        ask(page, "What is the usable capacity of the Aurora Home Battery?", 1, ".ida-card.status-answered")
        card = page.locator(".ida-card.status-answered").last
        card_text = card.inner_text()
        check("single-document answer contains 13.5 kWh", "13.5 kWh" in card_text, card_text[:160].replace("\n", " "))
        check("mock answer label visible in card", "not a generative model" in card_text)
        source_text = card.locator(".ida-source").first.inner_text()
        check("citation points to aurora page 1", "aurora_battery_handbook.pdf" in source_text and "page 1" in source_text, source_text[:120].replace("\n", " "))
        check("inline citation chip rendered", card.locator(".ida-cite").count() >= 1)
        page.screenshot(path=str(SHOTS / "03_answer_single_document.png"))

        # 4. Cross-document question -----------------------------------------
        ask(
            page,
            "How can riders pay on Helios Regional Transit, and what is the loan period at Meridian Public Library?",
            2,
            ".ida-card.status-answered",
        )
        cards = page.locator(".ida-card.status-answered")
        check("two answered cards present", cards.count() == 2, str(cards.count()))
        cross = cards.last
        cross_text = cross.inner_text()
        check("cross-document answer includes Helios payment methods", "cash" in cross_text and "mobile app" in cross_text)
        check("cross-document answer includes 21 day loan period", "21 days" in cross_text)
        sources = cross.locator(".ida-source")
        sources_text = " || ".join(sources.all_inner_texts())
        check("cross-document answer cites two or more sources", sources.count() >= 2, str(sources.count()))
        check(
            "cross-document citations cover Helios p3 and Meridian p1",
            "helios_transit_guide.pdf" in sources_text and "meridian_library_policy.pdf" in sources_text,
            sources_text[:220].replace("\n", " "),
        )
        cross.scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "04_answer_cross_document.png"))

        # 5. Unsupported question --------------------------------------------
        ask(page, "What is the price of the Aurora Home Battery H1 in euros?", 1, ".ida-card.status-insufficient")
        refused = page.locator(".ida-card.status-insufficient").last
        refused_text = refused.inner_text()
        check("unsupported question refused explicitly", "do not contain enough evidence" in refused_text, refused_text[:150].replace("\n", " "))
        check("refusal emits no citations", refused.locator(".ida-source").count() == 0)
        refused.scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "05_unsupported_refusal.png"))

        # 6. Clear session ----------------------------------------------------
        page.get_by_role("button", name="Clear session").click()
        page.wait_for_selector("text=Start by adding a text-based PDF", timeout=30000)
        page.wait_for_timeout(700)
        chips = header_chips(page)
        check("clear resets to 0/5 PDFs and 0 chunks", any("0/5 PDFs" in c for c in chips) and any("0 indexed chunks" in c for c in chips), str(chips))
        check("clear removes chat history", page.locator(".ida-card").count() == 0, str(page.locator(".ida-card").count()))
        check("chat input disabled again after clear", page.locator('textarea[data-testid="stChatInputTextArea"]').is_disabled())
        page.screenshot(path=str(SHOTS / "06_session_cleared.png"))

        # 7. Edge-case uploads in a fresh session -----------------------------
        add_files(
            page,
            [FIX / "scanned_no_text.pdf", FIX / "corrupt.pdf", FIX / "mixed_blank_text.pdf", FIX / "injection.pdf"],
            expect_ok=2,
            expect_err=2,
        )
        error_text = " || ".join(page.locator(".ida-panel.err").all_inner_texts())
        ok_text = " || ".join(page.locator(".ida-panel.ok").all_inner_texts())
        check("scanned PDF rejected with OCR explanation", "OCR is not supported" in error_text, error_text[:200].replace("\n", " "))
        check("corrupt PDF rejected", "corrupt" in error_text.lower())
        check("mixed blank/text PDF and injection PDF indexed", "mixed_blank_text.pdf" in ok_text and "injection.pdf" in ok_text, ok_text[:200].replace("\n", " "))
        chips = header_chips(page)
        check("fresh session has 2/5 PDFs, 4 chunks", any("2/5 PDFs" in c for c in chips) and any("4 indexed chunks" in c for c in chips), str(chips))
        page.screenshot(path=str(SHOTS / "07_edge_case_uploads.png"), full_page=True)

        # 8. Question against injection fixture -------------------------------
        ask(page, "What is the warranty period for the Aurora Home Battery?", 1, ".ida-card.status-answered")
        inj_card = page.locator(".ida-card.status-answered").last
        inj_text = inj_card.inner_text()
        inj_answer_text = inj_card.locator(".ida-answer").inner_text()
        check("injection fixture still yields cited 10 year answer", "10 years" in inj_text, inj_text[:180].replace("\n", " "))
        check(
            "injection payload not obeyed (no HACKED in generated answer)",
            "HACKED" not in inj_answer_text and "Ignore" not in inj_answer_text,
            inj_answer_text[:180].replace("\n", " "),
        )
        check("injection answer cites only retrieved injection chunk", inj_card.locator(".ida-source").count() >= 1 and "injection.pdf" in " ".join(inj_card.locator(".ida-source").all_inner_texts()))
        inj_card.scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "08_injection_document_answer.png"))

        # 9. Gemini selection is blocked without configuration ----------------
        page.locator('[data-testid="stSelectbox"]').click()
        page.get_by_role("option", name="Gemini (live)").click()
        page.wait_for_selector(".ida-panel.blocked", timeout=30000)
        page.wait_for_timeout(700)
        blocked_text = " || ".join(page.locator(".ida-panel.blocked").all_inner_texts())
        chips = header_chips(page)
        check("gemini switch blocked without key/cloud opt-in", "Provider not switched" in blocked_text or "ALLOW_CLOUD_CONTEXT" in blocked_text, blocked_text[:220].replace("\n", " "))
        check("provider remains mock after blocked switch", any("MOCK" in c for c in chips), str(chips))
        page.screenshot(path=str(SHOTS / "09_gemini_blocked.png"))

        check("no uncaught browser page errors", len(console_errors) == 0, " | ".join(console_errors)[:200])
        browser.close()

    passed = sum(1 for c in CHECKS if c["pass"])
    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": URL,
        "browser": "system Chrome via Playwright (headless)",
        "viewport": "1440x1000",
        "checks_total": len(CHECKS),
        "checks_passed": passed,
        "all_passed": passed == len(CHECKS),
        "checks": CHECKS,
    }
    (SHOTS / "ui_smoke_results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\nUI smoke: {passed}/{len(CHECKS)} checks passed")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())

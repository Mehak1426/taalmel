"""Browser end-to-end test of the whole user journey (sample data).

Needs: a running frontend (and, for API mode, the backend) plus Playwright.
    pip install pytest playwright && python -m playwright install chromium
    # terminal 1 (API mode):  cd backend/src && python -m taalmel_backend.local_server
    # terminal 2:             cd frontend && npm run build && npx vite preview --port 4173
    # terminal 3:             E2E_BASE_URL=http://localhost:4173 python -m pytest tests/e2e -q

Env vars: E2E_BASE_URL (default http://localhost:4173), E2E_CHROME (path to a
Chrome/Chromium binary to use instead of Playwright's own download).
Journey: Upload -> sample analysis -> Results -> flag counts 17-20 -> preview
-> accept -> practise again -> before/after table. Also: Hindi switch, phone
viewport, keyboard access, and no browser console errors.
"""
import os

import pytest

pw = pytest.importorskip("playwright.sync_api")
BASE = os.environ.get("E2E_BASE_URL", "http://localhost:4173")


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox"]}
        if os.environ.get("E2E_CHROME"):
            kwargs["executable_path"] = os.environ["E2E_CHROME"]
        b = p.chromium.launch(**kwargs)
        yield b
        b.close()


def test_full_journey_desktop(browser):
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(BASE)
    page.get_by_role("combobox", name="No videos yet? Try a sample").select_option("rehearsal_wrong_arm")
    page.get_by_role("button", name="Try sample").click()
    page.get_by_text("Coaching tips").wait_for(timeout=60000)
    assert page.get_by_role("note").inner_text().startswith("Sample data")
    page.get_by_text("Count 10:", exact=False).first.wait_for(timeout=30000)

    page.get_by_role("button", name="Flag a hard section").click()
    page.get_by_role("button", name="Count 17:").click()
    page.get_by_role("button", name="Find a simpler move (17-20)").click()
    page.get_by_role("heading", name="A simpler move for counts 17-20").wait_for(timeout=60000)
    page.get_by_role("button", name="Use the simpler move").click()
    page.get_by_role("button", name="Practise again").click()
    page.get_by_role("button", name="Use the sample practice clip").click()
    table = page.get_by_role("table")
    table.wait_for(timeout=120000)
    assert table.get_by_role("row").count() == 5
    assert errors == [], errors


def test_hindi_and_phone_layout(browser):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(BASE)
    page.get_by_role("button", name="Try sample").click()
    page.get_by_text("Coaching tips").wait_for(timeout=60000)
    page.get_by_role("combobox", name="Language").select_option("hi")
    page.get_by_text("कोचिंग सुझाव").wait_for(timeout=30000)
    assert page.evaluate("document.documentElement.lang") == "hi"
    # Nothing wider than the phone screen.
    assert page.evaluate("document.documentElement.scrollWidth") <= 392


def test_keyboard_can_reach_the_timeline(browser):
    page = browser.new_page()
    page.goto(BASE)
    page.get_by_role("button", name="Try sample").click()
    page.get_by_text("Coaching tips").wait_for(timeout=60000)
    count = page.get_by_role("button", name="Count 1:")
    count.focus()
    page.keyboard.press("Enter")
    assert count.get_attribute("aria-pressed") == "true"

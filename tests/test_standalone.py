"""File-only regressions. Deliberately no HTTP fixture or ASGI server."""
import os

import pytest
from build_demo import DEST
import test_browser as ui


@pytest.fixture
def file_page(monkeypatch):
    monkeypatch.delenv("PMO_SCREENSHOTS", raising=False)
    with ui.pw.sync_playwright() as pw:
        browser = pw.chromium.launch(channel=ui.browser_channel(), headless=True,
                                    args=["--disable-background-networking"])
        try:
            ctx = browser.new_context(offline=True, viewport={"width":1440,"height":960})
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
            page.on("request",lambda r: errors.append(r.url) if r.url.startswith("http") else None)
            page.set_default_timeout(4500)
            page.goto(DEST.as_uri())
            assert not errors, errors
            ui.idle(page)
            assert "simulated backend" in page.locator("#standalone").inner_text()
            yield page
            assert not errors, errors
        finally:
            browser.close()


@pytest.mark.parametrize("journey",[ui.test_browser,ui.test_presentation_recovery,ui.test_evm,
                                    ui.test_management,ui.test_context])
def test_offline_journey(file_page,journey):
    journey(file_page)


@pytest.mark.parametrize("width",[1440,1280,390])
def test_offline_layout(file_page,width):
    ui.test_layout(file_page,width)

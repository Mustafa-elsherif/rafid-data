"""Open the dashboard in a real browser on a phone and a desk screen, with no network."""

import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(page, base, width):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    # Anything outside the site itself is refused, so the page must stand on its own.
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
    page.set_default_timeout(15000)
    page.goto(base + "/", wait_until="networkidle")
    page.locator("#channels path.stream").nth(4).wait_for()
    assert page.locator("#channels path.stream").count() == 5
    assert page.locator("#layouts li").count() == 5
    assert "851 days" in page.inner_text("#layouts")
    assert "4,095 rows set aside" in page.text_content("#channels")
    assert page.inner_text("#f-same") == "98.2%"
    assert "Egypt" in page.inner_text("#c-title")
    assert page.locator("#cases rect.bar").count() > 150
    assert page.locator("#weeks span").count() == 12
    page.select_option("#country-pick", "Japan")
    assert "Japan" in page.inner_text("#c-title")
    assert page.locator("#rhythm-bars div").count() >= 12
    assert page.locator("#weekday div").count() == 7
    assert page.evaluate("document.fonts.check('600 30px Plex')")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert not errors, errors


if __name__ == "__main__":
    handler = partial(Quiet, directory=str(DOCS))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as http:
        Thread(target=http.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{http.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
            for width, height in [(390, 844), (1280, 900)]:
                tab = browser.new_page(viewport={"width": width, "height": height})
                exercise(tab, base, width)
                print("Passed", width)
                tab.close()
            browser.close()
        http.shutdown()

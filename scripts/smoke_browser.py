"""Optional browser integration checks. Install commonlens[browser] and Chromium."""

import argparse
import json
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from commonlens.data import load_demo
from commonlens.server import create_server


def main():
    from playwright.sync_api import expect, sync_playwright

    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", help="Optional installed Chromium executable")
    parser.add_argument("--screenshots", help="Optional directory for local inspection screenshots")
    args = parser.parse_args()
    server = create_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    errors = []
    try:
        with sync_playwright() as p:
            executable = args.browser
            browser = p.chromium.launch(
                headless=True, **({"executable_path": executable} if executable else {})
            )
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{server.server_port}")
            expect(page.locator(".post")).to_have_count(24)
            expect(page.locator("#error")).to_be_hidden()
            expect(page.locator("#right-feed h2")).to_have_text("CommonLens")
            if args.screenshots:
                folder = Path(args.screenshots)
                folder.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(folder / "desktop.png"))
            page.locator("#right-feed details summary").first.click()
            expect(page.locator("#right-feed .component-list").first).to_be_visible()
            page.locator("#right-feed .rating-button").first.click()
            expect(page.locator("#right-feed .rating-button").first).to_have_attribute("aria-pressed", "true")
            page.get_by_role("button", name="Experiments", exact=True).click()
            expect(page.locator("#metric-table tbody tr")).to_have_count(5)
            page.locator("#run-sweep").click()
            expect(page.locator("#sweep-output tbody tr")).to_have_count(6)
            expect(page.locator("#feedback-count")).to_contain_text("1 saved ratings")
            with tempfile.TemporaryDirectory() as temp:
                with page.expect_download() as download_info:
                    page.locator("#export-benchmark").click()
                download = download_info.value
                target = Path(temp) / download.suggested_filename
                download.save_as(str(target))
                assert len(json.loads(target.read_text())["runs"]) == 5
            page.get_by_role("button", name="How it works", exact=True).click()
            expect(page.locator("#method h1")).to_be_visible()
            page.get_by_role("button", name="Explore feeds", exact=True).click()
            page.locator("#profile").select_option("builder")
            expect(page.locator("#query")).to_have_value(
                "AI tools software worker training useful privacy control"
            )
            expect(page.locator("#run")).to_be_enabled()
            page.locator("#import-file").set_input_files(str(ROOT / "examples/import_example.csv"))
            expect(page.locator("#dataset-meta")).to_contain_text("6 posts")
            expect(page.locator(".post")).to_have_count(12)
            # Imported strings must remain text, even when they resemble HTML.
            bundle = load_demo().to_dict()
            bundle["items"] = [bundle["items"][0]]
            bundle["items"][0]["title"] = '<img src=x onerror="window.__xss=true">'
            bundle["profiles"] = [{"id": "test", "label": "Test", "interests": {"ai_work": 1}, "query": ""}]
            page.locator("#import-file").set_input_files(
                {
                    "name": "text-safety.json",
                    "mimeType": "application/json",
                    "buffer": json.dumps(bundle).encode(),
                }
            )
            expect(page.locator(".post")).to_have_count(2)
            expect(page.locator(".post h3").first).to_have_text(bundle["items"][0]["title"])
            assert page.locator(".post img").count() == 0
            assert page.evaluate("window.__xss === undefined")
            page.locator("#reset-data").click()
            expect(page.locator(".post")).to_have_count(24)
            page.locator(".advanced summary").click()
            page.locator("#relevance_floor").fill("1")
            page.locator("#relevance_floor").dispatch_event("change")
            expect(page.locator(".empty-feed")).to_have_count(2)
            page.locator("#reset-settings").click()
            expect(page.locator(".post")).to_have_count(24)
            page.set_viewport_size({"width": 390, "height": 844})
            page.evaluate("window.scrollTo(0,0)")
            expect(page.locator("#settings-panel")).to_be_hidden()
            expect(page.locator("#explore h1")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            if args.screenshots:
                page.screenshot(path=str(Path(args.screenshots) / "mobile.png"))
            page.locator("#settings-toggle").click()
            expect(page.locator("#settings-panel")).to_be_visible()
            page.reload()
            expect(page.locator(".post")).to_have_count(24)
            page.get_by_role("button", name="Experiments", exact=True).click()
            expect(page.locator("#feedback-count")).to_contain_text("1 saved ratings")
            page.locator("#clear-feedback").click()
            expect(page.locator("#feedback-count")).to_contain_text("0 saved ratings")
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    print(
        "PASS browser: comparison, explanations, ratings, exports, sweep, imports, text safety, empty state, mobile layout"
    )


if __name__ == "__main__":
    main()

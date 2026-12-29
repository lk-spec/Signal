"""Smoke-test the built application with a private temporary database."""

import os, socket, tempfile, threading, time
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright, expect


def run():
    os.environ.pop("DATABASE_URL", None)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        os.environ["SIGNAL_FILE"] = str(Path(tmp) / "browser.db")
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("server.api:app", log_level="error"))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        for _ in range(150):
            if server.started:
                break
            time.sleep(0.1)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
        page = browser.new_page(viewport={"width": 1370, "height": 948})
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def click(label):
            page.get_by_role("button", name=label, exact=True).click()

        try:
            page.goto(
                "http://127.0.0.1:" + str(sock.getsockname()[1]),
                wait_until="networkidle",
            )
            page.locator("[name=login]").fill("productlab")
            page.locator("[name=password]").fill("local-test-only")
            click("Create account")
            click("Load demo data")
            expect(page.locator(".stats strong").first).to_have_text("152")
            if os.getenv("PREVIEW"):
                page.screenshot(path=os.environ["PREVIEW"])
            click("Discover clusters")
            expect(page.get_by_text("Cosine silhouette", exact=False)).to_be_visible()
            page.locator(".topic").first.click()
            click("Draft PRD")
            editor = page.get_by_label("PRD", exact=True)
            expect(editor).to_be_visible()
            editor.fill(editor.input_value() + "\nPilot approved")
            page.get_by_label("Status", exact=True).select_option("In progress")
            click("Save new version")
            expect(page.get_by_label("Version", exact=True)).to_contain_text("v2")
            with page.expect_download() as event:
                click("Export text")
            assert "Pilot approved" in event.value.path().read_text()
            page.reload(wait_until="networkidle")
            click("Roadmap")
            page.locator(".topic").first.click()
            expect(editor).to_have_value(__import__("re").compile("Pilot approved"))
            click("Evidence")
            page.locator("[name=q]").fill("Why are receipts unavailable?")
            click("Search")
            expect(page.locator(".quote").first).to_contain_text("Neural cosine")
            click("Evaluation")
            expect(page.locator("main section")).to_have_count(3)
            page.get_by_label("Benchmark").select_option("development")
            expect(
                page.get_by_text("20 synthetic reports", exact=False)
            ).to_be_visible()
            click("Sources")
            page.locator('input[type="file"]').set_input_files(
                {
                    "name": "report.csv",
                    "mimeType": "text/csv",
                    "buffer": b"text,segment,source\nA new receipt,Starter,Tickets",
                }
            )
            click("Import file")
            expect(page.locator(".stats strong").first).to_have_text("153")
            page.set_viewport_size({"width": 390, "height": 844})
            for view in ["Overview", "Evidence", "Roadmap", "Evaluation", "Sources"]:
                click(view)
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), view
            click("productlab · Sign out")
            expect(page.locator("[name=login]")).to_be_visible()
            assert not errors, errors
            print("Browser checks passed")
        finally:
            browser.close()
            server.should_exit = True
            thread.join(5)


if __name__ == "__main__":
    run()

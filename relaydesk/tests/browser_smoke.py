"""Optional browser smoke test. Install playwright and its chromium browser first.

python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright, expect


def main():
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "RELAYDESK_DB": str(Path(tmp)/"browser.sqlite3"),
               "RELAYDESK_MODEL_ENABLED": "false"}
        port = 8765
        url = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "relaydesk.api:app",
                                 "--host", "127.0.0.1", "--port", str(port)], env=env)
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen(url+"/api/health",timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Server did not start")
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={"width":1440,"height":1000})
                errors=[]
                page.on("pageerror",lambda error: errors.append(str(error)))
                page.goto(url,wait_until="networkidle")
                page.locator("#source-text").wait_for()
                page.locator("[data-evidence]").first.click()
                assert page.locator("#source-text mark").count()==1
                page.locator("#new-message").click()
                page.locator("#message").fill("Hi 🔧 SV-1042 at Indiranagar. No cooling. Tomorrow morning.")
                page.locator("#process").click()
                page.locator("#new-dialog").wait_for(state="hidden")
                expect(page.locator("#source-text")).to_contain_text("Hi 🔧")
                page.locator("#draft").fill("Reviewed acknowledgement.")
                page.locator("#save-draft").click()
                page.get_by_text("Draft saved.",exact=True).wait_for()
                page.locator("#ack").check()
                page.locator("#approve").click()
                page.get_by_text("Handoff approved locally.",exact=True).wait_for()
                assert page.locator("#draft").get_attribute("readonly") is not None
                page.locator("#nav-eval").click()
                page.locator(".metric").first.wait_for()
                assert page.locator(".metric .value").all_text_contents()==["100%"]*4
                page.set_viewport_size({"width":390,"height":844})
                page.locator("#nav-inbox").click()
                assert page.locator("body").evaluate("(body) => body.scrollWidth <= window.innerWidth")
                assert not errors, errors
                browser.close()
            print("Browser smoke test passed")
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__=="__main__":
    main()

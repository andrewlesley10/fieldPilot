"""Run against an isolated loopback demo database."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

Path(".local").mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(f"http://127.0.0.1:{os.environ.get('FP_PORT', '8751')}/")
    page.wait_for_selector(".candidates")
    assert "Demo" in page.locator("#identity").inner_text()
    page.screenshot(path=".local/desk.png")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.screenshot(path=".local/mobile.png", full_page=True)
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.click("#new")
    page.fill("[name=title]", "New collector incident")
    page.fill("[name=description]", "D-12 weak suction. <script>throw Error('unsafe')</script>")
    page.click("#report .primary")
    page.wait_for_selector("h1:text('New collector incident')")
    page.click("[data-act=edit]")
    page.fill("[name=instruction]", "Check in with reception.")
    page.click("#edits .primary")
    page.wait_for_selector("pre:text('Check in with reception.')")
    page.click("[data-act=approve]")
    page.wait_for_selector(".success")
    page.click("[data-tab=Timeline]")
    page.wait_for_selector("section:has-text('WRITTEN_BACK')")
    page.click("#ops")
    page.wait_for_selector("h2:text('Agent activity')")
    assert not errors, errors
    browser.close()
    print("Verified desktop, mobile, safe ticket rendering, edit, approval, timeline")

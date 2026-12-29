# -*- coding: utf-8 -*-
"""生成 v0.2.0 的 README 截图。

用法：
  python app.py --no-window --port 8793 --data-dir .docs2-data --config-dir .docs2-config
  python tests/make_docs_screenshots_v2.py

`.docs2-data` 可从端到端测试生成的 `.v2e2e-data` 复制（演示数据：小悦同学、三篇日记、日程与便签）。
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8793"
TODAY_ISO = "2026-12-23"


def calm(page, ms=550):
    page.wait_for_timeout(ms)
    page.evaluate("() => { const t = document.querySelector('#toastRoot'); if (t) t.innerHTML = ''; }")


def shot(page, name):
    calm(page, 250)
    page.screenshot(path=str(OUT / name))
    print("saved", name)


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 920}, timezone_id="Asia/Shanghai", locale="zh-CN")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector(f".day-cell.is-selected[data-date='{TODAY_ISO}']")
    page.wait_for_function("() => !document.querySelector('#app')?.classList.contains('is-loading')", timeout=15000)
    calm(page, 650)
    shot(page, "home-light.png")

    gs = page.locator("#globalSearchInput")
    gs.fill("桂花")
    page.wait_for_function(
        "() => /找到/.test(document.querySelector('#globalSearchSummary').textContent) && document.querySelector('#globalSearchResults').textContent.includes('桂花拿铁配方')",
        timeout=8000,
    )
    shot(page, "search.png")

    gs.fill("初雪")
    page.wait_for_function(
        "() => /找到/.test(document.querySelector('#globalSearchSummary').textContent) && document.querySelector('#globalSearchResults').textContent.includes('初雪落在旧操场')",
        timeout=8000,
    )
    shot(page, "search-diary.png")
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.querySelector('#globalSearchPanel').hidden")
    page.locator("body").click(position={"x": 8, "y": 4})
    gs.fill("")
    page.wait_for_timeout(350)

    page.locator("#profileBtn").click()
    page.wait_for_selector("#settingsOverlay:not([hidden])")
    page.evaluate("() => { const d = document.querySelector('#drawerScroll'); if (d) d.scrollTop = 0; }")
    calm(page, 650)
    shot(page, "settings.png")
    page.locator("#exportBlock").scroll_into_view_if_needed()
    calm(page, 350)
    shot(page, "settings-export.png")
    page.locator("#systemBlock").scroll_into_view_if_needed()
    calm(page, 350)
    shot(page, "settings-system.png")
    page.locator("#settingsStorage").scroll_into_view_if_needed()
    calm(page, 350)
    shot(page, "settings-storage.png")
    page.locator("#closeSettingsBtn").click()
    page.wait_for_function("() => document.querySelector('#settingsOverlay').hidden")
    page.wait_for_timeout(450)

    page.locator("#quickThemeBtn").click()
    page.wait_for_timeout(700)
    shot(page, "home-dark.png")
    page.locator("#quickThemeBtn").click()
    page.wait_for_timeout(650)

    page.locator("#viewToggle [data-view='week']").click()
    page.wait_for_timeout(650)
    shot(page, "week-view.png")
    page.locator("#viewToggle [data-view='month']").click()
    page.wait_for_timeout(450)

    print("page errors:", errors or "none")
    browser.close()

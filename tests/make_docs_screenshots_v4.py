# -*- coding: utf-8 -*-
"""生成 v1.0.0 正式版的 README 截图（配合已写入演示数据的 .v4-docs-data，端口 8798）。"""
from pathlib import Path
from datetime import date, timedelta

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8798"
TODAY_ISO = date.today().isoformat()
START_ISO = (date.today() - timedelta(days=2)).isoformat()


def calm(page, ms=550):
    page.wait_for_timeout(ms)
    page.evaluate("() => { const t = document.querySelector('#toastRoot'); if (t) t.innerHTML = ''; }")


def shot(page, name):
    calm(page, 250)
    page.screenshot(path=str(OUT / name))
    print("saved", name)


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, timezone_id="Asia/Shanghai", locale="zh-CN")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector(f".day-cell.is-selected[data-date='{TODAY_ISO}']")
    page.wait_for_function("() => !document.querySelector('#app')?.classList.contains('is-loading')", timeout=15000)
    calm(page, 850)
    shot(page, "home-light.png")

    # 全局搜索：便签关键词 → 点击跳到对应日期
    gs = page.locator("#globalSearchInput")
    gs.fill("桂花")
    page.wait_for_function(
        "() => /找到/.test(document.querySelector('#globalSearchSummary').textContent) && document.querySelector('#globalSearchResults').textContent.includes('桂花') && document.querySelector('#globalSearchResults').textContent.includes('便签')",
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
    gs.blur()
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.querySelector('#globalSearchPanel').hidden")
    page.wait_for_timeout(350)

    # 自定义板块：带编辑/删除工具的自定义板块、编辑弹窗、删除确认
    page.locator("#addSectionBtn").scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    shot(page, "custom-section.png")
    page.locator("#addSectionBtn").click()
    page.wait_for_selector(".modal-section")
    page.locator("#sectionNameInput").fill("旅行计划")
    page.locator('[data-section-icon="star"]').click()
    calm(page, 400)
    shot(page, "custom-section-modal.png")
    page.keyboard.press("Escape")
    page.wait_for_selector(".modal-section", state="detached")
    page.wait_for_timeout(350)
    page.locator('.note-board .board-tool[data-action="edit-section"]').click()
    page.wait_for_selector(".modal-section")
    calm(page, 420)
    shot(page, "edit-board-modal.png")
    page.keyboard.press("Escape")
    page.wait_for_selector(".modal-section", state="detached")
    page.wait_for_timeout(350)
    page.locator('.note-board .board-tool[data-action="delete-section"]').click()
    page.wait_for_selector(".modal-confirm")
    calm(page, 420)
    shot(page, "delete-board-confirm.png")
    page.keyboard.press("Escape")
    page.wait_for_selector(".modal-confirm", state="detached")
    page.wait_for_timeout(350)

    # 设置抽屉
    page.locator("#profileBtn").click()
    page.wait_for_selector("#settingsOverlay:not([hidden])")
    page.evaluate("() => { const d = document.querySelector('#drawerScroll'); if (d) d.scrollTop = 0; }")
    calm(page, 650)
    shot(page, "settings.png")
    page.locator("#exportBlock").scroll_into_view_if_needed()
    page.locator("#exportStartInput").fill(START_ISO)
    page.locator("#exportStartInput").dispatch_event("change")
    page.locator("#exportEndInput").fill(TODAY_ISO)
    page.locator("#exportEndInput").dispatch_event("change")
    page.locator("#exportEndInput").blur()
    calm(page, 380)
    shot(page, "settings-export.png")
    page.locator("#systemBlock").scroll_into_view_if_needed()
    calm(page, 350)
    shot(page, "settings-system.png")
    page.locator("#settingsStorage").scroll_into_view_if_needed()
    calm(page, 350)
    shot(page, "settings-storage.png")
    page.evaluate("() => { const d = document.querySelector('#drawerScroll'); if (d) d.scrollTop = d.scrollHeight; }")
    calm(page, 350)
    shot(page, "about.png")
    page.locator("#closeSettingsBtn").click()
    page.wait_for_function("() => document.querySelector('#settingsOverlay').hidden")
    page.wait_for_timeout(450)

    # 日期推算弹窗
    page.locator("#calMenuBtn").click()
    page.wait_for_selector("#calMenuPopover:not([hidden])")
    page.locator('#calMenuPopover [data-tool="calc"]').click()
    page.wait_for_timeout(600)
    shot(page, "date-calc.png")
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)

    # 黑夜模式
    page.locator("#quickThemeBtn").click()
    page.wait_for_timeout(750)
    shot(page, "home-dark.png")
    page.locator("#quickThemeBtn").click()
    page.wait_for_timeout(650)

    # 周视图
    page.locator("#viewToggle [data-view='week']").click()
    page.wait_for_timeout(650)
    shot(page, "week-view.png")
    page.locator("#viewToggle [data-view='month']").click()
    page.wait_for_timeout(450)

    print("page errors:", errors or "none")
    browser.close()

# -*- coding: utf-8 -*-
"""生成 README 用的产品截图（依赖服务：8790 端口 + .docs-data/.docs-config 空白测试目录）。

用法：
  python app.py --no-window --port 8790 --data-dir .docs-data --config-dir .docs-config
  python tests/make_docs_screenshots.py
"""
import math
import struct
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8790"


def _make_fixtures():
    """测试素材与 e2e.py 一致；单独运行本脚本时也能自给自足。"""
    FIX.mkdir(parents=True, exist_ok=True)

    def make_png(path, w, h, top, bottom, accent):
        img = Image.new("RGB", (w, h), top)
        px = img.load()
        for y in range(h):
            for x in range(w):
                u = (y / max(1, h - 1) + x / max(1, w - 1)) / 2
                px[x, y] = tuple(int(top[i] * (1 - u) + bottom[i] * u) for i in range(3))
        d = ImageDraw.Draw(img)
        d.ellipse((w * 0.58, h * 0.12, w * 0.58 + h * 0.34, h * 0.12 + h * 0.34), fill=accent)
        d.polygon([(0, h), (w * 0.32, h * 0.52), (w * 0.56, h * 0.86), (w * 0.76, h * 0.6), (w, h)], fill=tuple(max(0, c - 30) for c in bottom))
        img.save(path)

    make_png(FIX / "avatar.png", 160, 160, (250, 190, 140), (184, 92, 58), (255, 236, 190))
    make_png(FIX / "background.png", 640, 400, (120, 160, 205), (246, 187, 157), (255, 244, 205))
    make_png(FIX / "photo.png", 420, 260, (175, 212, 190), (247, 214, 166), (255, 248, 225))


_make_fixtures()


def calm(page, ms=700):
    page.wait_for_timeout(ms)
    page.evaluate("() => { for (const sel of ['#toastRoot', '#toastLayer']) { const t = document.querySelector(sel); if (t) t.innerHTML = ''; } }")


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 920}, timezone_id="Asia/Shanghai", locale="zh-CN")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector(".day-cell")
    page.wait_for_timeout(700)
    today = date.fromisoformat(page.locator(".day-cell.is-today").first.get_attribute("data-date"))

    # 账号：林小满 + 自选头像
    page.locator("#profileBtn").click()
    page.wait_for_selector("#settingsOverlay:not([hidden])")
    page.locator("#usernameInput").fill("林小满")
    page.locator("#saveNameBtn").click()
    page.wait_for_timeout(450)
    page.set_input_files("#avatarInput", str(FIX / "avatar.png"))
    page.wait_for_selector("#profileAvatar img", timeout=6000)
    page.wait_for_timeout(500)
    page.evaluate("() => { const d = document.querySelector('#drawerScroll'); if (d) d.scrollTop = 0; }")
    page.wait_for_timeout(250)
    calm(page, 300)
    page.screenshot(path=str(OUT / "settings.png"))
    page.locator("#settingsStorage").scroll_into_view_if_needed()
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "settings-storage.png"))
    page.locator("#closeSettingsBtn").click()
    page.wait_for_timeout(500)

    # 今日日记：文字、天气、心情、图片
    body = page.locator("#diaryBody")
    body.click()
    page.keyboard.insert_text("今天把高数作业写完，傍晚的风很轻。")
    page.locator("#weatherBtn").click()
    page.locator('.weather-option[data-weather="partly"]').click()
    mb = page.locator("#moodBar").bounding_box()
    page.mouse.move(mb["x"] + mb["width"] * 0.5, mb["y"] + mb["height"] / 2)
    page.mouse.down()
    page.mouse.move(mb["x"] + mb["width"] * 0.86, mb["y"] + mb["height"] / 2, steps=10)
    page.mouse.up()
    page.locator('[data-insert="image"]').click()
    page.set_input_files("#insert-image-input", str(FIX / "photo.png"))
    page.wait_for_selector(".diary-body .diary-image img", timeout=8000)
    page.wait_for_timeout(1400)

    # 一条日程 → 今日待办
    page.locator("#addEventBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="event"]')
    page.locator("#eventTitle").fill("高数期中复习")
    page.locator("#eventTime").fill("19:30")
    page.locator("#eventNote").fill("图书馆三楼，带上错题本")
    page.locator("#eventSubmitBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="event"]', state="detached")
    page.wait_for_timeout(400)

    # 一条便签，并拖入日记正文（起点仍保留）
    page.locator("#addNoteBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="note"]')
    page.locator("#noteTitleInput").fill("给未来的一句话")
    page.locator("#noteContentInput").fill("慢慢来，比较快。\n把每一天过成一首长诗。")
    page.locator("#noteSubmitBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="note"]', state="detached")
    page.wait_for_timeout(500)
    diag = {}
    for _ in range(3):
        nb = page.locator(".note-card").first.bounding_box()
        db = page.locator("#diaryBody").bounding_box()
        page.mouse.move(nb["x"] + nb["width"] * 0.55, nb["y"] + 28)
        page.mouse.down()
        page.mouse.move(nb["x"] + nb["width"] * 0.55 - 28, nb["y"] + 24, steps=4)
        page.mouse.move(db["x"] + db["width"] * 0.5, db["y"] + db["height"] * 0.68, steps=20)
        page.wait_for_timeout(250)
        page.mouse.up()
        page.wait_for_timeout(500)
        if page.locator(".diary-body .sticky-embed").count() == 1:
            break
    page.wait_for_timeout(1200)
    page.evaluate("() => { const b = document.querySelector('#diaryBody'); if (b) b.scrollTop = 0; }")
    page.locator("#todayBtn").click()
    page.wait_for_timeout(500)
    calm(page, 3200)
    page.screenshot(path=str(OUT / "home-light.png"))

    # 黑夜简洁
    page.locator("#quickThemeBtn").click()
    page.wait_for_timeout(700)
    calm(page, 300)
    page.screenshot(path=str(OUT / "home-dark.png"))
    page.locator("#quickThemeBtn").click()
    page.wait_for_timeout(600)

    # 周视图
    page.locator('[data-view="week"]').click()
    page.wait_for_selector(".week-cell")
    calm(page, 500)
    page.screenshot(path=str(OUT / "week-view.png"))
    page.locator('[data-view="month"]').click()
    page.wait_for_selector(".day-cell")
    page.wait_for_timeout(400)

    # 搜索日期
    page.locator("#calMenuBtn").click()
    page.wait_for_timeout(200)
    page.locator('.cal-popover [data-tool="search"]').click()
    page.wait_for_selector('.modal-backdrop[data-modal="search"]')
    page.locator("#searchInput").fill("高数")
    page.wait_for_selector(".search-result", timeout=4000)
    calm(page, 300)
    page.screenshot(path=str(OUT / "search.png"))
    page.locator('#modalRoot [data-modal-close]').last.click()
    page.wait_for_timeout(300)

    # 日期推算
    page.locator("#calMenuBtn").click()
    page.wait_for_timeout(200)
    page.locator('.cal-popover [data-tool="calc"]').click()
    page.wait_for_selector('.modal-backdrop[data-modal="calc"]')
    page.locator("#calcStart").fill(today.isoformat())
    page.locator("#calcEnd").fill((today + timedelta(days=30)).isoformat())
    calm(page, 350)
    page.screenshot(path=str(OUT / "date-calc.png"))
    page.locator('#modalRoot [data-modal-close]').last.click()
    page.wait_for_timeout(300)

    # 自定义背景
    page.locator("#profileBtn").click()
    page.wait_for_selector("#settingsOverlay:not([hidden])")
    page.wait_for_timeout(350)
    page.set_input_files("#bgInput", str(FIX / "background.png"))
    page.wait_for_function("() => document.querySelector('#app').dataset.theme === 'custom'", timeout=8000)
    page.wait_for_timeout(500)
    calm(page, 350)
    page.screenshot(path=str(OUT / "settings-custom-bg.png"))
    page.locator("#closeSettingsBtn").click()
    page.wait_for_timeout(500)
    calm(page, 650)
    page.screenshot(path=str(OUT / "home-custom-bg.png"))

    print("sticky embeds:", page.locator(".diary-body .sticky-embed").count())
    print("console/page errors:", errors)
    print("saved:", sorted(p.name for p in OUT.glob("*.png")))
    browser.close()

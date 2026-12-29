# -*- coding: utf-8 -*-
"""朝夕 v0.2.0-beta 新功能回归：顶栏搜索、Word 导出、设置新区、板块拖动流畅度。

前置：以全新数据目录启动服务（建议端口 8792）。
运行：python -X utf8 tests/e2e_v2.py
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from docx import Document
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8792"
ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "tests" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)

passed = 0
failed = 0
console_errors = []


def check(cond, label, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  [ok]   {label}" + (f"（{detail}）" if detail else ""))
    else:
        failed += 1
        print(f"  [FAIL] {label}" + (f"（{detail}）" if detail else ""))


def api(method, path, payload=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_search(page, phrase):
    """等待异步搜索真正返回含指定文字的结果（避免把空闲建议或上一次结果误当成本次命中）。"""
    page.wait_for_function(
        """(kw) => {
            const sum = document.querySelector('#globalSearchSummary');
            if (!sum || sum.textContent.includes('正在翻找') || !sum.textContent.includes('找到')) return false;
            return [...document.querySelectorAll('#globalSearchResults .gs-result')].some(el => el.textContent.includes(kw));
        }""",
        arg=phrase,
        timeout=8000,
    )


def seed():
    boot = api("GET", "/api/bootstrap")
    today = date.fromisoformat(boot["today"])
    d_prev = today - timedelta(days=1)
    d_old = (today.replace(day=1) - timedelta(days=10))
    diaries = [
        (d_old, "初雪落在旧操场", "初雪落在旧操场，跑道像一条被折好的信纸。", "snowy", 38),
        (d_prev, "蓝莓松饼第一次成功", "蓝莓松饼第一次成功，厨房里都是黄油和果酱的味道。", "cloudy", 71),
        (today, "银河漫游指南读书笔记", "银河漫游指南读书笔记：宇宙很大，但今晚的热可可很暖。", "rainy", 42),
    ]
    for d, title, text, weather, mood in diaries:
        api("PUT", f"/api/diaries/{d.isoformat()}", {
            "contentHtml": f"<p>{title}</p><p>{text}</p>",
            "contentText": f"{title}\n{text}",
            "weather": weather,
            "mood": mood,
        })
    ev = api("POST", "/api/events", {
        "date": today.isoformat(), "time": "21:30", "title": "星轨观测夜",
        "note": "带上望远镜和热可可",
    })
    notes = [
        ("todo", "今天要买的东西", "牛奶、面包与一束洋桔梗", "sky"),
        ("spark", "桂花拿铁配方", "浓缩咖啡里加一勺桂花蜜。\n最后撒上干桂花。", "amber"),
        ("study", "高数复习", "第七章 微分方程\n错题整理到第 42 页。", "mint"),
    ]
    for sec, title, content, color in notes:
        api("POST", "/api/notes", {
            "date": today.isoformat(), "sectionId": sec, "title": title,
            "content": content, "color": color,
        })
    return boot, today, d_prev, d_old, diaries, ev


def main():
    print("\n== A. 全新数据：默认账号与界面 ==")
    boot, today, d_prev, d_old, diaries, ev = seed()
    today_iso, prev_iso, old_iso = today.isoformat(), d_prev.isoformat(), d_old.isoformat()
    print("  today:", today_iso, "| old diary:", old_iso)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, timezone_id="Asia/Shanghai", locale="zh-CN", accept_downloads=True)
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".day-cell")
        page.wait_for_function("() => !document.querySelector('#app')?.classList.contains('is-loading')", timeout=15000)
        page.wait_for_timeout(500)
        check(page.locator("#profileName").inner_text().strip() == "小柚同学", "全新数据默认用户名是「小柚同学」", page.locator("#profileName").inner_text())
        check(page.locator("#profileAvatar").inner_text().strip() == "柚", "默认头像为「柚」", page.locator("#profileAvatar").inner_text())
        check(page.locator("#globalSearchInput").is_visible(), "顶栏搜索框可见")
        page.screenshot(path=str(SHOTS / "v2-01-home.png"))

        print("\n== B. 顶栏搜索：跨类型检索、键盘操作、日期跳转 ==")
        gs = page.locator("#globalSearchInput")
        panel = page.locator("#globalSearchPanel")
        gs.fill("星轨")
        wait_search(page, "星轨观测夜")
        items = page.locator(".gs-result")
        txt = items.first.inner_text()
        check(items.count() == 1 and "星轨观测夜" in txt and "日程" in txt and "日记" not in txt, "搜索命中日程并标注类型", txt.replace("\n", " "))
        box_i, box_p = gs.bounding_box(), panel.bounding_box()
        check(box_p and box_p["y"] >= box_i["y"] + box_i["height"] - 2 and box_p["x"] >= 0 and box_p["x"] + box_p["width"] <= 1440, "搜索下拉紧贴搜索框并在视口内展开", f"panel x={box_p['x']:.0f}, y={box_p['y']:.0f}")
        page.screenshot(path=str(SHOTS / "v2-02-search-event.png"))
        page.keyboard.press("Enter")
        page.wait_for_function("() => document.querySelector('#globalSearchPanel').hidden")
        page.wait_for_timeout(350)
        check(page.locator("#globalSearchInput").input_value() == "", "回车跳转后自动收起并清空搜索框")
        check(page.locator(f".day-cell.is-selected[data-date='{today_iso}']").count() == 1, "回车跳转到结果对应日期")
        check(page.locator("#calTitle").count() == 1, "日历标题可用")

        # 便签关键词
        gs.fill("桂花")
        wait_search(page, "桂花拿铁配方")
        txt = page.locator(".gs-result").first.inner_text()
        check(page.locator(".gs-result").count() == 1 and "桂花拿铁配方" in txt and "便签" in txt, "搜索命中便签内容", txt.replace("\n", " "))
        page.locator(".gs-result").first.click()
        page.wait_for_function("() => document.querySelector('#globalSearchPanel').hidden")
        page.wait_for_timeout(250)
        check(page.locator(f".day-cell.is-selected[data-date='{today_iso}']").count() == 1, "点击搜索结果跳转到对应日期")
        check("桂花拿铁配方" in page.locator("#notesPanel").inner_text() or "桂花拿铁配方" in page.locator(".notes-panel").inner_text(), "对应日期的右侧便签同步显示")

        # 跨月日记 + 键盘上下选择
        gs.fill("初雪")
        wait_search(page, "初雪落在旧操场")
        txt = page.locator(".gs-result").first.inner_text()
        check("日记" in txt and "初雪落在旧操场" in txt, "搜索命中历史日记并摘要")
        page.screenshot(path=str(SHOTS / "v2-03-search-diary.png"))
        page.keyboard.press("Enter")
        page.wait_for_function("() => document.querySelector('#globalSearchPanel').hidden")
        page.wait_for_timeout(500)
        check(page.locator(f".day-cell.is-selected[data-date='{old_iso}']").count() == 1, "搜索可跳到其他月份的日期")
        check(f"{d_old.year}年{d_old.month}月" in page.locator("#calTitle").inner_text(), "跨月跳转后日历翻到对应月份", page.locator("#calTitle").inner_text())
        check("初雪落在旧操场" in page.locator("#diaryBody").inner_text(), "跨月跳转后日记区显示对应内容")

        # 无结果 + Ctrl+K + Esc
        gs.fill("绝对不存在的关键词xyz")
        page.wait_for_function("() => document.querySelector('.gs-empty b')?.textContent.includes('暂时没有找到')", timeout=8000)
        check("暂时没有找到" in page.locator(".gs-empty").inner_text(), "无结果时展示空状态")
        page.keyboard.press("Escape")
        page.wait_for_function("() => document.querySelector('#globalSearchPanel').hidden")
        page.locator("body").click(position={"x": 8, "y": 4})
        page.keyboard.press("Control+k")
        page.wait_for_timeout(200)
        check(page.evaluate("() => document.activeElement?.id") == "globalSearchInput", "Ctrl+K 聚焦顶栏搜索")
        check(page.locator("#globalSearchPanel").is_visible(), "Ctrl+K 展开搜索面板")
        page.keyboard.press("Escape")
        page.keyboard.press("Control+k")
        gs.fill("元旦")
        wait_search(page, "元旦")
        check("元旦" in page.locator(".gs-result").first.inner_text(), "节日关键词可检索（元旦）", f"{page.locator('.gs-result').count()} 条")
        page.keyboard.press("Escape")

        # 高阶：↑↓ 切换活动项
        gs.fill("的")
        page.wait_for_function("() => { const s=document.querySelector('#globalSearchSummary'); return s && s.textContent.includes('找到') && !s.textContent.includes('正在翻找') && document.querySelectorAll('.gs-result').length >= 2; }", timeout=8000)
        before_idx = page.locator(".gs-result.is-active").get_attribute("data-gs-index")
        page.keyboard.press("ArrowDown")
        after_idx = page.locator(".gs-result.is-active").get_attribute("data-gs-index")
        check(before_idx == "0" and after_idx == "1", "搜索结果支持 ↑↓ 键盘切换", f"{before_idx}→{after_idx}")
        page.keyboard.press("Escape")

        print("\n== C. 设置：通用导出、系统与启动 ==")
        page.locator("#profileBtn").click()
        page.wait_for_selector("#settingsOverlay:not([hidden])")
        page.wait_for_timeout(500)
        sections = page.locator("#settingsBody > .settings-section .section-heading h3, .settings-section .section-heading h3").all_inner_texts()
        print("  settings headings:", [s.replace("\n", " ") for s in sections[:12]])
        check(page.locator("#exportWordBtn").is_visible() and "导出为 Word 文档" in page.locator("#exportWordBtn").inner_text(), "通用中出现「导出为 Word 文档」按钮")
        check(page.locator("#exportCount").inner_text().strip() == "共 3 篇", "导出摘要显示日记篇数", page.locator("#exportCount").inner_text())
        check(page.locator("#traySwitch").count() == 1 and page.locator("#autoStartSwitch").count() == 1, "设置中新增系统托盘常驻与开机自启动开关")
        check(page.locator("#traySwitch").is_disabled() and page.locator("#autoStartSwitch").is_disabled(), "浏览器预览模式下系统开关禁用并说明仅桌面版可用")
        order = page.evaluate("""() => {
          const ids = ['settingsAccount','exportBlock','systemBlock','settingsStorage','settingsAbout'];
          const found = ids.map(id => document.getElementById(id));
          return found.map(el => el ? el.getBoundingClientRect().top : null);
        }""")
        print("  section positions:", order)
        check(all(v is not None for v in order) and order == sorted(order), "设置顺序：账号 → 通用(含导出与系统) → 存储 → 关于")
        page.screenshot(path=str(SHOTS / "v2-04-settings.png"))
        page.locator("#exportBlock").scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / "v2-05-settings-export.png"))

        print("\n== D. 导出 Word：浏览器下载、日期顺序、内容完整性 ==")
        dl_path = ROOT / "tests" / "_v2_download.docx"
        if dl_path.exists():
            dl_path.unlink()
        page.locator("#exportWordBtn").scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        with page.expect_download(timeout=20000) as dl_info:
            page.locator("#exportWordBtn").click()
        dl = dl_info.value
        dl.save_as(str(dl_path))
        check(dl_path.exists() and dl_path.stat().st_size > 5000, "点击导出按钮触发浏览器下载 .docx", f"{dl_path.stat().st_size} bytes")
        check(dl.suggested_filename == f"朝夕日记_{today_iso}.docx", "下载文件名为 朝夕日记_日期.docx", dl.suggested_filename)
        doc = Document(str(dl_path))
        paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        joined = "\n".join(paras)
        idx_old = next((i for i, t in enumerate(paras) if "初雪落在旧操场" in t), -1)
        idx_prev = next((i for i, t in enumerate(paras) if "蓝莓松饼第一次成功" in t), -1)
        idx_today = next((i for i, t in enumerate(paras) if "银河漫游指南读书笔记" in t), -1)
        check("朝夕" in joined and "日记合集" in joined and "共 3 篇" in joined, "Word 文档包含品牌封面与篇数统计")
        check(0 <= idx_old < idx_prev < idx_today, "Word 中日记严格按日期升序排列", f"位置 {idx_old} < {idx_prev} < {idx_today}")
        check(f"{d_old.year}年{d_old.month}月{d_old.day}日" in joined and f"{today.year}年{today.month}月{today.day}日" in joined, "Word 标题含完整日期")
        check("天气" in joined and "心情" in joined and "字数" in joined, "Word 保留天气、心情与字数元信息")
        check("牛奶、面包" not in joined and "桂花拿铁" not in joined, "便签侧栏内容不会混入日记正文")
        page.wait_for_timeout(500)
        page.screenshot(path=str(SHOTS / "v2-06-export-done.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(450)
        check(page.locator("#settingsOverlay").is_hidden(), "Esc 关闭设置面板")

        print("\n== E. 回到今天 & 便签板块拖动排序 ==")
        page.locator("#todayBtn").click()
        page.wait_for_timeout(500)
        check(page.locator(f".day-cell.is-selected[data-date='{today_iso}']").count() == 1, "回到今天")
        boards = page.locator("#notesBoards .note-board")
        order_before = boards.evaluate_all("els => els.map(e => e.dataset.sectionId)")
        check(order_before == ["todo", "spark", "study"], "默认板块顺序", " → ".join(order_before))
        check(page.locator(".note-card").count() >= 3, "今日便签全部出现")
        check("星轨观测夜" in page.locator(".note-board[data-section-id='todo']").inner_text(), "日历日程出现在今日待办板块")
        page.screenshot(path=str(SHOTS / "v2-07-boards-before.png"))

        # 记录拖拽期间动画统计：首板拖到末尾
        first_handle = page.locator(".note-board[data-section-id='todo'] .board-drag-handle")
        hb = first_handle.bounding_box()
        last_board = page.locator(".note-board[data-section-id='study']")
        lb = last_board.bounding_box()
        target_x = hb["x"] + hb["width"] / 2
        target_y = min(lb["y"] + lb["height"] - 14, 1000 - 110)
        print(f"  drag handle ({hb['x']:.0f},{hb['y']:.0f}) → ({target_x:.0f},{target_y:.0f}); last board y={lb['y']:.0f},h={lb['height']:.0f}")
        page.evaluate("""() => {
          window.__v2drag = {flips: 0, raf: [], start: performance.now()};
          const orig = Element.prototype.animate;
          Element.prototype.animate = function(keyframes, opts) {
            if (this.classList && this.classList.contains('note-board') && this._boardFlipAnim !== undefined) window.__v2drag.flips++;
            return orig.call(this, keyframes, opts);
          };
          let last = performance.now();
          window.__v2dragLoop = (t) => { window.__v2drag.raf.push(Math.round((t - last) * 10) / 10); last = t; if (!window.__v2drag.done) requestAnimationFrame(window.__v2dragLoop); };
          requestAnimationFrame(window.__v2dragLoop);
        }""")
        page.mouse.move(hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2)
        page.mouse.down()
        page.wait_for_timeout(90)
        page.mouse.move(target_x, hb["y"] + hb["height"] / 2 + 14, steps=4)
        page.wait_for_timeout(60)
        page.mouse.move(target_x, target_y, steps=18)
        page.wait_for_timeout(110)
        dragging = page.locator(".note-board[data-section-id='todo']").get_attribute("class") or ""
        check("is-board-dragging" in dragging, "按住板块手柄拖动时进入轻量拖动状态")
        page.screenshot(path=str(SHOTS / "v2-08-board-dragging.png"))
        page.mouse.up()
        page.wait_for_timeout(360)
        page.evaluate("() => { window.__v2drag.done = true; }")
        order_after = boards.evaluate_all("els => els.map(e => e.dataset.sectionId)")
        check(order_after != order_before and order_after[-1] == "todo" and set(order_after) == {"todo", "spark", "study"}, "拖动首个板块到末尾后顺序实时更新", " → ".join(order_after))
        anim = page.evaluate("""() => ({flips: window.__v2drag.flips, raf: window.__v2drag.raf, dur: getComputedStyle(document.querySelector('.note-board')).transitionDuration})""")
        check(anim["flips"] >= 1, "其余板块用 FLIP transform 补间平滑让位", f"触发 {anim['flips']} 次")
        # 落位动画与位置
        settle = page.evaluate("""() => { const b = document.querySelector('.note-board[data-section-id=\"todo\"]'); const r = b.getBoundingClientRect(); return {anim: !!b._boardDropAnim, transform: b.style.transform, bottom: r.bottom, vw: innerWidth}; }""")
        check(settle["anim"] or settle["transform"] == "", "拖拽结束有落位动画并清理行内 transform")
        page.wait_for_timeout(450)
        r = page.evaluate("""() => { const b = document.querySelector('.note-board[data-section-id=\"todo\"]'); const r = b.getBoundingClientRect(); return {top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), winH: innerHeight}; }""")
        print("  dropped board rect:", r, "| rAF samples:", len(anim["raf"]), "| max frame gap ms:", max(anim["raf"]) if anim["raf"] else None)
        check(r["bottom"] <= r["winH"] + 2, "拖到末尾的板块落位后完整出现在视口内", f"bottom={r['bottom']} ≤ {r['winH']}")
        page.screenshot(path=str(SHOTS / "v2-09-boards-after.png"))
        order_api = api("GET", "/api/bootstrap")["data"]["sectionOrder"]
        check(order_api == order_after, "新板块顺序已持久化到后端", " → ".join(order_api))
        page.reload(wait_until="networkidle")
        page.wait_for_selector(".note-board")
        page.wait_for_function("() => !document.querySelector('#app')?.classList.contains('is-loading')", timeout=15000)
        page.wait_for_timeout(500)
        order_reload = page.locator("#notesBoards .note-board").evaluate_all("els => els.map(e => e.dataset.sectionId)")
        check(order_reload == order_after, "刷新后板块顺序保持", " → ".join(order_reload))

        browser.close()

    print("\n== 控制台错误 ==")
    if console_errors:
        for e in console_errors:
            print("  ", e)
        print(f"  共 {len(console_errors)} 条")
    else:
        print("  无")
    print(f"\n通过 {passed} 项，失败 {failed} 项，控制台错误 {len(console_errors)} 条")
    sys.exit(1 if failed or console_errors else 0)


if __name__ == "__main__":
    main()

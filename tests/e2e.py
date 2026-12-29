# -*- coding: utf-8 -*-
"""朝夕 · 端到端界面回归脚本（Playwright + 无头 Chromium）。

运行前先启动一个使用测试数据目录的服务：
  python app.py --no-window --port 8787 --data-dir .test-data --config-dir .test-config
然后：
  python tests/e2e.py
"""
import io
import json
import math
import shutil
import struct
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8787"
SHOTS = ROOT / "tests" / "screenshots"
FIX = ROOT / "tests" / "fixtures"
SHOTS.mkdir(parents=True, exist_ok=True)
FIX.mkdir(parents=True, exist_ok=True)


def make_png(path, w, h, top, bottom, accent):
    img = Image.new("RGB", (w, h), top)
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for x in range(w):
            s = x / max(1, w - 1)
            u = (t + s) / 2
            px[x, y] = tuple(int(top[i] * (1 - u) + bottom[i] * u) for i in range(3))
    d = ImageDraw.Draw(img)
    d.ellipse((w * 0.58, h * 0.12, w * 0.58 + h * 0.34, h * 0.12 + h * 0.34), fill=accent)
    d.polygon([(0, h), (w * 0.32, h * 0.52), (w * 0.56, h * 0.86), (w * 0.76, h * 0.6), (w, h)], fill=tuple(max(0, c - 30) for c in bottom))
    img.save(path)


def wav_bytes(seconds=0.35, rate=8000):
    frames = int(seconds * rate)
    samples = b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * 440 * i / rate))) for i in range(frames))
    return b"RIFF" + struct.pack("<I", 36 + len(samples)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(samples)) + samples


make_png(FIX / "avatar.png", 160, 160, (250, 190, 140), (184, 92, 58), (255, 236, 190))
make_png(FIX / "background.png", 640, 400, (120, 160, 205), (246, 187, 157), (255, 244, 205))
make_png(FIX / "photo.png", 420, 260, (175, 212, 190), (247, 214, 166), (255, 248, 225))
(FIX / "voice.wav").write_bytes(wav_bytes())
(FIX / "notes.txt").write_text("线性代数复习提纲\n特征值与特征向量\n", encoding="utf-8")

TODAY = date(2026, 12, 23)
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
PREV_DAY = (TODAY - timedelta(days=1)).isoformat()
# 如果测试恰好在别的日子运行，则从页面读取今天，覆盖默认值。

errors = []
console_errors = []
checks = []


def expect(cond, msg):
    if not cond:
        errors.append(msg)
        print("  [FAIL]", msg)
    else:
        checks.append(msg)
        print("  [ok]  ", msg)


def api(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def shot(page, name, full=False):
    page.screenshot(path=str(SHOTS / name), full_page=full)


def wait_idle(page, ms=1050):
    page.wait_for_timeout(ms)


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 920}, timezone_id="Asia/Shanghai", locale="zh-CN", accept_downloads=True)
    page = ctx.new_page()
    page.on("console", lambda m: console_errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: console_errors.append(f"pageerror: {e}"))
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector(".day-cell")
    page.wait_for_timeout(600)

    # ---------------------------------------------------------------- 首页与日历
    print("\n== 1. 首页加载与日历 ==")
    today_iso = page.locator(".day-cell.is-today").first.get_attribute("data-date")
    TODAY = date.fromisoformat(today_iso)
    TOMORROW = (TODAY + timedelta(days=1)).isoformat()
    PREV_DAY = (TODAY - timedelta(days=1)).isoformat()
    print("  今天 =", today_iso)
    expect(page.locator(".day-cell").count() == 42, "月视图渲染 42 个日期格")
    expect(page.locator(".day-cell.is-today.is-selected").count() == 1, "今天默认选中")
    expect(page.locator("#diaryBody").get_attribute("contenteditable") == "true", "今日日记自动进入编辑状态")
    expect(page.locator("#diaryDateChip").inner_text().replace(" ", "") == f"{TODAY.month}月{TODAY.day}日", "日记标题与选中日期一致")
    clock = page.locator("#notesClock").inner_text()
    expect(bool(__import__("re").match(r"^\d{2}:\d{2}:\d{2}$", clock)), f"右侧便签栏当天显示到秒的实时时间（{clock}）")
    expect(page.locator(".cal-popover").is_hidden(), "更多工具小窗默认隐藏")
    shot(page, "01-home-empty.png")
    # 检查小窗在点击后贴近按钮
    page.locator("#calMenuBtn").click()
    page.wait_for_timeout(250)
    expect(page.locator(".cal-popover").is_visible(), "点击三点打开更多工具小窗")
    btn_box = page.locator("#calMenuBtn").bounding_box()
    pop_box = page.locator(".cal-popover").bounding_box()
    expect(pop_box is not None and btn_box is not None and abs(pop_box["x"] + pop_box["width"] - (btn_box["x"] + btn_box["width"])) < 60 and 0 <= pop_box["y"] - (btn_box["y"] + btn_box["height"]) < 35, "小窗在三点按钮附近弹出")
    shot(page, "02-cal-popover.png")
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    expect(page.locator(".cal-popover").is_hidden(), "Esc 关闭小窗")
    # 检查月历中农历/节日文字未被裁切
    clipped = page.evaluate(
        """() => {
            const out = [];
            for (const cell of document.querySelectorAll('.day-cell')) {
                const cr = cell.getBoundingClientRect();
                for (const sel of ['.day-num', '.day-label']) {
                    const el = cell.querySelector(sel);
                    if (!el) continue;
                    const r = el.getBoundingClientRect();
                    if (r.bottom > cr.bottom + 0.6 || r.top < cr.top - 0.6) out.push(cell.dataset.date + ' ' + sel + ' ' + (r.bottom - cr.bottom).toFixed(1));
                }
            }
            return out;
        }"""
    )
    expect(len(clipped) == 0, "月历日期数字与农历/节日标签无溢出裁切 " + (" ".join(clipped[:4]) if clipped else ""))
    # 节日存在性（12 月有冬至/平安夜等；只检查有文字即可）
    labels = page.locator(".day-label").all_inner_texts()
    expect(any(t.strip() for t in labels), "日期下方显示农历/节日文字")

    # ---------------------------------------------------------------- 写日记、天气、心情
    print("\n== 2. 今日日记：输入、字数、天气、心情、附件、自动保存 ==")
    body = page.locator("#diaryBody")
    body.click()
    page.keyboard.insert_text("今天把高数作业写完，傍晚的风很轻。")
    page.wait_for_timeout(250)
    expect("23 字" in page.locator("#diaryWordCount").inner_text() or page.locator("#diaryWordCount").inner_text().endswith("字"), "字数实时更新（含标点）：" + page.locator("#diaryWordCount").inner_text())
    wc_before = int(page.locator("#diaryWordCount").inner_text().replace("字", "").replace(" ", ""))
    expect(wc_before == 17, f"字数按含标点统计为 17（实际 {wc_before}）")
    # 天气
    page.locator("#weatherBtn").click()
    page.wait_for_timeout(150)
    expect(page.locator("#weatherMenu").is_visible(), "点击天气展开选项")
    page.locator('.weather-option[data-weather="partly"]').click()
    page.wait_for_timeout(200)
    expect("多云" in page.locator("#weatherBtn").inner_text(), "天气切换为多云")
    # 心情拖动
    mb = page.locator("#moodBar").bounding_box()
    page.mouse.move(mb["x"] + mb["width"] * 0.5, mb["y"] + mb["height"] / 2)
    page.mouse.down()
    page.mouse.move(mb["x"] + mb["width"] * 0.84, mb["y"] + mb["height"] / 2, steps=8)
    page.mouse.move(mb["x"] + mb["width"] * 0.88, mb["y"] + mb["height"] / 2, steps=3)
    page.mouse.up()
    mood_now = int(page.locator("#moodBar").get_attribute("aria-valuenow"))
    expect(mood_now >= 75, f"鼠标拖动心情条到暖色一侧（当前 {mood_now}）")
    expect(page.locator("#moodCaption").inner_text() in ("平静", "愉快", "开心"), "心情文案同步：" + page.locator("#moodCaption").inner_text())
    # 附件：图片、语音、文件
    page.locator('[data-insert="image"]').click()
    page.set_input_files("#insert-image-input", str(FIX / "photo.png"))
    page.wait_for_selector(".diary-body .diary-image img", timeout=8000)
    page.wait_for_timeout(300)
    page.set_input_files("#insert-audio-input", str(FIX / "voice.wav"))
    page.wait_for_selector(".diary-body .diary-audio", timeout=8000)
    page.set_input_files("#insert-file-input", str(FIX / "notes.txt"))
    page.wait_for_selector(".diary-body .diary-file", timeout=8000)
    page.wait_for_timeout(400)
    expect(page.locator(".diary-body .diary-image img").count() == 1, "日记正文插入图片附件")
    expect(page.locator(".diary-body .diary-audio audio").count() == 1, "日记正文插入语音附件")
    expect("notes.txt" in page.locator(".diary-body .diary-file").inner_text(), "日记正文插入普通文件附件")
    img_ok = page.evaluate("() => { const im = document.querySelector('.diary-body .diary-image img'); return im ? im.complete && im.naturalWidth > 0 : false; }")
    expect(img_ok, "插入的图片可从本机附件地址正常加载")
    wait_idle(page, 1200)
    expect("已保存" in page.locator("#saveState").inner_text(), "日记自动保存完成")
    expect("has-diary" in (page.locator(f'.day-cell[data-date="{today_iso}"]').get_attribute("class") or ""), "有日记的日期在月历中标记（has-diary）")
    last_edited = page.locator("#diaryLastEdited").inner_text()
    expect(bool(__import__("re").search(r"\d{1,2}:\d{2}", last_edited)), "左上角显示最后编辑时间到分钟：" + last_edited)
    expect(page.locator(".count-divider").inner_text().strip() == "|", "编辑时间与字数以 | 分隔")
    shot(page, "03-diary-filled.png")
    # 切换未来日期
    print("\n== 3. 未来日期与历史日期 ==")
    page.locator(f'.day-cell[data-date="{TOMORROW}"]').click()
    page.wait_for_timeout(400)
    expect(not page.locator("#editDiaryBtn").is_enabled(), "未来日期编辑按钮禁用（灰色）")
    expect(page.locator("#diaryState").inner_text().find("还未发生之事，请勿匆匆下笔") >= 0, "未来日期正文显示「还未发生之事，请勿匆匆下笔」")
    expect(page.locator("#diaryBody").get_attribute("contenteditable") == "false", "未来日期不可编辑")
    expect(page.locator("#notesClock").inner_text().strip() == "", "非当天侧边栏不显示当前时间")
    expect(page.locator("#notesDateHeading").inner_text().strip() == f"{date.fromisoformat(TOMORROW).month}月{date.fromisoformat(TOMORROW).day}日", "侧边栏切换为未来日期标题")
    edit_color_future = page.locator("#editDiaryBtn").evaluate("el => getComputedStyle(el).cursor + '|' + getComputedStyle(el).backgroundColor + '|' + getComputedStyle(el).opacity")
    print("   future edit button:", edit_color_future)
    shot(page, "04-future-day.png")
    # 点击历史日期
    page.locator(f'.day-cell[data-date="{PREV_DAY}"]').click()
    page.wait_for_timeout(400)
    expect(page.locator("#diaryState").inner_text().find("当日只有流星划过，尚未落笔") >= 0, "无日记的历史日期显示文艺空状态")
    expect(page.locator("#editDiaryBtn").is_enabled() and "is-editing" not in (page.locator("#editDiaryBtn").get_attribute("class") or ""), "历史日期编辑按钮可用（绿色）但未自动编辑")
    expect(page.locator("#diaryBody").get_attribute("contenteditable") == "false", "历史日期需点击编辑才进入编辑")
    page.locator("#editDiaryBtn").click()
    page.wait_for_timeout(250)
    expect(page.locator("#diaryBody").get_attribute("contenteditable") == "true", "点击编辑后历史日记进入编辑状态")
    page.locator("#diaryBody").click()
    page.keyboard.insert_text("补记：昨天读完了《小王子》最后一章。")
    wait_idle(page, 1300)
    expect(page.locator("#editDiaryBtn").is_enabled(), "保存期间编辑按钮保持可用")
    page.locator("#editDiaryBtn").click()
    page.wait_for_timeout(500)
    expect(page.locator("#diaryBody").get_attribute("contenteditable") == "false", "点击完成后退出编辑")
    expect("has-diary" in (page.locator(f'.day-cell[data-date="{PREV_DAY}"]').get_attribute("class") or ""), "昨日补写的日记在月历中变黑加粗标记")
    shot(page, "05-past-day-filled.png")
    # 回到今天
    page.locator("#todayBtn").click()
    page.wait_for_timeout(400)
    expect(page.locator(".day-cell.is-today.is-selected").count() == 1 and page.locator("#diaryBody").get_attribute("contenteditable") == "true", "回到今天后自动恢复编辑")
    expect("高数作业" in page.locator("#diaryBody").inner_text(), "切回今天后正文、附件仍在")

    # ---------------------------------------------------------------- 周视图
    print("\n== 4. 周视图切换 ==")
    page.locator('[data-view="week"]').click()
    page.wait_for_selector(".week-cell")
    page.wait_for_timeout(350)
    expect(page.locator(".week-cell").count() == 7, "周视图显示 7 天")
    expect(page.locator(".week-cell.is-today").count() == 1, "周视图标出今天")
    shot(page, "06-week-view.png")
    page.locator(f'.week-cell[data-date="{TOMORROW}"]').click()
    page.wait_for_timeout(400)
    expect(page.locator("#diaryDateChip").inner_text() == f"{date.fromisoformat(TOMORROW).month}月{date.fromisoformat(TOMORROW).day}日", "周视图点击日期联动下方日记")
    page.locator("#todayBtn").click()
    page.wait_for_timeout(300)
    page.locator('[data-view="month"]').click()
    page.wait_for_selector(".day-cell")
    page.wait_for_timeout(350)
    expect(page.locator(".week-cell").count() == 0, "可切回月视图")
    page.locator("#todayBtn").click()
    page.wait_for_timeout(250)

    # ---------------------------------------------------------------- 日程
    print("\n== 5. 创建日程 → 今日待办 ==")
    page.locator("#addEventBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="event"]')
    page.locator("#eventTitle").fill("高数期中复习")
    page.locator("#eventTime").fill("19:30")
    page.locator("#eventNote").fill("图书馆三楼，带上错题本")
    shot(page, "07-event-modal.png")
    page.locator("#eventSubmitBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="event"]', state="detached")
    page.wait_for_timeout(350)
    expect(page.locator(".todo-item").count() == 1 and "高数期中复习" in page.locator(".todo-item").first.inner_text(), "新日程出现在今日待办")
    expect("高数期中复习" in page.locator('.note-board[data-section-id="todo"]').inner_text(), "日程显示在今日待办板块")
    expect(page.locator(f'.day-cell[data-date="{today_iso}"] .day-dot').count() >= 1, "日历当天显示日程圆点")
    # 勾选完成
    page.locator(".todo-check").first.click()
    page.wait_for_timeout(400)
    expect("is-done" in (page.locator(".todo-item").first.get_attribute("class") or ""), "待办勾选后显示完成态")
    page.locator(".todo-check").first.click()
    page.wait_for_timeout(300)
    # 再建一条明天的日程，检查只属于明天
    page.locator("#addEventBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="event"]')
    page.locator("#eventTitle").fill("晨跑三公里")
    page.locator("#eventDate").fill(TOMORROW)
    page.locator("#eventTime").fill("07:00")
    page.locator("#eventSubmitBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="event"]', state="detached")
    page.wait_for_timeout(300)
    expect("晨跑三公里" not in page.locator(".todo-item").first.inner_text() and page.locator(".todo-item").count() == 1, "明日日程不混入今日待办")
    page.locator(f'.day-cell[data-date="{TOMORROW}"]').click()
    page.wait_for_timeout(400)
    expect(page.locator(".todo-item").count() == 1 and "晨跑三公里" in page.locator(".todo-item").first.inner_text(), "切到明日，待办切换为明日日程")
    shot(page, "08-tomorrow-todo.png")
    page.locator("#todayBtn").click()
    page.wait_for_timeout(350)
    # 删除明日日程测试：先切到明日
    page.locator(f'.day-cell[data-date="{TOMORROW}"]').click()
    page.wait_for_timeout(350)
    page.locator('.todo-delete').first.click()
    page.wait_for_selector('.modal-backdrop[data-modal="confirm"]')
    page.locator("#confirmOkBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="confirm"]', state="detached")
    page.wait_for_timeout(350)
    expect(page.locator(".todo-item").count() == 0, "删除日程后从待办中消失")
    page.locator("#todayBtn").click()
    page.wait_for_timeout(350)

    # ---------------------------------------------------------------- 便签
    print("\n== 6. 便签：新增、拖拽换板块、拖入日记 ==")
    page.locator("#addNoteBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="note"]')
    expect(page.locator("#noteSectionSelect option").count() >= 3, "新增便签时可选择板块")
    page.locator("#noteTitleInput").fill("给未来的一句话")
    page.locator("#noteContentInput").fill("慢慢来，比较快。\n把每一天过成一首长诗。")
    shot(page, "09-note-modal.png")
    page.locator("#noteSubmitBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="note"]', state="detached")
    page.wait_for_timeout(450)
    note = page.locator(".note-card").first
    expect(page.locator(".note-card").count() == 1, "新增便签出现在侧边栏")
    expect("慢慢来，比较快" in note.inner_text() and "给未来的一句话" in note.inner_text(), "便签标题和正文正确渲染")
    src_board = note.evaluate("el => el.closest('.note-board').dataset.sectionId")
    target_board = "study" if src_board != "study" else "life"
    nb = note.bounding_box()
    tb = page.locator(f'.note-board[data-section-id="{target_board}"] .board-head').bounding_box()
    page.mouse.move(nb["x"] + nb["width"] * 0.55, nb["y"] + 28)
    page.mouse.down()
    page.mouse.move(nb["x"] + nb["width"] * 0.55 - 20, nb["y"] + 40, steps=4)
    page.mouse.move(tb["x"] + tb["width"] * 0.5, tb["y"] + tb["height"] * 0.5, steps=14)
    page.wait_for_timeout(200)
    shot(page, "10-note-dragging.png")
    page.mouse.up()
    page.wait_for_timeout(700)
    moved = page.locator(".note-card").first.evaluate("el => el.closest('.note-board').dataset.sectionId")
    expect(moved == target_board, f"左键拖拽便签到另一个板块（{src_board} → {target_board}）")
    expect(page.locator(".note-card").count() == 1, "拖拽更换板块不会复制便签")
    # 刷新核对数据持久化
    wait_idle(page, 500)
    boot = page.evaluate("() => fetch('/api/bootstrap').then(r => r.json())")
    note_api = boot["notes"][0] if "notes" in boot else boot.get("data", {}).get("notes", [{}])[0]
    expect(note_api.get("sectionId") == target_board, "便签新板块已写入后端存储")
    # 拖入日记
    page.locator("#diaryBody").scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    nb = page.locator(".note-card").first.bounding_box()
    db = page.locator("#diaryBody").bounding_box()
    page.mouse.move(nb["x"] + nb["width"] * 0.55, nb["y"] + 28)
    page.mouse.down()
    page.mouse.move(nb["x"] + nb["width"] * 0.55 - 28, nb["y"] + 24, steps=4)
    page.mouse.move(db["x"] + db["width"] * 0.5, db["y"] + db["height"] * 0.62, steps=22)
    page.wait_for_timeout(250)
    expect("drop-target" in (page.locator("#diaryFrame").get_attribute("class") or ""), "将便签拖到日记正文上方时出现落点提示")
    shot(page, "11-note-over-diary.png")
    page.mouse.up()
    page.wait_for_timeout(500)
    embeds = page.locator(".diary-body .sticky-embed")
    expect(embeds.count() == 1, "松手后便签以嵌入块形式停留在日记正文")
    expect("慢慢来，比较快" in embeds.first.inner_text() and "给未来的一句话" in embeds.first.inner_text(), "日记内保留便签标题与正文")
    expect(page.locator(".note-card").count() == 1, "拖入日记后原便签仍在侧边栏（复制而非移除）")
    wait_idle(page, 1300)
    shot(page, "12-note-copied-to-diary.png")
    # 板块排序：把 study 板块向上拖到 life 之前（或第一个板块之前）
    order_before = page.locator(".note-board").evaluate_all("els => els.map(e => e.dataset.sectionId)")
    print("  boards before:", order_before)
    if len(order_before) >= 2:
        moving = order_before[0]
        target = order_before[-1]
        hb = page.locator(f'.note-board[data-section-id="{moving}"] .board-drag-handle').bounding_box()
        tbb = page.locator(f'.note-board[data-section-id="{target}"]').bounding_box()
        page.mouse.move(hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2)
        page.mouse.down()
        page.mouse.move(hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2 + 8, steps=3)
        page.mouse.move(tbb["x"] + tbb["width"] / 2, tbb["y"] + tbb["height"] - 8, steps=18)
        page.wait_for_timeout(200)
        page.mouse.up()
        page.wait_for_timeout(600)
        order_after = page.locator(".note-board").evaluate_all("els => els.map(e => e.dataset.sectionId)")
        print("  boards after:", order_after)
        expect(order_after != order_before and order_after[-1] == moving, "按住板块拖动手柄可调整板块上下顺序")
    shot(page, "13-notes-after-drag.png")

    # ---------------------------------------------------------------- 金句
    print("\n== 7. 底部金句自题 ==")
    page.locator("#diaryFrame").scroll_into_view_if_needed()
    page.locator("#editQuoteBtn").click()
    page.wait_for_timeout(150)
    expect(page.locator("#quoteEditor").is_visible(), "点击笔图标打开金句编辑")
    page.locator("#quoteInput").fill("慢慢来，比较快。")
    page.locator("#quoteSaveBtn").click()
    page.wait_for_timeout(500)
    expect("慢慢来，比较快" in page.locator("#quoteArea").inner_text(), "自定义金句保存并显示在日记底部")
    wait_idle(page, 350)
    shot(page, "14-quote-custom.png")

    # ---------------------------------------------------------------- 日期工具
    print("\n== 8. 搜索、跳转、日期推算 ==")
    page.locator("#calMenuBtn").click()
    page.wait_for_timeout(200)
    page.locator('.cal-popover [data-tool="search"]').click()
    page.wait_for_selector('.modal-backdrop[data-modal="search"]')
    page.locator("#searchInput").fill("高数")
    page.wait_for_selector(".search-result", timeout=4000)
    results = page.locator(".search-result")
    expect(results.count() >= 1, f"搜索「高数」命中日程/日记（{results.count()} 条）")
    shot(page, "15-search-modal.png")
    results.first.click()
    page.wait_for_selector('.modal-backdrop[data-modal="search"]', state="detached")
    page.wait_for_timeout(450)
    expect(page.locator("#diaryDateChip").inner_text().replace(" ", "") == f"{TODAY.month}月{TODAY.day}日", "点击搜索结果跳转到对应日期")
    # 跳转
    page.locator("#calMenuBtn").click()
    page.wait_for_timeout(200)
    page.locator('.cal-popover [data-tool="jump"]').click()
    page.wait_for_selector('.modal-backdrop[data-modal="jump"]')
    page.wait_for_timeout(500)
    page.locator("#jumpDateInput").fill(TOMORROW)
    page.wait_for_timeout(500)
    shot(page, "16-jump-modal.png")
    page.locator("#jumpConfirmBtn").click()
    page.wait_for_selector('.modal-backdrop[data-modal="jump"]', state="detached")
    page.wait_for_timeout(500)
    expect(page.locator("#diaryDateChip").inner_text().replace(" ", "") == f"{date.fromisoformat(TOMORROW).month}月{date.fromisoformat(TOMORROW).day}日", "日期跳转后日历与日记同步切换")
    # 推算
    page.locator("#calMenuBtn").click()
    page.wait_for_timeout(200)
    page.locator('.cal-popover [data-tool="calc"]').click()
    page.wait_for_selector('.modal-backdrop[data-modal="calc"]')
    page.locator("#calcStart").fill("2026-12-23")
    page.locator("#calcEnd").fill("2027-01-01")
    page.wait_for_timeout(250)
    calc_text = page.locator("#calcResult").inner_text()
    expect("9" in calc_text and "10 天（含首尾两日）" in calc_text, "日期推算正确：2026-12-23 → 2027-01-01 相隔 9 天，含首尾 10 天")
    shot(page, "17-calc-modal.png")
    page.locator('#modalRoot [data-modal-close]').last.click()
    page.wait_for_timeout(250)
    page.locator("#todayBtn").click()
    page.wait_for_timeout(350)

    # ---------------------------------------------------------------- 设置
    print("\n== 9. 设置：账号、外观、存储、关于 ==")
    page.locator("#profileBtn").click()
    page.wait_for_selector("#settingsOverlay:not([hidden])")
    page.wait_for_timeout(500)
    headings = page.locator("#settingsDrawer .settings-section h3").all_inner_texts()
    print("  settings headings:", headings)
    idx = [headings.index(x) if x in headings else -1 for x in ["账号设置", "通用", "存储设置", "关于"]]
    expect(all(i >= 0 for i in idx) and idx == sorted(idx), "设置面板从上到下：账号设置 → 通用 → 存储设置 → 关于")
    expect("1.0.0" in page.locator("#aboutVersion").inner_text() and "正式版" in page.locator("#settingsAbout").inner_text(), "关于页展示版本号 1.0.0 与正式版标记")
    shot(page, "18-settings-open.png")
    # 用户名
    page.locator("#usernameInput").fill("林小满")
    page.locator("#saveNameBtn").click()
    page.wait_for_timeout(500)
    expect(page.locator("#profileName").inner_text() == "林小满", "设置中修改用户名后主界面左上角立即更新")
    # 空名校验
    page.locator("#usernameInput").fill("   ")
    page.locator("#saveNameBtn").click()
    page.wait_for_timeout(200)
    expect("不能为空" in page.locator("#usernameHint").inner_text() and page.locator("#profileName").inner_text() == "林小满", "空用户名被拒绝并保留原名")
    # 头像
    page.set_input_files("#avatarInput", str(FIX / "avatar.png"))
    page.wait_for_selector("#profileAvatar img", timeout=6000)
    page.wait_for_timeout(350)
    expect(page.locator("#profileAvatar img").count() == 1 and page.locator("#settingsAvatar img").count() == 1, "上传头像后主界面与设置面板显示头像图片")
    # 黑夜主题
    page.locator('[data-theme-choice="dark"]').click()
    page.wait_for_timeout(500)
    expect(page.locator("#app").get_attribute("data-theme") == "dark", "切换到黑夜简洁模式")
    # 滚动设置抽屉检查主题与存储
    page.locator("#settingsGeneral").scroll_into_view_if_needed()
    page.wait_for_timeout(350)
    shot(page, "19-settings-dark.png")
    page.locator("#closeSettingsBtn").click()
    page.wait_for_timeout(350)
    shot(page, "20-home-dark.png")
    # 自定义背景
    page.locator("#profileBtn").click()
    page.wait_for_selector("#settingsOverlay:not([hidden])")
    page.wait_for_timeout(450)
    page.set_input_files("#bgInput", str(FIX / "background.png"))
    page.wait_for_function("() => document.querySelector('#app').dataset.theme === 'custom'", timeout=8000)
    page.wait_for_timeout(600)
    expect(page.locator("#app").get_attribute("data-theme") == "custom", "点击自定义大加号上传图片后启用自定义背景")
    expect(page.locator("#customBgThumb").is_visible() and page.locator("#customBgActions").is_visible(), "自定义背景缩略图与更换/移除按钮显示")
    shot(page, "21-settings-custom.png")
    page.locator("#closeSettingsBtn").click()
    page.wait_for_timeout(450)
    shot(page, "22-home-custom-bg.png")
    bg_img = page.evaluate("() => getComputedStyle(document.querySelector('#app')).backgroundImage")
    expect("url(" in bg_img and "/media/" in bg_img, "主界面应用自定义背景图")
    # 存储统计
    page.locator("#profileBtn").click()
    page.wait_for_selector("#settingsOverlay:not([hidden])")
    page.wait_for_timeout(650)
    page.locator("#settingsStorage").scroll_into_view_if_needed()
    page.wait_for_timeout(350)
    total = page.locator("#storageTotal").inner_text()
    path_before = page.locator("#storagePath").inner_text()
    print("  storage total:", total, "| path:", path_before)
    expect(total not in ("—", "统计中…", "") and any(u in total for u in ("B", "KB", "MB")), f"存储设置显示占用空间（{total}）")
    expect(page.locator(".storage-cat").count() >= 3, "存储设置按类别展示占用明细")
    expect(page.locator("#storagePath").inner_text() == str(ROOT / ".test-data"), "存储设置显示当前数据路径")
    shot(page, "23-settings-storage.png")
    # 改名存储位置
    new_dir = ROOT / ".test-data-moved"
    if new_dir.exists():
        shutil.rmtree(new_dir)
    page.locator("#toggleRelocateBtn").click()
    page.wait_for_timeout(200)
    expect(page.locator("#relocatePanel").is_visible(), "点击更改存储位置展开路径输入")
    page.locator("#relocateInput").fill(str(new_dir))
    page.locator("#confirmRelocateBtn").click()
    page.wait_for_function("() => document.querySelector('#storagePath').textContent.includes('.test-data-moved')", timeout=15000)
    page.wait_for_timeout(600)
    expect(page.locator("#storagePath").inner_text() == str(new_dir), "迁移后当前存储位置更新为新文件夹")
    expect((new_dir / "zhaoxi_data.json").exists(), "新存储位置写入数据文件")
    expect((new_dir / "attachments").exists() and (new_dir / "media").exists(), "新存储位置包含附件与媒体目录")
    boot_after = page.evaluate("() => fetch('/api/bootstrap').then(r => r.json())")
    s = boot_after.get("data", boot_after)
    expect(s.get("settings", {}).get("username") == "林小满", "迁移后账号设置完整保留")
    expect(len(s.get("diaries", {})) >= 2 if isinstance(s.get("diaries"), dict) else len(s.get("diaries", [])) >= 2, "迁移后日记数据完整保留")
    expect(len(s.get("notes", [])) == 1 and len(s.get("events", [])) == 1, "迁移后便签与日程完整保留")
    shot(page, "24-settings-relocated.png")
    print("  storage message:", page.locator("#relocateMessage").inner_text())
    page.locator("#closeSettingsBtn").click()
    page.wait_for_timeout(350)

    # ---------------------------------------------------------------- 刷新持久化
    print("\n== 10. 刷新后数据持久化 ==")
    page.reload(wait_until="networkidle")
    page.wait_for_selector(".day-cell")
    page.wait_for_timeout(800)
    expect(page.locator("#profileName").inner_text() == "林小满", "刷新后用户名仍在")
    expect(page.locator("#profileAvatar img").count() == 1, "刷新后头像仍在")
    expect(page.locator("#app").get_attribute("data-theme") == "custom", "刷新后自定义背景主题仍在")
    expect(page.locator(".note-card").count() == 1, "刷新后便签仍在")
    expect(page.locator(".todo-item").count() == 1, "刷新后今日待办仍在")
    expect("has-diary" in (page.locator(f'.day-cell[data-date="{today_iso}"]').get_attribute("class") or ""), "刷新后今日仍在月历有日记标记")
    expect("has-diary" in (page.locator(f'.day-cell[data-date="{PREV_DAY}"]').get_attribute("class") or ""), "刷新后昨日补写的日记仍在")
    expect(page.locator(".diary-body .sticky-embed").count() == 1 and page.locator(".diary-body .diary-image img").count() == 1 and page.locator(".diary-body .diary-audio").count() == 1 and page.locator(".diary-body .diary-file").count() == 1, "刷新后日记正文的便签、图片、语音、文件全部保留")
    expect("慢慢来，比较快" in page.locator("#quoteArea").inner_text(), "刷新后自题金句仍在")
    expect("多云" in page.locator("#weatherBtn").inner_text(), "刷新后天气仍在")
    mood_after = int(page.locator("#moodBar").get_attribute("aria-valuenow"))
    expect(abs(mood_after - mood_now) <= 2, f"刷新后心情值保持（{mood_after} vs {mood_now}）")
    shot(page, "25-reloaded-custom.png")
    # 最后切回白天模式，保留干净截图
    page.locator("#quickThemeBtn").click()
    page.wait_for_timeout(600)
    print("  theme after quick toggle:", page.locator("#app").get_attribute("data-theme"))
    shot(page, "26-final-light.png")

    print("\n== 控制台错误 ==")
    if console_errors:
        for e in console_errors[:15]:
            print("  [console]", e[:400])
    else:
        print("  无")

    browser.close()

print("\n================================")
print(f"通过 {len(checks)} 项，失败 {len(errors)} 项，控制台错误 {len(console_errors)} 条")
for e in errors:
    print("  FAIL:", e)
sys.exit(1 if errors else 0)

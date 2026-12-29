"""朝夕 v0.3.0-beta 端到端回归。

覆盖：默认账号「小柚同学 / 柚」、品牌去掉「日历日记」后缀、自定义便签板块
（创建校验 / 图标 / 实时预览 / 便签 / 指针拖动排序 / 刷新持久化）、
日历鼠标滚轮翻页（月视图、周视图、方向、防抖、修饰键与弹窗保护）。

运行前先启动隔离的本地服务：
    python app.py --no-window --port 8794 --data-dir .v3e2e-data --config-dir .v3e2e-config
再运行：
    python tests/e2e_v3.py
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8794"
SHOTS = ROOT / "tests" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)


def api(path):
    with urllib.request.urlopen(BASE + path) as r:
        return json.loads(r.read().decode("utf-8"))


class Checker:
    def __init__(self):
        self.passed = 0
        self.failed = []

    def check(self, cond, label, detail=""):
        if cond:
            self.passed += 1
            print(f"  PASS  {label}")
        else:
            self.failed.append((label, detail))
            print(f"  FAIL  {label}  {detail}")


def main():
    c = Checker()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 920}, timezone_id="Asia/Shanghai", locale="zh-CN")
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".day-cell")
        page.wait_for_timeout(500)

        print("== 默认账号与品牌 ==")
        c.check(page.locator("#profileName").inner_text().strip() == "小柚同学", "默认用户名为「小柚同学」")
        c.check(page.locator("#profileAvatar").inner_text().strip() == "柚", "默认文字头像为「柚」")
        c.check(page.title() == "朝夕", "窗口标题只有「朝夕」", page.title())
        c.check(page.locator(".topbar-brand").get_attribute("aria-label") == "朝夕", "顶栏品牌无障碍名称只有「朝夕」")
        foot = page.locator(".about-foot").inner_text()
        c.check("日历日记" not in foot and "朝夕" in foot, "关于页页脚不再出现「日历日记」", foot)
        boot = api("/api/bootstrap")
        c.check(boot.get("version") == "1.0.0", "服务端版本为 1.0.0", str(boot.get("version")))
        c.check(boot.get("build") == "拾光 · Glean", "代号为「拾光 · Glean」", str(boot.get("build")))
        page.screenshot(path=str(SHOTS / "v3-01-home-default.png"))

        print("== 自定义板块：打开面板 / 图标 / 实时预览 ==")
        c.check(page.locator("#addSectionBtn").is_visible(), "便签栏底部「新建板块」按钮可见")
        c.check(page.locator("#addSectionBtn").inner_text().strip().startswith("新建板块"), "按钮文案为「新建板块」")
        page.locator("#addSectionBtn").click()
        page.wait_for_selector(".modal.modal-section")
        page.wait_for_timeout(260)
        modal = page.locator(".modal.modal-section")
        c.check(modal.locator(".section-icon-option").count() == 8, "提供 8 种板块图标")
        c.check(page.locator("#addSectionBtn").get_attribute("aria-label") == "新建自定义便签板块", "新建按钮具备无障碍标签")
        page.screenshot(path=str(SHOTS / "v3-02-section-modal.png"))

        page.locator("#sectionSubmitBtn").click()
        page.wait_for_timeout(120)
        c.check("起个名字" in page.locator("#sectionFormError").inner_text(), "空名称给出提示并阻止创建")
        c.check(page.locator(".modal-section").count() == 1, "空名称时弹窗保持打开")

        page.locator("#sectionNameInput").fill("旅行计划")
        stats = modal.locator('.section-icon-option[data-section-icon="star"]')
        stats.click()
        page.wait_for_timeout(180)
        c.check(page.locator("#sectionPreviewTitle").inner_text() == "旅行计划", "输入名称后预览标题实时更新")
        c.check("is-active" in stats.get_attribute("class"), "选中的「星光」图标高亮")
        c.check(page.locator("#sectionNameCount").inner_text() == "4 / 12", "名称字数实时统计", page.locator("#sectionNameCount").inner_text())
        page.screenshot(path=str(SHOTS / "v3-03-section-modal-filled.png"))

        print("== 创建板块 / 便签 / 持久化 ==")
        page.locator("#sectionSubmitBtn").click()
        page.wait_for_timeout(750)
        boards = page.locator(".note-board")
        c.check(page.locator(".modal-section").count() == 0, "创建成功后弹窗关闭")
        c.check(boards.count() == 4, "便签栏出现第 4 个板块", str(boards.count()))
        saved = [s for s in api("/api/bootstrap")["data"]["sections"] if s["name"] == "旅行计划"]
        c.check(len(saved) == 1 and saved[0].get("custom") is True and saved[0].get("icon") == "star", "自定义板块已持久化并记录图标")
        custom_id = saved[0]["id"] if saved else ""
        last = page.locator(f'.note-board[data-section-id="{custom_id}"]')
        c.check(last.count() == 1, "新板块渲染在便签栏中")
        c.check(last.locator(".board-title").inner_text() == "旅行计划", "新板块名称为「旅行计划」")
        c.check("is-new-board" in (last.get_attribute("class") or ""), "新板块带有出现动画")
        c.check(bool(custom_id and custom_id.startswith("custom_")), "新板块使用 custom_ 前缀 ID", str(custom_id))
        page.screenshot(path=str(SHOTS / "v3-04-home-custom-section.png"))

        # 重名校验
        page.locator("#addSectionBtn").click()
        page.wait_for_selector(".modal.modal-section")
        page.locator("#sectionNameInput").fill("旅行计划")
        page.locator("#sectionSubmitBtn").click()
        page.wait_for_timeout(250)
        c.check("同名板块" in page.locator("#sectionFormError").inner_text(), "重名校验提示")
        c.check(page.locator(".modal-section").count() == 1, "重名时弹窗保持打开")
        page.locator(".modal-section .modal-close").click()
        page.wait_for_timeout(220)
        c.check(page.locator(".note-board").count() == 4, "取消后不产生多余板块")

        # 给自定义板块添加便签
        page.locator("#addNoteBtn").click()
        page.wait_for_selector('[data-modal="note"]')
        c.check(page.locator('#noteSectionSelect option[value="' + custom_id + '"]').count() == 1, "新建便签的板块下拉包含自定义板块")
        page.locator("#noteSectionSelect").select_option(custom_id)
        page.locator("#noteTitleInput").fill("去看海")
        page.locator("#noteContentInput").fill("寒假坐一次夜车，去有海的城市。")
        page.locator("#noteSubmitBtn").click()
        page.wait_for_timeout(1000)
        target = page.locator(f'.note-board[data-section-id="{custom_id}"]')
        c.check(target.locator(".note-card").count() == 1, "便签可放进自定义板块")
        c.check("去看海" in target.locator(".note-card").inner_text(), "自定义板块里的便签内容正确")
        c.check(target.locator(".board-count").inner_text().strip() == "1", "自定义板块计数更新为 1")
        page.screenshot(path=str(SHOTS / "v3-05-custom-section-note.png"))

        # 自定义板块可拖动排序
        before_order = [b.get_attribute("data-section-id") for b in page.locator(".note-board").all()]
        handle = page.locator(f'.note-board[data-section-id="{custom_id}"] .board-drag-handle')
        handle_box = handle.bounding_box()
        first_box = page.locator(".note-board").first.bounding_box()
        page.mouse.move(handle_box["x"] + handle_box["width"] / 2, handle_box["y"] + handle_box["height"] / 2)
        page.mouse.down()
        page.wait_for_timeout(80)
        page.mouse.move(handle_box["x"] + handle_box["width"] / 2, first_box["y"] + 12, steps=14)
        page.wait_for_timeout(300)
        page.mouse.up()
        page.wait_for_timeout(700)
        after_order = [b.get_attribute("data-section-id") for b in page.locator(".note-board").all()]
        c.check(
            after_order != before_order and after_order.index(custom_id) < before_order.index(custom_id),
            "自定义板块可通过手柄向上拖动排序",
            f"{before_order} -> {after_order}",
        )
        saved_order = api("/api/bootstrap")["data"].get("sectionOrder")
        c.check(saved_order == after_order, "拖动后的板块顺序（含自定义板块）已保存", str(saved_order))

        # 刷新后持久化
        page.reload(wait_until="networkidle")
        page.wait_for_selector(".note-board")
        page.wait_for_timeout(500)
        order_reload = [b.get_attribute("data-section-id") for b in page.locator(".note-board").all()]
        c.check(order_reload == after_order, "刷新后板块顺序保持", str(order_reload))
        c.check(page.locator(f'.note-board[data-section-id="{custom_id}"] .note-card').count() == 1, "刷新后自定义板块与便签仍在")

        print("== 鼠标滚轮切换日期 ==")
        title0 = page.locator("#calTitle").inner_text()
        c.check(title0 == "2026年12月", "初始为 2026年12月", title0)
        box = page.locator("#calBody").bounding_box()
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(cx, cy)
        page.mouse.wheel(0, 120)
        page.wait_for_timeout(50)
        mid_cls = page.locator("#calBody").get_attribute("class") or ""
        c.check("is-flip-next" in mid_cls, "向下滚动触发向后翻页动画类", mid_cls)
        page.wait_for_timeout(480)
        title1 = page.locator("#calTitle").inner_text()
        c.check(title1 == "2027年1月", "滚轮向下切到后一个月", title1)
        c.check("is-flip-next" not in (page.locator("#calBody").get_attribute("class") or ""), "翻页结束后清理动画类")
        page.screenshot(path=str(SHOTS / "v3-06-wheel-next-month.png"))

        page.mouse.move(cx, cy)
        page.mouse.wheel(0, -120)
        page.wait_for_timeout(70)
        c.check("is-flip-prev" in (page.locator("#calBody").get_attribute("class") or ""), "向上滚动触发向前翻页动画类")
        page.wait_for_timeout(460)
        c.check(page.locator("#calTitle").inner_text() == "2026年12月", "滚轮向上切回上一个月")

        # 连续滚轮防抖：30ms 内 4 次事件只算 1 步
        page.evaluate(
            """() => { const el = document.querySelector('#calBody'); for (let i = 0; i < 4; i++) setTimeout(() => el.dispatchEvent(new WheelEvent('wheel', { deltaY: 100, bubbles: true, cancelable: true })), i * 25); }"""
        )
        page.wait_for_timeout(520)
        c.check(page.locator("#calTitle").inner_text() == "2027年1月", "短时间连续滚轮只翻一页（防抖）", page.locator("#calTitle").inner_text())

        # 修饰键、横向滚轮忽略
        page.evaluate("""() => { const el = document.querySelector('#calBody'); el.dispatchEvent(new WheelEvent('wheel', { deltaY: 100, ctrlKey: true, bubbles: true, cancelable: true })); }""")
        page.wait_for_timeout(430)
        c.check(page.locator("#calTitle").inner_text() == "2027年1月", "Ctrl + 滚轮不翻页（保留缩放）")
        page.evaluate("""() => { const el = document.querySelector('#calBody'); el.dispatchEvent(new WheelEvent('wheel', { deltaX: 120, deltaY: 0, bubbles: true, cancelable: true })); }""")
        page.wait_for_timeout(430)
        c.check(page.locator("#calTitle").inner_text() == "2027年1月", "纯横向滚动不翻页")

        # 弹窗打开时滚轮不翻页
        page.locator("#calMenuBtn").click()
        page.wait_for_timeout(180)
        page.locator('#calMenuPopover [data-tool="search"]').click()
        page.wait_for_selector('[data-modal="search"]')
        page.evaluate("""() => { document.querySelector('#calBody').dispatchEvent(new WheelEvent('wheel', { deltaY: 120, bubbles: true, cancelable: true })); }""")
        page.wait_for_timeout(430)
        c.check(page.locator("#calTitle").inner_text() == "2027年1月", "弹窗打开时滚轮不翻页")
        page.keyboard.press("Escape")
        page.wait_for_timeout(260)

        # 方向按钮仍正常
        page.locator("#prevBtn").click()
        page.wait_for_timeout(260)
        c.check(page.locator("#calTitle").inner_text() == "2026年12月", "方向按钮仍能正常翻月")

        # 周视图滚轮
        page.locator('#viewToggle button[data-view="week"]').click()
        page.wait_for_timeout(320)
        wt1 = page.locator("#calTitle").inner_text()
        page.mouse.move(cx, cy)
        page.mouse.wheel(0, 120)
        page.wait_for_timeout(500)
        wt2 = page.locator("#calTitle").inner_text()
        c.check("—" in wt1 and wt2 != wt1, "周视图下滚轮切换下一周", f"{wt1} -> {wt2}")
        page.screenshot(path=str(SHOTS / "v3-07-wheel-week-view.png"))
        page.mouse.move(cx, cy)
        page.mouse.wheel(0, -120)
        page.wait_for_timeout(500)
        c.check(page.locator("#calTitle").inner_text() == wt1, "周视图下滚轮向上回到原来那一周")
        page.locator('#viewToggle button[data-view="month"]').click()
        page.wait_for_timeout(260)

        # 回到今天后可继续滚轮；在今日写日记后滚轮翻月仍保留选中日
        page.locator("#todayBtn").click()
        page.wait_for_timeout(300)
        c.check("2026年12月" in page.locator("#calTitle").inner_text(), "回到今天")
        page.mouse.move(cx, cy)
        page.mouse.wheel(0, 120)
        page.wait_for_timeout(500)
        c.check("2027年1月" in page.locator("#calTitle").inner_text(), "回到今天后滚轮仍可翻页")
        page.locator("#todayBtn").click()
        page.wait_for_timeout(320)

        print("== 设置与关于页 ==")
        page.locator("#profileBtn").click()
        page.wait_for_selector("#settingsOverlay:not([hidden])")
        page.wait_for_timeout(350)
        c.check("1.0.0" in page.locator("#aboutVersion").inner_text(), "关于页展示 1.0.0", page.locator("#aboutVersion").inner_text())
        c.check("拾光" in page.locator("#aboutVersion").inner_text(), "关于页展示新代号「拾光」", page.locator("#aboutVersion").inner_text())
        c.check("小柚同学" in page.locator("#usernameInput").input_value(), "账号设置显示默认用户名「小柚同学」")
        c.check(page.locator("#settingsAvatar").inner_text().strip() == "柚", "账号设置显示默认头像「柚」")
        page.locator("#closeSettingsBtn").click()
        page.wait_for_timeout(260)

        c.check(not errors, "浏览器控制台零错误", " | ".join(errors[:4]))
        browser.close()

    print(f"\n结果：{c.passed} 通过，{len(c.failed)} 失败")
    for label, detail in c.failed:
        print(f"  - {label}：{detail}")
    return 0 if not c.failed else 1


if __name__ == "__main__":
    sys.exit(main())

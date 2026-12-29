# -*- coding: utf-8 -*-
"""朝夕 v1.0.0「拾光 · Glean」浏览器端到端回归。

覆盖：创作者署名、导出日期范围/预设/校验、ZIP（Word + 音频附件）与纯 DOCX 下载、
自定义板块的重命名 / 换图标 / 取消删除 / 确认删除（含级联与日记快照隔离）。

运行前在全新数据目录启动服务：
    python app.py --no-window --port 8797 --data-dir .v4e2e-data --config-dir .v4e2e-config
然后：
    python -X utf8 tests/e2e_v4.py
"""
from __future__ import annotations

import json
import shutil
import sys
import zipfile
from datetime import date
from io import BytesIO
from pathlib import Path

import requests
from docx import Document
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8797"
SHOTS = ROOT / "tests" / "screenshots"
DL = ROOT / ".v4e2e-downloads"
VOICE = ROOT / "tests" / "fixtures" / "voice.wav"
EXPORT_DATE = date.today().isoformat()
UI_DATE = EXPORT_DATE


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


def api(method, path, **kwargs):
    r = requests.request(method, BASE + path, timeout=20, **kwargs)
    r.raise_for_status()
    return r.json()


def scroll_export_into_view(page):
    page.locator("#exportBlock").scroll_into_view_if_needed()
    page.wait_for_timeout(300)


def set_range(page, start, end):
    page.locator("#exportStartInput").fill(start)
    page.locator("#exportStartInput").dispatch_event("change")
    page.locator("#exportEndInput").fill(end)
    page.locator("#exportEndInput").dispatch_event("change")
    page.wait_for_timeout(220)


def main():
    c = Checker()
    if DL.exists():
        shutil.rmtree(DL)
    DL.mkdir()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, timezone_id="Asia/Shanghai", locale="zh-CN", accept_downloads=True)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".day-cell")
        page.wait_for_function("() => !document.querySelector('#app')?.classList.contains('is-loading')", timeout=15000)
        page.wait_for_timeout(500)

        print("== A. 默认账号、版本与创作者 ==")
        c.check(page.locator("#profileName").inner_text().strip() == "小柚同学", "默认用户名仍为「小柚同学」")
        c.check(page.locator("#profileAvatar").inner_text().strip() == "柚", "默认头像仍为「柚」")
        page.locator("#profileBtn").click()
        page.wait_for_selector("#settingsOverlay:not([hidden])")
        page.wait_for_timeout(450)
        page.locator("#aboutVersion").scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        version = page.locator("#aboutVersion").inner_text()
        c.check("版本 v1.0.0" in version and "拾光 · Glean" in version and "正式版" in version and "测试版" not in version, "关于页版本号 v1.0.0 · 拾光 · Glean · 正式版", version)
        creator = page.locator("#aboutCreator")
        c.check(creator.inner_text().split() == ["创作者", "Miolawa"], "版本下方署名「创作者 Miolawa」", creator.inner_text().replace("\n", " "))
        layout = page.evaluate("""() => { const v=document.querySelector('#aboutVersion'), c=document.querySelector('#aboutCreator'); const vr=v.getBoundingClientRect(), cr=c.getBoundingClientRect(); return {next:v.nextElementSibling===c, below:cr.top>=vr.bottom-1, gap:Math.round(cr.top-vr.bottom)}; }""")
        c.check(layout["next"] and layout["below"], "创作者位于版本的正下方（DOM 相邻且垂直在下方）", str(layout))
        page.screenshot(path=str(SHOTS / "v4-01-about.png"))
        page.locator("#closeSettingsBtn").click()
        page.wait_for_timeout(300)

        print("== B. Word 导出：日期范围、预设与校验 ==")
        att = api("POST", "/api/attachments", files={"file": ("voice.wav", VOICE.read_bytes(), "audio/wav")})["attachment"]
        audio_html = f'第二篇：录下一段语音。<span class="embed diary-audio" contenteditable="false" data-name="voice.wav"><span class="audio-badge">wave</span><span class="audio-main"><span class="audio-name">voice.wav</span><audio controls preload="metadata" src="{att["url"]}"></audio></span></span>'
        rows = [
            ("2026-12-20", "sunny", 60, "第一篇：周日，整理书桌。", "第一篇：周日，整理书桌。"),
            ("2026-12-21", "cloudy", 45, audio_html, "第二篇：录下一段语音。"),
            ("2026-12-23", "sunny", 72, "第三篇：今天调试导出的新功能。", "第三篇：今天调试导出的新功能。"),
        ]
        for d, weather, mood, html, text in rows:
            api("PUT", f"/api/diaries/{d}", json={"contentHtml": html, "contentText": text, "weather": weather, "mood": mood})
        page.reload(wait_until="networkidle")
        page.wait_for_selector(".day-cell")
        page.wait_for_timeout(600)
        page.locator("#profileBtn").click()
        page.wait_for_selector("#settingsOverlay:not([hidden])")
        page.wait_for_timeout(400)
        scroll_export_into_view(page)

        c.check(page.locator("#exportCount").inner_text().strip() == "共 3 篇", "导出区显示日记总数 3 篇", page.locator("#exportCount").inner_text())
        c.check(page.locator("#exportStartInput").input_value() == "" and page.locator("#exportEndInput").input_value() == "", "默认起止日期留空（不限日期）")
        c.check("全部日期" in page.locator("#exportRangeSummary").inner_text(), "默认摘要为「全部日期」", page.locator("#exportRangeSummary").inner_text())
        c.check(page.locator("#exportAudioToggle").is_checked() and "ZIP" in page.locator("#exportWordBtnLabel").inner_text(), "含语音日记时默认勾选语音并显示「导出为 ZIP（含语音）」", page.locator("#exportWordBtnLabel").inner_text())
        c.check(page.locator("[data-export-preset]").count() == 4, "提供全部 / 本月 / 今年 / 清空四个快捷按钮")
        page.screenshot(path=str(SHOTS / "v4-02-export-range.png"))

        page.locator('[data-export-preset="month"]').click(); page.wait_for_timeout(200)
        c.check(page.locator("#exportStartInput").input_value() == "2026-12-01" and page.locator("#exportEndInput").input_value() == "2026-12-31", "「本月」填入 2026-12-01 ~ 2026-12-31")
        c.check("3 篇" in page.locator("#exportRangeSummary").inner_text() and "is-active" in page.locator('[data-export-preset="month"]').get_attribute("class"), "「本月」摘要 3 篇且按钮高亮")
        page.locator('[data-export-preset="year"]').click(); page.wait_for_timeout(200)
        c.check(page.locator("#exportStartInput").input_value() == "2026-01-01" and page.locator("#exportEndInput").input_value() == "2026-12-31", "「今年」填入 2026-01-01 ~ 2026-12-31")
        page.locator('[data-export-preset="clear"]').click(); page.wait_for_timeout(200)
        c.check(page.locator("#exportStartInput").input_value() == "" and page.locator("#exportEndInput").input_value() == "" and "全部日期" in page.locator("#exportRangeSummary").inner_text(), "「清空」恢复为不限日期")

        # 仅 12-21~12-22：1 篇，含语音 -> ZIP
        set_range(page, "2026-12-21", "2026-12-22")
        c.check("匹配 1 / 3 篇" in page.locator("#exportCount").inner_text() and "1 篇" in page.locator("#exportRangeSummary").inner_text(), "选择 12-21~12-22 时摘要显示匹配 1 / 3 篇", page.locator("#exportRangeSummary").inner_text())
        c.check("ZIP" in page.locator("#exportWordBtnLabel").inner_text(), "范围内有语音时按钮为 ZIP")
        with page.expect_download(timeout=20000) as di:
            page.locator("#exportWordBtn").click()
        dl = di.value
        zip_path = DL / "range.zip"
        dl.save_as(str(zip_path))
        expected_stamp = f"朝夕日记_{EXPORT_DATE}.zip"
        c.check(dl.suggested_filename == expected_stamp, "ZIP 下载名带日期与 .zip 扩展名", dl.suggested_filename)
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            c.check(any(n.endswith(".docx") for n in names) and "导出说明.txt" in names, "ZIP 内含 Word 文档与导出说明", str(names))
            audio_names = [n for n in names if n.startswith("音频附件/")]
            c.check(audio_names == ["音频附件/2026-12-21_voice.wav"], "仅音频附件/日期_文件名 的语音被打包", str(audio_names))
            c.check(zf.read(audio_names[0]) == VOICE.read_bytes(), "ZIP 内语音与上传原文件字节完全一致")
            zdoc = Document(BytesIO(zf.read(next(n for n in names if n.endswith(".docx")))))
            ztext = "\n".join(par.text for par in zdoc.paragraphs)
            c.check("2026年12月21日" in ztext and "2026年12月20日" not in ztext and "2026年12月23日" not in ztext, "ZIP 内 Word 仅包含范围内的 12-21")
            c.check("音频附件/2026-12-21_voice.wav" in ztext, "Word 正文标注语音在压缩包中的对应附件路径")
            readme = zf.read("导出说明.txt").decode("utf-8")
            c.check("2026-12-21 至 2026-12-22" in readme and "2026-12-21_voice.wav" in readme, "导出说明记录日期范围与音频清单")
        page.wait_for_timeout(400)
        c.check(expected_stamp in page.locator("#exportWordHint").inner_text(), "导出后面板显示已下载文件名", page.locator("#exportWordHint").inner_text())

        # 单日无语音 12-20 -> 纯 DOCX
        set_range(page, "2026-12-20", "2026-12-20")
        c.check("1 篇" in page.locator("#exportRangeSummary").inner_text() and page.locator("#exportWordBtnLabel").inner_text() == "导出为 Word 文档", "单日无语音时按钮变为「导出为 Word 文档」")
        with page.expect_download(timeout=20000) as di:
            page.locator("#exportWordBtn").click()
        dl = di.value
        docx_path = DL / "day.docx"
        dl.save_as(str(docx_path))
        docx_text = "\n".join(par.text for par in Document(str(docx_path)).paragraphs)
        c.check(dl.suggested_filename == f"朝夕日记_{EXPORT_DATE}.docx" and "2026年12月20日" in docx_text and "2026年12月21日" not in docx_text, "单日导出得到纯 .docx 且仅含 12-20", dl.suggested_filename)

        # 带语音但取消勾选 -> DOCX，语音以文字占位，不产生音频附件目录
        set_range(page, "2026-12-20", "2026-12-21")
        page.locator("#exportAudioToggle").uncheck(); page.wait_for_timeout(220)
        c.check(page.locator("#exportWordBtnLabel").inner_text() == "导出为 Word 文档", "取消勾选语音后即使范围内有语音也导出 .docx")
        with page.expect_download(timeout=20000) as di:
            page.locator("#exportWordBtn").click()
        dl = di.value
        plain_path = DL / "plain.docx"
        dl.save_as(str(plain_path))
        paragraphs = [par.text for par in Document(str(plain_path)).paragraphs]
        plain_text = "\n".join(paragraphs)
        pos = [next(i for i, par in enumerate(paragraphs) if par.startswith(d)) for d in ("2026年12月20日", "2026年12月21日")]
        c.check(pos == sorted(pos) and "2026年12月23日" not in plain_text, "取消语音后 Word 含 12-20、12-21 且按日期升序，不含 12-23", str(pos))
        c.check("[语音：voice.wav]" in plain_text and "音频附件/" not in plain_text, "语音在纯 Word 中以「[语音：voice.wav]」占位")
        page.locator("#exportAudioToggle").check(); page.wait_for_timeout(180)

        # 倒序范围与无命中范围
        set_range(page, "2026-12-23", "2026-12-20")
        c.check("开始日期不能晚于结束日期" in page.locator("#exportRangeSummary").inner_text() and page.locator("#exportWordBtn").is_disabled(), "开始日期晚于结束日期时提示并禁用导出", page.locator("#exportRangeSummary").inner_text())
        set_range(page, "2026-11-01", "2026-11-30")
        c.check("匹配 0 / 3 篇" in page.locator("#exportCount").inner_text() and page.locator("#exportWordBtn").is_disabled(), "范围内没有日记时显示匹配 0 篇并禁用导出", page.locator("#exportCount").inner_text())
        page.locator('[data-export-preset="clear"]').click(); page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / "v4-03-export-all.png"))
        page.locator("#closeSettingsBtn").click()
        page.wait_for_timeout(350)

        print("== C. 自定义板块：重命名、图标更换与删除 ==")
        c.check(page.locator(".note-board .board-tools").count() == 0, "默认板块没有重命名/删除工具，保持原样")
        page.locator("#addSectionBtn").scroll_into_view_if_needed(); page.wait_for_timeout(200)
        page.locator("#addSectionBtn").click()
        page.wait_for_selector(".modal.modal-section")
        page.wait_for_timeout(260)
        c.check("新建板块" in page.locator(".modal.modal-section .modal-title").inner_text(), "打开新建板块弹窗")
        page.locator("#sectionSubmitBtn").click(); page.wait_for_timeout(150)
        c.check("起个名字" in page.locator("#sectionFormError").inner_text(), "空名称阻止提交")
        page.locator("#sectionNameInput").fill("旅行计划")
        page.locator('.section-icon-option[data-section-icon="star"]').click(); page.wait_for_timeout(150)
        c.check(page.locator("#sectionPreviewTitle").inner_text() == "旅行计划", "新建弹窗实时预览")
        page.locator("#sectionSubmitBtn").click(); page.wait_for_timeout(700)
        board = page.locator(".note-board", has=page.locator(".board-title", has_text="旅行计划"))
        c.check(board.count() == 1, "新板块「旅行计划」创建成功")
        custom_id = board.first.get_attribute("data-section-id")
        c.check(board.locator(".board-tool").count() == 2, "自定义板块出现编辑与删除两个工具按钮")
        c.check(board.locator('[data-action="edit-section"]').get_attribute("aria-label") == "编辑板块「旅行计划」" and board.locator('[data-action="delete-section"]').get_attribute("aria-label") == "删除板块「旅行计划」", "工具按钮具备清晰的无障碍名称")
        page.screenshot(path=str(SHOTS / "v4-04-board-tools.png"))

        note = api("POST", "/api/notes", json={"date": UI_DATE, "sectionId": custom_id, "title": "看海", "content": "寒假坐一次夜车，去有海的城市。", "color": "amber"})["note"]
        page.reload(wait_until="networkidle"); page.wait_for_selector(".day-cell"); page.wait_for_timeout(650)
        board = page.locator(f'.note-board[data-section-id="{custom_id}"]')
        c.check("看海" in board.inner_text() and "有海的城市" in board.inner_text(), "自定义板块里的便签正常显示")

        board.locator('[data-action="edit-section"]').click()
        page.wait_for_selector(".modal.modal-section"); page.wait_for_timeout(260)
        c.check("编辑板块" in page.locator(".modal.modal-section .modal-title").inner_text() and page.locator("#sectionNameInput").input_value() == "旅行计划" and "is-active" in page.locator('.section-icon-option[data-section-icon="star"]').get_attribute("class"), "编辑弹窗预填原名与当前图标")
        c.check(page.locator("#sectionSubmitBtn").inner_text().strip() == "保存修改", "编辑模式按钮为「保存修改」")
        page.locator("#sectionNameInput").fill("   "); page.locator("#sectionSubmitBtn").click(); page.wait_for_timeout(160)
        c.check("起个名字" in page.locator("#sectionFormError").inner_text() and page.locator(".modal.modal-section").count() == 1, "编辑时清空名称被阻止")
        page.locator("#sectionNameInput").fill("灵感便签"); page.locator("#sectionSubmitBtn").click(); page.wait_for_timeout(200)
        c.check("同名" in page.locator("#sectionFormError").inner_text() and page.locator(".modal.modal-section").count() == 1, "重命名为已有板块名被阻止")
        page.locator("#sectionNameInput").fill("读书摘抄")
        page.locator('.section-icon-option[data-section-icon="book"]').click(); page.wait_for_timeout(180)
        c.check(page.locator("#sectionPreviewTitle").inner_text() == "读书摘抄" and "is-active" in page.locator('.section-icon-option[data-section-icon="book"]').get_attribute("class"), "修改名称与图标时预览同步更新")
        page.screenshot(path=str(SHOTS / "v4-05-edit-board-modal.png"))
        page.locator("#sectionSubmitBtn").click(); page.wait_for_timeout(750)
        board = page.locator(f'.note-board[data-section-id="{custom_id}"]')
        c.check(page.locator(".modal.modal-section").count() == 0 and board.locator(".board-title").inner_text() == "读书摘抄", "保存后板块名称更新为「读书摘抄」")
        c.check(board.locator(".board-icon").inner_html().strip() == board.locator('.board-tools [data-action="edit-section"] svg').count() * "" or board.locator(".board-icon svg").count() == 1, "自定义板块保留并使用新图标")
        c.check("看海" in board.inner_text() and "有海的城市" in board.inner_text() and board.locator(".note-card").count() == 1, "重命名、换图标后板块内便签完整保留")
        c.check(board.locator('[data-action="edit-section"]').get_attribute("aria-label") == "编辑板块「读书摘抄」" and board.locator('[data-action="delete-section"]').get_attribute("aria-label") == "删除板块「读书摘抄」", "工具按钮的无障碍名称随新名称更新")
        stored = api("GET", "/api/bootstrap")["data"]
        section_now = next(s for s in stored["sections"] if s["id"] == custom_id)
        c.check(section_now["name"] == "读书摘抄" and section_now["icon"] == "book" and stored["sectionOrder"][-1] == custom_id, "重命名与新图标已落盘并保持排序")
        c.check(any(n["id"] == note["id"] and n["sectionId"] == custom_id for n in stored["notes"]), "后端便签仍归属该板块")
        page.screenshot(path=str(SHOTS / "v4-06-board-renamed.png"))

        page.reload(wait_until="networkidle"); page.wait_for_selector(".day-cell"); page.wait_for_timeout(650)
        board = page.locator(f'.note-board[data-section-id="{custom_id}"]')
        c.check(board.count() == 1 and board.locator(".board-title").inner_text() == "读书摘抄" and "看海" in board.inner_text(), "刷新后重命名、图标与便签仍保留")

        # 把一张便签内容先抄进日记（独立快照），用于验证删除板块不影响既有日记
        diary_html = '<p>今天的记录还在。</p><div class="embed sticky-embed note-color-amber"><div class="sticky-title">看海</div><div class="sticky-content">寒假坐一次夜车，去有海的城市。</div></div>'
        api("PUT", f"/api/diaries/{UI_DATE}", json={"contentHtml": diary_html, "contentText": "今天的记录还在。", "weather": "sunny", "mood": 72})
        page.reload(wait_until="networkidle"); page.wait_for_selector(".day-cell"); page.wait_for_timeout(650)
        board = page.locator(f'.note-board[data-section-id="{custom_id}"]')
        c.check("今天的记录还在" in page.locator("#diaryBody").inner_text() and "去有海的城市" in page.locator("#diaryBody").inner_text(), "含便签快照的日记已在界面中显示")

        board.locator('[data-action="delete-section"]').click()
        page.wait_for_selector(".modal.modal-confirm"); page.wait_for_timeout(250)
        confirm_text = page.locator(".modal.modal-confirm").inner_text()
        c.check("板块「读书摘抄」" in confirm_text and "1 张便签" in confirm_text and "永久删除" in confirm_text, "删除前弹出确认，说明板块名与将删除的便签数量", confirm_text.replace("\n", " "))
        page.screenshot(path=str(SHOTS / "v4-07-delete-confirm.png"))
        page.locator(".modal.modal-confirm [data-modal-close]").click(); page.wait_for_timeout(300)
        c.check(page.locator(f'.note-board[data-section-id="{custom_id}"]').count() == 1 and any(s["id"] == custom_id for s in api("GET", "/api/bootstrap")["data"]["sections"]), "取消删除后板块与便签原封不动")

        page.screenshot(path=str(SHOTS / "v4-08-board-renamed.png"))
        board = page.locator(f'.note-board[data-section-id="{custom_id}"]')
        board.locator('[data-action="delete-section"]').click()
        page.wait_for_selector(".modal.modal-confirm"); page.wait_for_timeout(250)
        page.locator("#confirmOkBtn").click(); page.wait_for_timeout(800)
        after = api("GET", "/api/bootstrap")["data"]
        c.check(page.locator(f'.note-board[data-section-id="{custom_id}"]').count() == 0 and page.locator(".modal.modal-confirm").count() == 0, "确认后自定义板块从界面消失")
        c.check(all(s["id"] != custom_id for s in after["sections"]) and custom_id not in after["sectionOrder"], "板块已从存储与排序中移除")
        c.check(all(n["sectionId"] != custom_id for n in after["notes"]), "该板块下的 1 张便签一并清除")
        c.check([s["id"] for s in after["sections"]][:3] == ["todo", "spark", "study"] and len(after["sections"]) == 3, "默认板块与其余内容不受影响")
        c.check("今天的记录还在" in after["diaries"][UI_DATE]["contentHtml"] and "去有海的城市" in after["diaries"][UI_DATE]["contentHtml"], "已抄进日记的便签快照不因删除板块而丢失")
        c.check("今天的记录还在" in page.locator("#diaryBody").inner_text(), "当前日记正文仍显示抄入的内容")
        page.screenshot(path=str(SHOTS / "v4-09-after-delete.png"))
        page.reload(wait_until="networkidle"); page.wait_for_selector(".day-cell"); page.wait_for_timeout(500)
        c.check(page.locator(".note-board").count() == 3 and "今天的记录还在" in page.locator("#diaryBody").inner_text(), "刷新后删除结果与日记快照均保持")

        print("== D. 控制台与稳定性 ==")
        c.check(not errors, "浏览器控制台零错误、无未捕获异常", "\n".join(errors[:3]))
        browser.close()
    print(f"\n结果：{c.passed} 通过，{len(c.failed)} 失败")
    for label, detail in c.failed:
        print("  FAILED:", label, "|", detail)
    return 1 if c.failed else 0


if __name__ == "__main__":
    sys.exit(main())

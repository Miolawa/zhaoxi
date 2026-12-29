# -*- coding: utf-8 -*-
"""v0.4 新能力的单元测试：自定义板块管理与托盘状态徽标。

所有测试都使用 pytest 临时目录，不接触真实用户数据或 Windows 注册表。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
for _entry in (str(ROOT), str(ROOT / "vendor")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from backend.desktop import TrayController, build_tray_badge, build_tray_status  # noqa: E402
from backend.store import Store, StoreError, today_local  # noqa: E402


def _store(tmp_path: Path) -> Store:
    return Store(config_dir=tmp_path / "config", data_dir=tmp_path / "data")


# ---------------------------------------------------------------- 自定义板块
def test_custom_section_rename_and_icon_keep_notes(tmp_path):
    store = _store(tmp_path)
    section = store.create_section({"name": "旅行计划", "icon": "star"})
    assert section["custom"] is True
    assert section["id"] in store.data["sectionOrder"]
    note = store.create_note({"date": today_local().isoformat(), "sectionId": section["id"], "title": "看海", "content": "去有海的城市。", "color": "sky"})

    updated = store.update_section(section["id"], {"name": "  读书   摘抄 ", "icon": "book"})
    assert updated["id"] == section["id"]
    assert updated["name"] == "读书 摘抄"
    assert updated["icon"] == "book"
    # 改名、换图标后，板块内便签、颜色、排序全部保留
    assert store.data["notes"][0]["id"] == note["id"]
    assert store.data["notes"][0]["sectionId"] == section["id"]
    assert store.data["notes"][0]["color"] == "sky"
    assert store.data["sectionOrder"].count(section["id"]) == 1

    reloaded = _store(tmp_path)
    saved = next(s for s in reloaded.data["sections"] if s["id"] == section["id"])
    assert (saved["name"], saved["icon"]) == ("读书 摘抄", "book")
    assert reloaded.data["notes"][0]["title"] == "看海"


def test_custom_section_update_validation(tmp_path):
    store = _store(tmp_path)
    first = store.create_section({"name": "英语角", "icon": "book"})
    second = store.create_section({"name": "Campus", "icon": "sun"})

    with pytest.raises(StoreError) as duplicate:
        store.update_section(second["id"], {"name": " 英语角 "})
    assert "同名" in str(duplicate.value)
    # 大小写不同也算重名
    with pytest.raises(StoreError):
        store.create_section({"name": "campus", "icon": "moon"})
    # 空白、超长、非法图标都拒绝
    for payload in ({"name": "   "}, {"name": "字" * 13}, {"icon": "not-a-real-icon"}):
        with pytest.raises(StoreError):
            store.update_section(first["id"], payload)
    # 保留原名、只换图标
    renamed = store.update_section(first["id"], {"icon": "heart"})
    assert (renamed["name"], renamed["icon"]) == ("英语角", "heart")
    assert store.data == _store(tmp_path).data

    # 默认板块不能修改、不能删除
    default_id = store.data["sections"][0]["id"]
    with pytest.raises(StoreError) as protected:
        store.update_section(default_id, {"name": "改名"})
    assert "默认板块" in str(protected.value)
    with pytest.raises(StoreError) as protected_delete:
        store.delete_section(default_id)
    assert "默认板块" in str(protected_delete.value)
    with pytest.raises(StoreError) as missing:
        store.update_section("custom_missing", {"name": "不存在"})
    assert missing.value.status == 404


def test_delete_custom_section_cascades_only_its_notes(tmp_path):
    store = _store(tmp_path)
    today = today_local().isoformat()
    keep = store.create_section({"name": "学期计划", "icon": "book"})
    doomed = store.create_section({"name": "周末", "icon": "sun"})
    keep_note = store.create_note({"date": today, "sectionId": keep["id"], "title": "保留", "content": "高数复习", "color": "mint"})
    store.create_note({"date": today, "sectionId": doomed["id"], "title": "移除 1", "content": "看展", "color": "amber"})
    store.create_note({"date": today, "sectionId": doomed["id"], "title": "移除 2", "content": "爬山", "color": "peach"})
    # 已被抄进日记的便签是独立快照，不应受删除板块影响
    diary_html = '<p>周末记</p><div class="embed sticky-embed note-color-amber"><div class="sticky-title">看展</div><div class="sticky-content">去美术馆。</div></div>'
    store.save_diary(today, {"contentHtml": diary_html, "contentText": "周末记"})

    result = store.delete_section(doomed["id"])
    assert result["id"] == doomed["id"]
    assert result["removedNotes"] == 2
    assert result["sectionOrder"] == store.data["sectionOrder"]
    assert doomed["id"] not in result["sectionOrder"]
    assert [n["id"] for n in store.data["notes"]] == [keep_note["id"]]
    assert all(s["id"] != doomed["id"] for s in store.data["sections"])
    assert store.data["diaries"][today]["contentHtml"] == diary_html
    with pytest.raises(StoreError) as gone:
        store.delete_section(doomed["id"])
    assert gone.value.status == 404
    # 删除结果已落盘，再次打开仍是删除后的状态
    assert _store(tmp_path).data == store.data


def test_deleting_empty_custom_section(tmp_path):
    store = _store(tmp_path)
    section = store.create_section({"name": "空板块", "icon": "feather"})
    result = store.delete_section(section["id"])
    assert result["removedNotes"] == 0
    assert result["sectionOrder"] == [s["id"] for s in store.data["sections"]]


# ------------------------------------------------------------ 托盘状态与徽标
def test_tray_status_tracks_today_unread_and_pending(tmp_path):
    store = _store(tmp_path)
    today = today_local().isoformat()
    fresh = build_tray_status(store, today)
    assert (fresh["today"], fresh["pendingTodos"], fresh["unreadToday"], fresh["badge"]) == (today, 0, 1, 1)
    assert "未读" in fresh["tooltip"] and "还没落笔" in fresh["tooltip"]
    assert fresh["todoLabel"].endswith("已全部完成")
    assert "1 页未读" in fresh["diaryLabel"]

    first = store.create_event({"date": today, "time": "09:00", "title": "高数课", "note": ""})
    later = store.create_event({"date": today, "time": "19:00", "title": "社团例会", "note": ""})
    store.create_event({"date": "2026-12-25", "time": "10:00", "title": "未来的事", "note": ""})
    both = build_tray_status(store, today)
    assert (both["pendingTodos"], both["unreadToday"], both["badge"]) == (2, 1, 3)
    assert both["tooltip"] == "朝夕 · 待办 2 项 · 今日有 1 页未读"

    # 写下一篇日记（哪怕只有空白以外的文字），今日未读即清零
    store.save_diary(today, {"contentHtml": "<p>今天写了一点。</p>", "contentText": "今天写了一点。"})
    after_diary = build_tray_status(store, today)
    assert (after_diary["pendingTodos"], after_diary["unreadToday"], after_diary["badge"]) == (2, 0, 2)
    assert after_diary["tooltip"] == "朝夕 · 今日待办 2 项未完成"
    assert after_diary["diaryLabel"] == "今日日记：已落笔，无未读"

    # 完成一项待办 -> 剩 1 项；其他日期的日程和已完成的日程都不计入
    store.update_event(first["id"], {"done": True})
    one = build_tray_status(store, today)
    assert (one["pendingTodos"], one["unreadToday"], one["badge"]) == (1, 0, 1)
    assert one["tooltip"] == "朝夕 · 今日待办 1 项未完成"

    # 全部完成 -> 徽标消失，提示恢复宁静
    store.update_event(later["id"], {"done": True})
    clear = build_tray_status(store, today)
    assert (clear["pendingTodos"], clear["unreadToday"], clear["badge"]) == (0, 0, 0)
    assert clear["tooltip"] == "朝夕 · 今日已落笔，待办已清空"
    assert clear["todoLabel"] == "今日待办：已全部完成"

    # 显式传入另一天：今日的待办/日记不影响该日的统计
    other_day = build_tray_status(store, "2026-12-25")
    assert (other_day["pendingTodos"], other_day["unreadToday"], other_day["badge"]) == (1, 1, 2)


def _count_rgb(image, rgb):
    return sum(1 for r, g, b, a in image.convert("RGBA").getdata() if (r, g, b) == rgb and a > 0)


def test_tray_badge_colors_and_counts():
    base = Image.new("RGBA", (72, 72), (20, 30, 40, 255))
    red, green = (198, 86, 58), (63, 124, 103)

    # 没有待办也没有未读：原样返回，不叠加任何徽标
    plain = build_tray_badge(base, 0, 0)
    assert list(plain.getdata()) == list(base.getdata())

    # 只有未读（1 页未读）：绿色徽标
    unread = build_tray_badge(base, 0, 1)
    assert unread.size == base.size
    assert _count_rgb(unread, green) > 0 and _count_rgb(unread, red) == 0
    assert _count_rgb(base, green) == 0  # 不改动传入的原图

    # 有今日待办：暖色（红）徽标，优先于未读绿标
    todo = build_tray_badge(base, 1, 0)
    assert _count_rgb(todo, red) > 0 and _count_rgb(todo, green) == 0
    both = build_tray_badge(base, 2, 1)
    assert _count_rgb(both, red) > 0 and _count_rgb(both, green) == 0
    assert list(both.getdata()) != list(todo.getdata())  # 数字不同，绘制结果不同

    # 三位数总量按 99+ 绘制，不越界不报错
    capped = build_tray_badge(base, 120, 5)
    assert capped.size == base.size and _count_rgb(capped, red) > 0


def test_tray_controller_pushes_badge_tooltip_and_menu():
    """数据变化时，TrayController 会把新徽标、tooltip 与菜单同步给托盘图标。"""

    class FakeIcon:
        def __init__(self):
            self.icon = None
            self.title = ""
            self.menu_updates = 0

        def update_menu(self):
            self.menu_updates += 1

    controller = TrayController(
        icon_path=str(ROOT / "frontend" / "static" / "assets" / "icon-256.png"),
        tooltip="朝夕",
        on_open=lambda: None,
        on_quit=lambda: None,
        is_autostart=lambda: False,
        on_toggle_autostart=lambda enabled: None,
    )
    fake = FakeIcon()
    controller._icon = fake
    red, green = (198, 86, 58), (63, 124, 103)

    controller.update_status({"pendingTodos": 0, "unreadToday": 1, "badge": 1, "tooltip": "朝夕 · 今日有 1 页未读（还没落笔）", "todoLabel": "今日待办：已全部完成", "diaryLabel": "今日日记：还未落笔（1 页未读）"})
    assert fake.title == "朝夕 · 今日有 1 页未读（还没落笔）"
    assert _count_rgb(fake.icon, green) > 0 and _count_rgb(fake.icon, red) == 0
    first_icon = fake.icon
    assert fake.menu_updates == 1

    controller.update_status({"pendingTodos": 2, "unreadToday": 1, "badge": 3, "tooltip": "朝夕 · 待办 2 项 · 今日有 1 页未读", "todoLabel": "今日待办：2 项未完成", "diaryLabel": "今日日记：还未落笔（1 页未读）"})
    assert (controller._pending, controller._unread) == (2, 1)
    assert fake.title == "朝夕 · 待办 2 项 · 今日有 1 页未读"
    assert _count_rgb(fake.icon, red) > 0 and _count_rgb(fake.icon, green) == 0
    assert fake.icon is not first_icon and fake.menu_updates == 2

    controller.update_status({"pendingTodos": 0, "unreadToday": 0, "badge": 0, "tooltip": "朝夕 · 今日已落笔，待办已清空", "todoLabel": "今日待办：已全部完成", "diaryLabel": "今日日记：已落笔，无未读"})
    assert fake.title == "朝夕 · 今日已落笔，待办已清空"
    assert _count_rgb(fake.icon, red) == 0 and _count_rgb(fake.icon, green) == 0
    assert fake.icon.size == (256, 256) and fake.menu_updates == 3

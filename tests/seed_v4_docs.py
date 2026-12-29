# -*- coding: utf-8 -*-
"""向全新的文档演示数据目录写入一组以本机「今天」为基准的示例内容。"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8798"
ROOT = Path(__file__).resolve().parent.parent
VOICE = ROOT / "tests" / "fixtures" / "voice.wav"


def api(method, path, **kwargs):
    r = requests.request(method, BASE + path, timeout=20, **kwargs)
    r.raise_for_status()
    return r.json()


def main():
    today = date.today()
    day0 = today.isoformat()
    day_minus_2 = (today - timedelta(days=2)).isoformat()
    day_minus_3 = (today - timedelta(days=3)).isoformat()
    att = api("POST", "/api/attachments", files={"file": ("voice.wav", VOICE.read_bytes(), "audio/wav")})["attachment"]
    audio_html = (
        '第二篇：初雪落在旧操场上，薄薄的一层。从图书馆出来的时候，路灯刚好亮起，世界忽然安静了下来。'
        f'<span class="embed diary-audio" contenteditable="false" data-name="voice.wav"><span class="audio-badge">wave</span>'
        f'<span class="audio-main"><span class="audio-name">voice.wav</span><audio controls preload="metadata" src="{att["url"]}"></audio></span></span>'
    )
    diaries = [
        (day_minus_3, "sunny", 60, "把这一周的高数错题重新整理了一遍，发现很多卡住的地方其实只是概念没有真正想清楚。", "把这一周的高数错题重新整理了一遍，发现很多卡住的地方其实只是概念没有真正想清楚。"),
        (day_minus_2, "cloudy", 42, audio_html, "第二篇：初雪落在旧操场上，薄薄的一层。从图书馆出来的时候，路灯刚好亮起，世界忽然安静了下来。"),
        (day0, "sunny", 72, "今天调试了朝夕的新功能，还喝了桂花拿铁。窗外的风很轻，屏幕上是慢慢成形的日子。", "今天调试了朝夕的新功能，还喝了桂花拿铁。窗外的风很轻，屏幕上是慢慢成形的日子。"),
    ]
    for d, weather, mood, html, text in diaries:
        api("PUT", f"/api/diaries/{d}", json={"contentHtml": html, "contentText": text, "weather": weather, "mood": mood})

    sec = api("POST", "/api/sections", json={"name": "读书摘抄", "icon": "book"})["section"]
    sid = sec["id"]
    for title, content, color, sec_id in [
        ("今天要买的东西", "牛奶、面包与一束洋桔梗", "sky", "todo"),
        ("桂花拿铁配方", "浓缩咖啡里加一勺桂花蜜。\n最后撒上干桂花。", "amber", "spark"),
        ("高数复习", "第七章 微分方程\n错题整理到第 42 页。", "mint", "study"),
        ("海边的句子", "潮水退去以后，沙滩上留下了整个天空。", "peach", sid),
    ]:
        api("POST", "/api/notes", json={"date": day0, "sectionId": sec_id, "title": title, "content": content, "color": color})
    for time, title, note in [
        ("10:00", "交高数作业", "记得带上错题本"),
        ("21:30", "星轨观测夜", "带上望远镜和热可可"),
    ]:
        api("POST", "/api/events", json={"date": day0, "time": time, "title": title, "note": note})
    print("docs data seeded for", day0, "custom section:", sid)


if __name__ == "__main__":
    main()

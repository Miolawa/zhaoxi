"""公历、农历与节日的轻量推算。

农历换算基于 vendored 的 lunardate（MIT，1900-2099）。
这里只负责“某一天显示什么”，不参与日记内容的存取。
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache

from lunardate import LunarDate

MIN_YEAR = 1900
MAX_YEAR = 2099

LUNAR_MONTH_NAMES = [
    "",
    "正",
    "二",
    "三",
    "四",
    "五",
    "六",
    "七",
    "八",
    "九",
    "十",
    "冬",
    "腊",
]

CN_DIGITS = "一二三四五六七八九十"
WEEKDAY_CN = ["一", "二", "三", "四", "五", "六", "日"]

FIXED_SOLAR_FESTIVALS = {
    (1, 1): "元旦",
    (2, 14): "情人节",
    (3, 8): "妇女节",
    (3, 12): "植树节",
    (4, 1): "愚人节",
    (5, 1): "劳动节",
    (5, 4): "青年节",
    (6, 1): "儿童节",
    (7, 1): "建党节",
    (8, 1): "建军节",
    (9, 10): "教师节",
    (10, 1): "国庆节",
    (10, 31): "万圣夜",
    (12, 24): "平安夜",
    (12, 25): "圣诞节",
}

LUNAR_FESTIVALS = {
    (1, 1): "春节",
    (1, 15): "元宵节",
    (2, 2): "龙抬头",
    (5, 5): "端午节",
    (7, 7): "七夕节",
    (7, 15): "中元节",
    (8, 15): "中秋节",
    (9, 9): "重阳节",
    (10, 1): "寒衣节",
    (12, 8): "腊八节",
    (12, 23): "小年",
}


def _lunar_day_name(day: int) -> str:
    if day == 10:
        return "初十"
    if day == 20:
        return "二十"
    if day == 30:
        return "三十"
    prefix = "初" if day < 10 else ("十" if day < 20 else "廿")
    tail = day % 10
    return prefix + CN_DIGITS[tail - 1]


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date:
    """month 中第 n 个 weekday（周一到周日为 0..6）。"""
    first = dt.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + dt.timedelta(days=offset + 7 * (n - 1))


def _qingming_day(year: int) -> int | None:
    """21 世纪清明日期（4 月 4/5 日），用于节日标注。"""
    if 2000 <= year <= 2099:
        y = year % 100
        return int(y * 0.2422 + 4.81) - y // 4
    if 1900 <= year <= 1999:
        y = year % 100
        return int(y * 0.2422 + 5.59) - y // 4
    return None


def _solar_festival(day: dt.date) -> str | None:
    if day.month == 4 and day.day == _qingming_day(day.year):
        return "清明"
    fixed = FIXED_SOLAR_FESTIVALS.get((day.month, day.day))
    if fixed:
        return fixed
    if day.month == 5 and day.weekday() == 6 and 8 <= day.day <= 14:
        return "母亲节"
    if day.month == 6 and day.weekday() == 6 and 15 <= day.day <= 21:
        return "父亲节"
    if day.month == 11 and day.weekday() == 3 and 22 <= day.day <= 28:
        return "感恩节"
    return None


def day_info(day: dt.date) -> dict:
    """返回一天的节日与农历展示信息。"""
    lunar_label = ""
    lunar_festival = None
    try:
        lunar = LunarDate.from_solar_date(day.year, day.month, day.day)
        is_leap = bool(lunar.isLeapMonth)
        month_name = ("闰" if is_leap else "") + LUNAR_MONTH_NAMES[lunar.month] + "月"
        if lunar.day == 1:
            lunar_label = month_name
        else:
            lunar_label = month_name + _lunar_day_name(lunar.day)
        if not is_leap:
            lunar_festival = LUNAR_FESTIVALS.get((lunar.month, lunar.day))
            if lunar.month == 12:
                try:
                    nxt = LunarDate.from_solar_date(
                        (day + dt.timedelta(days=1)).year,
                        (day + dt.timedelta(days=1)).month,
                        (day + dt.timedelta(days=1)).day,
                    )
                    if nxt.month == 1 and nxt.day == 1 and not bool(nxt.isLeapMonth):
                        lunar_festival = "除夕"
                except Exception:
                    pass
    except Exception:
        lunar_label = ""

    solar_festival = _solar_festival(day)
    festival = lunar_festival or solar_festival
    return {
        "festival": festival,
        "lunar": lunar_label,
        "lunarFestival": lunar_festival,
        "solarFestival": solar_festival,
        "weekday": day.weekday(),
    }


@lru_cache(maxsize=24)
def get_year_calendar(year: int) -> dict[str, dict]:
    """返回某一年每一天的节日 / 农历信息，键为 YYYY-MM-DD。"""
    if not (MIN_YEAR <= year <= MAX_YEAR):
        raise ValueError(f"年份需在 {MIN_YEAR}–{MAX_YEAR} 之间")
    result: dict[str, dict] = {}
    current = dt.date(year, 1, 1)
    end = dt.date(year, 12, 31)
    while current <= end:
        result[current.isoformat()] = day_info(current)
        current += dt.timedelta(days=1)
    return result


def festival_info(day: dt.date) -> dict:
    return get_year_calendar(day.year)[day.isoformat()]

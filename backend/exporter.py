"""朝夕 · 把本机日记导出为一份排版精美的 Word 文档（可选连同本地语音附件打包为 ZIP）。

公开接口：
- ``build_diary_docx(store, start_date=None, end_date=None, audio_manifest=None) -> bytes``：
  只读 ``store``（不修改数据、不写临时文件、不联网），可按闭区间筛选日记，
  返回可直接保存为 ``.docx`` 的二进制内容；
- ``export_filename(now=None, start_date=None, end_date=None, extension="docx") -> str``：
  生成形如 ``朝夕日记_2026-12-23.docx`` / ``朝夕日记_2026-12-23.zip`` 的文件名；
- ``build_export_bundle(store, start_date=None, end_date=None, package_audio=True) -> dict``：
  在 ``store.lock`` 下做一致性只读快照，在内存中生成纯 Word（``.docx``）或连同本地
  音频附件的 ZIP 包，返回二进制内容与导出元信息。

实现仅依赖 python-docx 与标准库；图片解码失败时会尝试用已安装的 Pillow 转成 PNG，
仍然失败则降级为文字占位，保证任何一篇日记的异常内容都不会中断整份导出。
"""

from __future__ import annotations

import copy
import datetime as dt
import re
import zipfile
from collections.abc import Mapping
from contextlib import nullcontext
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from typing import Iterable
from urllib.parse import unquote, urlsplit

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

__all__ = ["build_diary_docx", "export_filename", "build_export_bundle"]

# ---------------------------------------------------------------------------
# 视觉常量
# ---------------------------------------------------------------------------
TERRACOTTA = "B85C38"  # 温暖陶土色：标题与强调
INK = "3A3532"  # 正文深灰
MUTED = "8A796C"  # 元信息、占位文字
COVER_META = "5A4E46"
FOOTER_COLOR = "9A8B7F"
HAIRLINE = "EADFD5"

FONT_LATIN = "Microsoft YaHei"
FONT_EAST = "微软雅黑"
CODE_LATIN = "Consolas"

IMAGE_WIDTH = Cm(13.0)
IMAGE_MAX_HEIGHT = Cm(18.5)
PAGE_CONTENT_WIDTH_CM = 16.2

EMPTY_BODY_TEXT = "这一页没有留下文字，只有一段安静的空白。"
COVER_SUBTITLE = "愿每一个认真生活的日子，都被温柔地记住。"
FOOTER_TEXT = "朝夕 · 只保存在本机的日记"

WEATHER_LABELS = {
    "sunny": "晴",
    "partly": "多云",
    "overcast": "阴",
    "light-rain": "小雨",
    "heavy-rain": "大雨",
    "thunder": "雷阵雨",
    "snow": "雪",
    "fog": "雾",
    "wind": "风",
}

WEEKDAYS_FULL = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")

# 与前端 app.js 的 moodText() 保持一致
MOOD_BANDS = (
    (12, "难过"),
    (28, "低落"),
    (43, "微涩"),
    (56, "一般"),
    (71, "平静"),
    (87, "愉快"),
)

# (底纹, 左边框, 标题色)
NOTE_PALETTE = {
    "amber": ("FDF3DF", "D9A441", "8A5A12"),
    "mint": ("E9F5EE", "6BA88A", "2F6B4F"),
    "peach": ("FCEDE6", "D98C6A", "9A4F2E"),
    "sky": ("EAF3FA", "6C9FC6", "2F5F85"),
    "lavender": ("F1ECF8", "9A86C4", "5A467E"),
}
QUOTE_FILL = "F8F4EF"
QUOTE_BORDER = "D9C7B8"

_WS_RE = re.compile(r"[\s\u200b\u200c\u200d\ufeff]+")
_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_ISO_DATE_RE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")
_SUPPORTED_EXPORT_EXTENSIONS = ("docx", "zip")

AUDIO_FOLDER = "音频附件"
README_FILENAME = "导出说明.txt"

# 打包音频文件名时清理的非法字符（Windows / ZIP 通用）
_ILLEGAL_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_WINDOWS_RESERVED_NAMES = frozenset(
    {"con", "prn", "aux", "nul", "clock$"}
    | {f"com{i}" for i in range(1, 10)}
    | {f"lpt{i}" for i in range(1, 10)}
)


# ===========================================================================
# 1. 数据快照与元信息
# ===========================================================================
def _parse_filter_date(value, label: str) -> dt.date | None:
    """解析日期范围端点：``None`` / ``""`` 表示不限，其余必须是 ``date`` 或 ``YYYY-MM-DD``。"""

    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if not _ISO_DATE_RE.match(text):
            raise ValueError(
                f"{label}格式不正确：{text!r}，请使用 YYYY-MM-DD 格式，例如 2026-12-21。"
            )
        try:
            return dt.date.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"{label}不是合法日期：{text}，请检查年月日是否正确。") from exc
    raise ValueError(f"{label}格式不正确：{value!r}，请使用 YYYY-MM-DD 格式的日期。")


def _parse_date_range(start_date, end_date) -> tuple[dt.date | None, dt.date | None]:
    start = _parse_filter_date(start_date, "开始日期")
    end = _parse_filter_date(end_date, "结束日期")
    if start is not None and end is not None and start > end:
        raise ValueError(
            f"开始日期（{start.isoformat()}）不能晚于结束日期（{end.isoformat()}）。"
        )
    return start, end


def _normalize_extension(extension) -> str:
    if not isinstance(extension, str):
        raise ValueError("导出格式无效，仅支持 docx 或 zip。")
    ext = extension.strip().strip(".").lower()
    if ext not in _SUPPORTED_EXPORT_EXTENSIONS:
        raise ValueError(f"不支持的导出格式：{extension!r}，仅支持 docx 或 zip。")
    return ext


def export_filename(now=None, start_date=None, end_date=None, extension="docx") -> str:
    """返回导出文件名，如 ``朝夕日记_2026-12-23.docx`` 或 ``朝夕日记_2026-12-23.zip``。

    ``now`` 可传入 ``datetime`` / ``date``，缺省使用今天；``extension`` 支持 ``docx``
    或 ``zip``（可带前导点，输出统一小写且不带多余点）。``start_date`` / ``end_date``
    仅为接口一致性做合法性校验，文件名保持只含导出日期。
    """

    ext = _normalize_extension(extension)
    _parse_date_range(start_date, end_date)
    if isinstance(now, dt.datetime):
        day = now.date()
    elif isinstance(now, dt.date):
        day = now
    elif isinstance(now, str):
        try:
            day = dt.date.fromisoformat(now.strip()[:10])
        except ValueError:
            day = dt.date.today()
    else:
        day = dt.date.today()
    return f"朝夕日记_{day.isoformat()}.{ext}"


def _lock_guard(store):
    lock = getattr(store, "lock", None)
    return lock if lock is not None and hasattr(lock, "__enter__") else nullcontext()


def _copy_diaries(store) -> dict:
    """深拷贝 ``store.data["diaries"]``；调用方需已按需持有 ``store.lock``。"""

    data = getattr(store, "data", None)
    diaries = data.get("diaries", {}) if isinstance(data, dict) else {}
    if not isinstance(diaries, dict):
        diaries = {}
    return copy.deepcopy(diaries)


def _snapshot_diaries(store) -> dict:
    """在 store 的锁内做一次深拷贝，后续渲染只读这份副本。"""

    with _lock_guard(store):
        return _copy_diaries(store)


def _entries_from_diaries(
    diaries: dict, start_date: dt.date | None = None, end_date: dt.date | None = None
) -> list[tuple[dt.date, dict]]:
    """按日期升序返回 ``[(date, diary_dict), ...]``，按闭区间筛选。"""

    items: list[tuple[dt.date, dict]] = []
    for key, entry in diaries.items():
        if not isinstance(entry, dict):
            continue
        day: dt.date | None = None
        for candidate in (key, entry.get("date")):
            if not isinstance(candidate, str):
                continue
            try:
                day = dt.date.fromisoformat(candidate.strip()[:10])
                break
            except ValueError:
                continue
        if day is None:
            continue
        if start_date is not None and day < start_date:
            continue
        if end_date is not None and day > end_date:
            continue
        items.append((day, entry))
    items.sort(key=lambda pair: pair[0])
    return items


def _collect_entries(
    store, start_date: dt.date | None = None, end_date: dt.date | None = None
) -> list[tuple[dt.date, dict]]:
    """按日期升序返回 ``[(date, diary_dict), ...]``，只取 diaries 中的条目。"""

    with _lock_guard(store):
        diaries = _copy_diaries(store)
    return _entries_from_diaries(diaries, start_date, end_date)


def _mood_value(raw) -> int:
    if isinstance(raw, bool):
        raw = None
    try:
        value = int(round(float(raw)))
    except (TypeError, ValueError, OverflowError):
        value = 50
    return max(0, min(100, value))


def _mood_label(value: int) -> str:
    for upper, label in MOOD_BANDS:
        if value <= upper:
            return label
    return "开心"


def _word_count(entry: dict) -> int:
    raw = entry.get("wordCount")
    if raw is not None and not isinstance(raw, bool):
        try:
            return max(0, int(raw))
        except (TypeError, ValueError, OverflowError):
            pass
    text = entry.get("contentText")
    if not isinstance(text, str):
        return 0
    return len(_WS_RE.sub("", text))


def _format_timestamp(raw) -> str:
    """把 ISO 时间格式化为精确到分钟的本地展示文本。"""

    if not isinstance(raw, str) or not raw.strip():
        return "未记录"
    text = raw.strip()
    try:
        value = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        return value.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        pass
    try:
        value = dt.datetime.combine(dt.date.fromisoformat(text[:10]), dt.time())
        return value.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return text


def _festival_for(day: dt.date) -> dict:
    """读取 store 使用的日历数据（节日 / 农历）；取不到时静默降级为仅星期。"""

    try:
        from .calendar_data import festival_info

        info = festival_info(day)
        return info if isinstance(info, dict) else {}
    except Exception:
        return {}


def _date_heading(day: dt.date) -> str:
    text = f"{day.year}年{day.month}月{day.day}日 · {WEEKDAYS_FULL[day.weekday()]}"
    festival = _festival_for(day).get("festival")
    if festival:
        text += f" · {festival}"
    return text


def _meta_text(entry: dict) -> str:
    weather_key = str(entry.get("weather") or "").strip()
    weather_label = WEATHER_LABELS.get(weather_key, weather_key or "未记录")
    mood = _mood_value(entry.get("mood"))
    mood_label = _mood_label(mood)
    words = _word_count(entry)
    updated = _format_timestamp(entry.get("updatedAt") or entry.get("createdAt"))
    return (
        f"天气：{weather_label}　·　心情：{mood_label}（{mood}）"
        f"　·　字数：{words} 字　·　最后编辑：{updated}"
    )


# ===========================================================================
# 2. HTML -> 轻量节点树 -> 排版块
# ===========================================================================
class _HtmlNode:
    __slots__ = ("tag", "attrs", "children", "text")

    def __init__(self, tag: str, attrs: dict | None = None, text: str = ""):
        self.tag = tag
        self.attrs = attrs or {}
        self.children: list[_HtmlNode] = []
        self.text = text


_VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


class _DiaryHtmlParser(HTMLParser):
    """宽容的 HTML 解析器：自动修补未闭合 / 多余的标签，不抛异常。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _HtmlNode("#root")
        self.stack: list[_HtmlNode] = [self.root]

    @staticmethod
    def _attrs(attrs) -> dict:
        result: dict[str, str] = {}
        for key, value in attrs or []:
            if not key:
                continue
            result[str(key).lower()] = "" if value is None else str(value)
        return result

    def handle_starttag(self, tag, attrs):
        tag = (tag or "").lower()
        node = _HtmlNode(tag, self._attrs(attrs))
        self.stack[-1].children.append(node)
        if tag not in _VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        tag = (tag or "").lower()
        self.stack[-1].children.append(_HtmlNode(tag, self._attrs(attrs)))

    def handle_endtag(self, tag):
        tag = (tag or "").lower()
        if tag in _VOID_TAGS:
            return
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(_HtmlNode("#text", text=data))

    # 注释、声明、处理指令一律忽略
    def handle_comment(self, data):
        return

    def handle_decl(self, decl):
        return

    def handle_pi(self, data):
        return

    def unknown_decl(self, data):
        return


_LEAF_BLOCKS = {
    "div",
    "p",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "figcaption",
    "dt",
    "dd",
    "td",
    "th",
    "caption",
    "address",
}
_STRUCTURAL_BLOCKS = {
    "section",
    "article",
    "header",
    "footer",
    "main",
    "aside",
    "figure",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "dl",
}
_SKIP_TAGS = {
    "script",
    "style",
    "svg",
    "math",
    "template",
    "noscript",
    "button",
    "input",
    "select",
    "textarea",
    "video",
    "iframe",
    "object",
    "embed",
    "canvas",
    "link",
    "meta",
    "base",
    "source",
    "track",
}
_INLINE_FORMATS = {
    "b": frozenset({"bold"}),
    "strong": frozenset({"bold"}),
    "i": frozenset({"italic"}),
    "em": frozenset({"italic"}),
    "u": frozenset({"underline"}),
    "ins": frozenset({"underline"}),
    "s": frozenset({"strike"}),
    "strike": frozenset({"strike"}),
    "del": frozenset({"strike"}),
    "mark": frozenset({"mark"}),
    "code": frozenset({"code"}),
    "kbd": frozenset({"code"}),
    "samp": frozenset({"code"}),
    "tt": frozenset({"code"}),
    "sub": frozenset({"sub"}),
    "sup": frozenset({"sup"}),
    "small": frozenset({"small"}),
}
_BLOCK_TAGS = _LEAF_BLOCKS | _STRUCTURAL_BLOCKS | {"div", "p", "ul", "ol", "li", "blockquote", "pre", "hr"}


def _normalize_text(text: str, *, pre: bool = False) -> str:
    if not text:
        return ""
    text = (
        text.replace("\u00a0", " ")
        .replace("\u200b", "")
        .replace("\u200c", "")
        .replace("\u200d", "")
        .replace("\ufeff", "")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    if pre:
        return text
    return re.sub(r"[\t\n\f\v ]+", " ", text)


def _classes(node: _HtmlNode) -> set[str]:
    return set((node.attrs.get("class") or "").split())


def _is_embed(node: _HtmlNode, classes: set[str] | None = None) -> bool:
    classes = classes if classes is not None else _classes(node)
    if "embed" in classes or "sticky-embed" in classes:
        return True
    return bool(classes & {"diary-image", "diary-audio", "diary-file"})


def _find_first(node: _HtmlNode, classes: Iterable[str]) -> _HtmlNode | None:
    wanted = set(classes)
    stack = list(reversed(node.children))
    while stack:
        current = stack.pop()
        if current.tag == "#text":
            continue
        if _classes(current) & wanted:
            return current
        stack.extend(reversed(current.children))
    return None


def _find_first_tag(node: _HtmlNode, tag: str) -> _HtmlNode | None:
    stack = list(reversed(node.children))
    while stack:
        current = stack.pop()
        if current.tag == "#text":
            continue
        if current.tag == tag:
            return current
        stack.extend(reversed(current.children))
    return None


def _plain_text(node: _HtmlNode | None, skip: tuple[_HtmlNode, ...] = ()) -> str:
    if node is None:
        return ""
    if skip and any(node is item for item in skip):
        return ""
    if node.tag == "#text":
        return _normalize_text(node.text, pre=True)
    if node.tag == "br":
        return "\n"
    if node.tag in _SKIP_TAGS or "embed-remove" in _classes(node):
        return ""
    return "".join(_plain_text(child, skip) for child in node.children)


def _display_basename(src: str) -> str:
    """从 src 里取一个仅用于展示的文件名；绝不用于文件系统寻址。"""

    text = (src or "").strip()
    if not text:
        return ""
    try:
        parsed = urlsplit(text)
    except ValueError:
        parsed = None
    if parsed is not None and parsed.scheme == "data":
        return ""
    path = parsed.path if parsed is not None else text
    path = unquote(path or "").replace("\\", "/").rstrip("/")
    name = path.rsplit("/", 1)[-1] if path else ""
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[:120]


def _display_name_from_embed(node: _HtmlNode, default: str) -> str:
    for attr in ("data-name", "data-stored", "alt", "title"):
        value = (node.attrs.get(attr) or "").strip()
        if value:
            return value
    text = _plain_text(node).strip()
    return text or default


def _audio_name(node: _HtmlNode, audio: _HtmlNode | None) -> str:
    name = (node.attrs.get("data-name") or "").strip()
    if not name:
        name_el = _find_first(node, {"audio-name"})
        if name_el is not None:
            name = _plain_text(name_el).strip()
    if not name and audio is not None:
        name = _display_basename(audio.attrs.get("src", ""))
    return name or "语音"


def _local_audio_stored(src: str) -> str:
    """从音频 src 提取受信的本地存储文件名；外链 / data URI / 非法路径返回空串。

    命名规则与 ``_resolve_attachment`` 保持一致；这里只做纯字符串校验，不访问文件系统。
    """

    text = (src or "").strip()
    if not text:
        return ""
    try:
        parsed = urlsplit(text)
    except ValueError:
        return ""
    if parsed.scheme or parsed.netloc or text.startswith("//"):
        return ""
    raw_path = unquote(parsed.path or "").replace("\\", "/")
    stripped = raw_path.strip("/")
    if not stripped:
        return ""
    if not (stripped.startswith("attachments/") or "/" not in stripped):
        return ""
    name = stripped.rsplit("/", 1)[-1]
    if not _SAFE_FILENAME_RE.match(name) or name in (".", ".."):
        return ""
    return name


def _audio_block_payload(name: str, src: str) -> dict:
    return {
        "type": "placeholder",
        "text": f"[语音：{name}]",
        "audio": {"name": name, "src": src, "stored": _local_audio_stored(src)},
    }


def _file_name(node: _HtmlNode) -> str:
    name = (node.attrs.get("data-name") or "").strip()
    if not name:
        name_el = _find_first(node, {"file-name"})
        if name_el is not None:
            name = _plain_text(name_el).strip()
    if not name:
        name = (node.attrs.get("data-stored") or "").strip()
    return name or "文件"


def _sticky_block(node: _HtmlNode) -> dict:
    classes = _classes(node)
    color = "amber"
    for item in classes:
        if item.startswith("note-color-"):
            candidate = item[len("note-color-") :]
            if candidate in NOTE_PALETTE:
                color = candidate
    title_el = _find_first(node, {"sticky-title"})
    content_el = _find_first(node, {"sticky-content"})
    title = _plain_text(title_el) if title_el is not None else ""
    if content_el is not None:
        content = _plain_text(content_el)
    else:
        skip = (title_el,) if title_el is not None else ()
        content = _plain_text(node, skip)
    title = re.sub(r"\s+", " ", title.replace("\u00a0", " ")).strip()
    content = (
        content.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u00a0", " ")
    )
    content = "\n".join(line.rstrip() for line in content.split("\n")).strip("\n")
    return {"type": "sticky", "title": title, "content": content, "color": color}


def _embed_block(node: _HtmlNode) -> dict:
    classes = _classes(node)
    if "sticky-embed" in classes or _find_first(node, {"sticky-content", "sticky-title"}) is not None:
        return _sticky_block(node)

    audio = node if node.tag == "audio" else _find_first_tag(node, "audio")
    if "diary-audio" in classes or audio is not None:
        name = _audio_name(node, audio)
        src = ""
        if audio is not None:
            src = audio.attrs.get("src") or ""
        if not src:
            src = node.attrs.get("data-src") or ""
        return _audio_block_payload(name, src)

    if "diary-file" in classes:
        return {"type": "placeholder", "text": f"[文件：{_file_name(node)}]"}

    img = node if node.tag == "img" else _find_first_tag(node, "img")
    if "diary-image" in classes or img is not None:
        if img is not None:
            return {
                "type": "image",
                "src": img.attrs.get("src") or "",
                "alt": img.attrs.get("alt") or "",
            }
        return {"type": "placeholder", "text": f"[图片：{_display_name_from_embed(node, '图片')}]"}

    # 未知类型的 embed：保留其中可见的文字
    text = _plain_text(node).strip()
    return {"type": "paragraph", "runs": [(text, frozenset())] if text else []}


def _append_run(runs: list, text: str, flags: frozenset) -> None:
    if not text:
        return
    if runs and runs[-1][1] == flags and not runs[-1][0].endswith("\n") and not text.startswith("\n"):
        runs[-1] = (runs[-1][0] + text, flags)
    else:
        runs.append((text, flags))


def _make_para(runs: list, ctx: dict | None, *, heading: bool = False) -> dict:
    block: dict = {"type": "paragraph", "runs": runs}
    if ctx:
        if ctx.get("quote"):
            block["quote"] = True
        if ctx.get("pre"):
            block["pre"] = True
    if heading:
        block["heading"] = True
    return block


def _flush_runs(runs: list, blocks: list, ctx: dict, *, force: bool = False) -> None:
    """把当前行内内容收束为一个段落块。"""

    if not runs:
        return
    merged: list[tuple[str, frozenset]] = []
    for text, flags in runs:
        if not text:
            continue
        if merged and merged[-1][1] == flags:
            merged[-1] = (merged[-1][0] + text, flags)
        else:
            merged.append((text, flags))
    runs.clear()
    if not merged:
        return

    # 结束标签前单独的一个 <br> 是 contenteditable 的占位符，去掉它
    last_text, last_flags = merged[-1]
    if last_text.endswith("\n"):
        remainder = last_text[:-1]
        if remainder:
            merged[-1] = (remainder, last_flags)
        else:
            merged.pop()

    if not merged:
        if force:
            blocks.append(_make_para([], ctx))
        return
    if all((not text.strip() and "\n" not in text) for text, _ in merged):
        if force:
            blocks.append(_make_para([], ctx))
        return
    blocks.append(_make_para(merged, ctx))


def _walk_node(
    node: _HtmlNode,
    flags: frozenset,
    runs: list,
    blocks: list,
    ctx: dict,
) -> None:
    if node.tag == "#text":
        text = _normalize_text(node.text, pre=bool(ctx.get("pre")))
        if text:
            _append_run(runs, text, flags)
        return

    tag = node.tag
    classes = _classes(node)
    if _is_embed(node, classes):
        _flush_runs(runs, blocks, ctx, force=False)
        blocks.append(_embed_block(node))
        return
    if tag == "br":
        _append_run(runs, "\n", flags)
        return
    if tag == "img":
        _flush_runs(runs, blocks, ctx, force=False)
        blocks.append(
            {
                "type": "image",
                "src": node.attrs.get("src") or "",
                "alt": node.attrs.get("alt") or "",
            }
        )
        return
    if tag in _SKIP_TAGS:
        return
    if tag == "audio":
        _flush_runs(runs, blocks, ctx, force=False)
        src = node.attrs.get("src") or ""
        name = _display_basename(src) or "语音"
        blocks.append(_audio_block_payload(name, src))
        return
    if tag == "hr":
        _flush_runs(runs, blocks, ctx, force=False)
        blocks.append({"type": "divider"})
        return
    if tag in _INLINE_FORMATS:
        new_flags = flags | _INLINE_FORMATS[tag]
        for child in node.children:
            _walk_node(child, new_flags, runs, blocks, ctx)
        return
    if tag in _BLOCK_TAGS:
        _flush_runs(runs, blocks, ctx, force=False)
        blocks.extend(_parse_block(node, flags, ctx))
        return
    # 未知标签 / 行内包裹标签：递归取其中文字
    for child in node.children:
        _walk_node(child, flags, runs, blocks, ctx)


def _parse_list(node: _HtmlNode, ordered: bool, flags: frozenset, ctx: dict, depth: int) -> list:
    out: list = []
    index = 0
    for child in node.children:
        if child.tag == "#text":
            continue
        classes = _classes(child)
        if _is_embed(child, classes):
            out.append(_embed_block(child))
            continue
        if child.tag in ("ul", "ol"):
            out.extend(_parse_list(child, child.tag == "ol", flags, ctx, depth + 1))
            continue
        if child.tag != "li":
            if child.tag in _BLOCK_TAGS:
                out.extend(_parse_block(child, flags, ctx))
            continue
        index += 1
        marker = f"{index}. " if ordered else "• "
        li_ctx = dict(ctx)
        li_ctx["quote"] = False
        li_blocks: list = []
        li_runs: list = []
        nested: list[_HtmlNode] = []
        for grand in child.children:
            if grand.tag in ("ul", "ol") and not _is_embed(grand, _classes(grand)):
                nested.append(grand)
                continue
            _walk_node(grand, flags, li_runs, li_blocks, li_ctx)
        _flush_runs(li_runs, li_blocks, li_ctx, force=True)
        if not li_blocks:
            li_blocks.append({"type": "paragraph", "runs": []})
        first = li_blocks[0]
        if first.get("type") != "paragraph":
            li_blocks.insert(0, {"type": "paragraph", "runs": []})
            first = li_blocks[0]
        first["runs"].insert(0, (marker, frozenset()))
        first["list_depth"] = depth
        for block in li_blocks:
            if block.get("type") == "paragraph" and block.get("quote"):
                block.pop("quote", None)
        out.extend(li_blocks)
        for nested_list in nested:
            out.extend(_parse_list(nested_list, nested_list.tag == "ol", flags, ctx, depth + 1))
    return out


def _parse_block(node: _HtmlNode, flags: frozenset, ctx: dict) -> list:
    tag = node.tag
    classes = _classes(node)
    if _is_embed(node, classes):
        return [_embed_block(node)]
    if tag in ("ul", "ol"):
        return _parse_list(node, tag == "ol", flags, ctx, depth=0)
    if tag == "hr":
        return [{"type": "divider"}]

    out: list = []
    if tag == "blockquote":
        qctx = dict(ctx)
        qctx["quote"] = True
        runs: list = []
        for child in node.children:
            _walk_node(child, flags, runs, out, qctx)
        _flush_runs(runs, out, qctx, force=False)
        return out
    if tag == "pre":
        pctx = dict(ctx)
        pctx["pre"] = True
        runs = []
        for child in node.children:
            _walk_node(child, flags | frozenset({"code"}), runs, out, pctx)
        _flush_runs(runs, out, pctx, force=True)
        for block in out:
            if block.get("type") == "paragraph":
                block["pre"] = True
                block.pop("quote", None)
        if not out:
            out.append(_make_para([], pctx))
        return out

    is_leaf = tag in _LEAF_BLOCKS
    is_heading = len(tag) == 2 and tag[0] == "h" and tag[1].isdigit()
    runs = []
    for child in node.children:
        _walk_node(child, flags, runs, out, ctx)
    _flush_runs(runs, out, ctx, force=is_leaf)
    if is_heading:
        for block in out:
            if block.get("type") == "paragraph":
                block["heading"] = True
    if is_leaf and not out:
        out.append(_make_para([], ctx, heading=is_heading))
    return out


def parse_diary_html(html: str) -> list[dict]:
    """把日记正文 HTML 解析为排版块列表；任何异常 HTML 都不应抛异常。"""

    if not isinstance(html, str) or not html.strip():
        return []
    parser = _DiaryHtmlParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        pass
    blocks: list = []
    runs: list = []
    ctx = {"quote": False, "pre": False}
    try:
        for child in parser.root.children:
            _walk_node(child, frozenset(), runs, blocks, ctx)
        _flush_runs(runs, blocks, ctx, force=False)
    except Exception:
        text = _plain_text(parser.root).strip()
        blocks = [{"type": "paragraph", "runs": [(text, frozenset())]}] if text else []
    return blocks


def _is_blank_paragraph(block: dict) -> bool:
    if block.get("type") != "paragraph":
        return False
    if block.get("quote") or block.get("pre"):
        return False
    return all((not text.strip() and "\n" not in text) for text, _ in block.get("runs", []))


def _trim_blank_edges(blocks: list[dict]) -> list[dict]:
    start = 0
    end = len(blocks)
    while start < end and _is_blank_paragraph(blocks[start]):
        start += 1
    while end > start and _is_blank_paragraph(blocks[end - 1]):
        end -= 1
    return blocks[start:end]


def _blocks_have_content(blocks: list[dict]) -> bool:
    for block in blocks:
        kind = block.get("type")
        if kind in ("image", "placeholder", "sticky"):
            return True
        if kind == "paragraph":
            for text, _ in block.get("runs", []):
                if text.strip() or "\n" in text:
                    return True
    return False


# ===========================================================================
# 3. 附件解析（只读 store 附件目录，绝不访问网络）
# ===========================================================================
def _resolve_attachment(store, src: str) -> tuple[Path | None, str]:
    """返回 ``(本地附件路径或 None, 用于展示 / 占位的文件名)``。"""

    text = (src or "").strip()
    display = _display_basename(text) or "图片"
    if not text:
        return None, display
    try:
        parsed = urlsplit(text)
    except ValueError:
        return None, display
    # 外链、data URI、协议相对地址一律不读取，只保留占位文字
    if parsed.scheme or parsed.netloc or text.startswith("//"):
        return None, display
    raw_path = unquote(parsed.path or "").replace("\\", "/")
    stripped = raw_path.strip("/")
    if not stripped:
        return None, display
    local_ok = stripped.startswith("attachments/") or "/" not in stripped
    if not local_ok:
        return None, display
    name = stripped.rsplit("/", 1)[-1]
    if not _SAFE_FILENAME_RE.match(name) or name in (".", ".."):
        return None, display

    base = getattr(store, "attachments_dir", None)
    if base is None:
        root = getattr(store, "root", None)
        if root is None:
            return None, display
        base = Path(root) / "attachments"
    try:
        base_path = Path(base).resolve()
        candidate = (base_path / name).resolve()
        if candidate.is_file() and candidate.is_relative_to(base_path):
            return candidate, name
    except (OSError, ValueError):
        return None, display
    return None, display


# ===========================================================================
# 4. Word 排版辅助
# ===========================================================================
_PPR_AFTER_PBDR = (
    "w:shd",
    "w:tabs",
    "w:suppressAutoHyphens",
    "w:kinsoku",
    "w:wordWrap",
    "w:overflowPunct",
    "w:topLinePunct",
    "w:autoSpaceDE",
    "w:autoSpaceDN",
    "w:bidi",
    "w:adjustRightInd",
    "w:snapToGrid",
    "w:spacing",
    "w:ind",
    "w:contextualSpacing",
    "w:mirrorIndents",
    "w:suppressOverlap",
    "w:jc",
    "w:textDirection",
    "w:textAlignment",
    "w:textboxTightWrap",
    "w:outlineLvl",
    "w:divId",
    "w:cnfStyle",
    "w:rPr",
    "w:sectPr",
    "w:pPrChange",
)
_PPR_AFTER_SHD = _PPR_AFTER_PBDR[1:]
_RPR_AFTER_SHD = (
    "w:fitText",
    "w:vertAlign",
    "w:rtl",
    "w:cs",
    "w:em",
    "w:lang",
    "w:eastAsianLayout",
    "w:specVanish",
    "w:oMath",
    "w:rPrChange",
)


def _set_style_color(style, hex_color: str) -> None:
    style.font.color.rgb = RGBColor.from_string(hex_color)
    rPr = style.element.get_or_add_rPr()
    color = rPr.find(qn("w:color"))
    if color is not None:
        for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
            key = qn(attr)
            if key in color.attrib:
                del color.attrib[key]


def _apply_style_font(
    style,
    *,
    latin: str = FONT_LATIN,
    east: str = FONT_EAST,
    size: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
    color: str | None = None,
) -> None:
    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        key = qn(attr)
        if key in rFonts.attrib:
            del rFonts.attrib[key]
    rFonts.set(qn("w:ascii"), latin)
    rFonts.set(qn("w:hAnsi"), latin)
    rFonts.set(qn("w:eastAsia"), east)
    rFonts.set(qn("w:cs"), latin)
    if size is not None:
        style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if italic is not None:
        style.font.italic = italic
    if color:
        _set_style_color(style, color)


def _make_style(
    document,
    name: str,
    *,
    base: str = "Normal",
    size: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
    color: str | None = None,
    align=None,
    space_before=None,
    space_after=None,
    line_spacing: float | None = None,
    keep_with_next: bool | None = None,
    keep_together: bool | None = None,
    left_indent=None,
    right_indent=None,
    first_line_indent=None,
    latin: str = FONT_LATIN,
    east: str = FONT_EAST,
):
    try:
        style = document.styles[name]
    except KeyError:
        style = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = document.styles[base]
    style.quick_style = True
    _apply_style_font(style, latin=latin, east=east, size=size, bold=bold, italic=italic, color=color)
    pf = style.paragraph_format
    if align is not None:
        pf.alignment = align
    if space_before is not None:
        pf.space_before = space_before
    if space_after is not None:
        pf.space_after = space_after
    if line_spacing is not None:
        pf.line_spacing = line_spacing
    if keep_with_next is not None:
        pf.keep_with_next = keep_with_next
    if keep_together is not None:
        pf.keep_together = keep_together
    if left_indent is not None:
        pf.left_indent = left_indent
    if right_indent is not None:
        pf.right_indent = right_indent
    if first_line_indent is not None:
        pf.first_line_indent = first_line_indent
    return style


def _format_run_font(
    run,
    *,
    latin: str = FONT_LATIN,
    east: str = FONT_EAST,
    size: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
    color: str | None = None,
) -> None:
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:ascii"), latin)
    rFonts.set(qn("w:hAnsi"), latin)
    rFonts.set(qn("w:eastAsia"), east)
    rFonts.set(qn("w:cs"), latin)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def _set_run_spacing(run, twentieths: int) -> None:
    rPr = run._element.get_or_add_rPr()
    spacing = rPr.find(qn("w:spacing"))
    if spacing is None:
        spacing = OxmlElement("w:spacing")
        rPr.insert_element_before(
            spacing,
            "w:w",
            "w:kern",
            "w:position",
            "w:sz",
            "w:szCs",
            "w:highlight",
            "w:u",
            "w:effect",
            "w:bdr",
            "w:shd",
            *_RPR_AFTER_SHD,
        )
    spacing.set(qn("w:val"), str(twentieths))


def _set_run_shading(run, fill: str) -> None:
    rPr = run._element.get_or_add_rPr()
    shd = rPr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        rPr.insert_element_before(shd, *_RPR_AFTER_SHD)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)


def _set_paragraph_box(
    paragraph,
    *,
    fill: str | None = None,
    border_edge: str | None = None,
    border_color: str | None = None,
    border_size: int = 8,
    border_space: int = 6,
) -> None:
    """给段落加底纹和 / 或单独一条边框（字色保持不变）。"""

    pPr = paragraph._p.get_or_add_pPr()
    if border_edge and border_color:
        pBdr = pPr.find(qn("w:pBdr"))
        if pBdr is None:
            pBdr = OxmlElement("w:pBdr")
            pPr.insert_element_before(pBdr, *_PPR_AFTER_PBDR)
        order = ("top", "left", "bottom", "right", "between", "bar")
        for existing in list(pBdr):
            if existing.tag == qn("w:" + border_edge):
                pBdr.remove(existing)
        edge = OxmlElement("w:" + border_edge)
        edge.set(qn("w:val"), "single")
        edge.set(qn("w:sz"), str(border_size))
        edge.set(qn("w:space"), str(border_space))
        edge.set(qn("w:color"), border_color)
        if border_edge in order:
            edge_rank = order.index(border_edge)
            placed = False
            for existing in list(pBdr):
                local = existing.tag.rsplit("}", 1)[-1]
                if local in order and order.index(local) > edge_rank:
                    existing.addprevious(edge)
                    placed = True
                    break
            if not placed:
                pBdr.append(edge)
        else:
            pBdr.append(edge)
    if fill:
        shd = pPr.find(qn("w:shd"))
        if shd is None:
            shd = OxmlElement("w:shd")
            pPr.insert_element_before(shd, *_PPR_AFTER_SHD)
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)


def _decorate_run(run, flags: frozenset) -> None:
    if "code" in flags:
        _format_run_font(run, latin=CODE_LATIN, east=FONT_EAST, size=9.5, color=INK)
        _set_run_shading(run, "F3ECE4")
    if "bold" in flags:
        run.bold = True
        if "code" not in flags:
            run.font.color.rgb = RGBColor.from_string(TERRACOTTA)
    if "italic" in flags:
        run.italic = True
    if "underline" in flags:
        run.font.underline = True
    if "strike" in flags:
        run.font.strike = True
    if "mark" in flags:
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    if "sub" in flags:
        run.font.subscript = True
    if "sup" in flags:
        run.font.superscript = True
    if "small" in flags and "code" not in flags:
        run.font.size = Pt(9)


def _write_runs(paragraph, runs: list[tuple[str, frozenset]]) -> None:
    for text, flags in runs:
        if not text:
            continue
        lines = text.split("\n")
        for index, line in enumerate(lines):
            if index > 0:
                paragraph.add_run().add_break()
            if line:
                run = paragraph.add_run(line)
                _decorate_run(run, flags)


def _configure_section(document) -> None:
    section = document.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.4)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.4)
    section.header_distance = Cm(1.3)
    section.footer_distance = Cm(1.3)


def _setup_styles(document) -> None:
    styles = document.styles

    normal = styles["Normal"]
    _apply_style_font(normal, size=10.5, color=INK)
    npf = normal.paragraph_format
    npf.line_spacing = 1.5
    npf.space_before = Pt(0)
    npf.space_after = Pt(8)
    npf.widow_control = True

    heading = styles["Heading 1"]
    _apply_style_font(heading, size=17, bold=True, color=TERRACOTTA)
    hpf = heading.paragraph_format
    hpf.keep_with_next = True
    hpf.keep_together = True
    hpf.space_before = Pt(0)
    hpf.space_after = Pt(5)
    hpf.line_spacing = 1.25

    _make_style(
        document,
        "Zhaoxi Brand",
        size=20,
        bold=True,
        color=TERRACOTTA,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=Pt(150),
        space_after=Pt(8),
        line_spacing=1.0,
    )
    _make_style(
        document,
        "Zhaoxi Cover Title",
        size=40,
        bold=True,
        color=TERRACOTTA,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=Pt(6),
        space_after=Pt(14),
        line_spacing=1.05,
    )
    _make_style(
        document,
        "Zhaoxi Cover Subtitle",
        size=13,
        color="7A6A5E",
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=Pt(34),
        line_spacing=1.4,
    )
    _make_style(
        document,
        "Zhaoxi Cover Rule",
        size=6,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=Pt(24),
        line_spacing=1.0,
    )
    _make_style(
        document,
        "Zhaoxi Cover Meta",
        size=11,
        color=COVER_META,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=Pt(8),
        line_spacing=1.3,
    )
    _make_style(
        document,
        "Zhaoxi Cover Time",
        size=9.5,
        color=MUTED,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=Pt(0),
        space_after=Pt(0),
        line_spacing=1.2,
    )
    _make_style(
        document,
        "Zhaoxi Meta",
        size=9.5,
        color=MUTED,
        space_after=Pt(12),
        line_spacing=1.3,
    )
    _make_style(
        document,
        "Zhaoxi Body",
        size=10.5,
        color=INK,
        space_after=Pt(8),
        line_spacing=1.5,
    )
    _make_style(
        document,
        "Zhaoxi Empty Body",
        size=10.5,
        color=MUTED,
        space_before=Pt(6),
        space_after=Pt(8),
        line_spacing=1.5,
    )
    _make_style(
        document,
        "Zhaoxi Quote",
        size=10.5,
        color=INK,
        space_before=Pt(8),
        space_after=Pt(12),
        line_spacing=1.45,
        left_indent=Cm(0.3),
        right_indent=Cm(0.15),
        keep_together=True,
    )
    _make_style(
        document,
        "Zhaoxi Attachment",
        size=9.5,
        color=MUTED,
        space_before=Pt(4),
        space_after=Pt(10),
        line_spacing=1.3,
        left_indent=Cm(0.25),
        right_indent=Cm(0.25),
    )
    _make_style(
        document,
        "Zhaoxi Code",
        latin=CODE_LATIN,
        size=9.5,
        color=INK,
        space_before=Pt(4),
        space_after=Pt(8),
        line_spacing=1.25,
        left_indent=Cm(0.3),
        right_indent=Cm(0.2),
        keep_together=True,
    )
    _make_style(
        document,
        "Zhaoxi List",
        size=10.5,
        color=INK,
        space_after=Pt(5),
        line_spacing=1.45,
    )
    _make_style(
        document,
        "Zhaoxi Subheading",
        size=13,
        bold=True,
        color=TERRACOTTA,
        space_before=Pt(10),
        space_after=Pt(5),
        line_spacing=1.3,
        keep_with_next=True,
    )
    _make_style(
        document,
        "Zhaoxi Empty Title",
        size=22,
        bold=True,
        color=TERRACOTTA,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=Pt(150),
        space_after=Pt(14),
        line_spacing=1.3,
        keep_with_next=True,
    )
    _make_style(
        document,
        "Zhaoxi Empty Text",
        size=11,
        color=MUTED,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=Pt(0),
        space_after=Pt(0),
        line_spacing=1.6,
    )
    _make_style(
        document,
        "Zhaoxi Footer",
        size=8.5,
        color=FOOTER_COLOR,
        space_before=Pt(0),
        space_after=Pt(0),
        line_spacing=1.0,
    )


def _add_page_field(paragraph) -> None:
    def styled(run) -> None:
        _format_run_font(run, size=8.5, color=FOOTER_COLOR)

    begin = paragraph.add_run()
    styled(begin)
    begin_char = OxmlElement("w:fldChar")
    begin_char.set(qn("w:fldCharType"), "begin")
    begin._r.append(begin_char)

    instr = paragraph.add_run()
    styled(instr)
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = " PAGE "
    instr._r.append(instr_text)

    separate = paragraph.add_run()
    styled(separate)
    separate_char = OxmlElement("w:fldChar")
    separate_char.set(qn("w:fldCharType"), "separate")
    separate._r.append(separate_char)

    cached = paragraph.add_run("1")
    styled(cached)

    end = paragraph.add_run()
    styled(end)
    end_char = OxmlElement("w:fldChar")
    end_char.set(qn("w:fldCharType"), "end")
    end._r.append(end_char)


def _setup_footer(document) -> None:
    section = document.sections[0]
    section.different_first_page_header_footer = True
    footer = section.footer
    paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    paragraph.style = document.styles["Zhaoxi Footer"]
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Cm(PAGE_CONTENT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT
    )
    _set_paragraph_box(
        paragraph,
        border_edge="top",
        border_color=HAIRLINE,
        border_size=4,
        border_space=6,
    )
    for text in (FOOTER_TEXT, "\t", "第 "):
        run = paragraph.add_run(text)
        _format_run_font(run, size=8.5, color=FOOTER_COLOR)
    _add_page_field(paragraph)
    end_run = paragraph.add_run(" 页")
    _format_run_font(end_run, size=8.5, color=FOOTER_COLOR)


def _set_core_properties(document, exported_at: dt.datetime) -> None:
    props = document.core_properties
    props.title = "朝夕 · 日记合集"
    props.subject = "朝夕日记合集导出"
    props.author = "朝夕"
    props.last_modified_by = "朝夕"
    props.category = "日记合集"
    props.comments = "只保存在本机的日记。"
    stamp = exported_at.replace(microsecond=0)
    props.created = stamp
    props.modified = stamp
    props.revision = 1


# ===========================================================================
# 5. 封面、空状态与正文渲染
# ===========================================================================
def _date_cn(day: dt.date) -> str:
    return f"{day.year}年{day.month}月{day.day}日"


def _render_cover(
    document,
    entries: list[tuple[dt.date, dict]],
    exported_at: dt.datetime,
    *,
    range_active: bool = False,
) -> None:
    brand = document.add_paragraph(style="Zhaoxi Brand")
    brand_run = brand.add_run("朝夕")
    _format_run_font(brand_run, size=20, bold=True, color=TERRACOTTA)
    _set_run_spacing(brand_run, 160)

    title = document.add_paragraph(style="Zhaoxi Cover Title")
    title_run = title.add_run("日记合集")
    _format_run_font(title_run, size=40, bold=True, color=TERRACOTTA)

    subtitle = document.add_paragraph(style="Zhaoxi Cover Subtitle")
    subtitle_run = subtitle.add_run(COVER_SUBTITLE)
    _format_run_font(subtitle_run, size=13, color="7A6A5E")

    rule = document.add_paragraph(style="Zhaoxi Cover Rule")
    rule.paragraph_format.left_indent = Cm(7.35)
    rule.paragraph_format.right_indent = Cm(7.35)
    _set_paragraph_box(
        rule,
        border_edge="bottom",
        border_color="D8A88F",
        border_size=12,
        border_space=1,
    )

    count = len(entries)
    if entries:
        first_day = entries[0][0]
        last_day = entries[-1][0]
        if first_day == last_day:
            span = _date_cn(first_day)
        else:
            span = f"{_date_cn(first_day)} — {_date_cn(last_day)}"
        range_text = f"{span} · 共 {count} 篇"
    else:
        range_text = "所选范围内尚无记录 · 共 0 篇" if range_active else "尚无记录 · 共 0 篇"
    meta = document.add_paragraph(style="Zhaoxi Cover Meta")
    meta_run = meta.add_run(range_text)
    _format_run_font(meta_run, size=11, color=COVER_META)

    time_para = document.add_paragraph(style="Zhaoxi Cover Time")
    time_run = time_para.add_run(f"导出时间：{exported_at.strftime('%Y-%m-%d %H:%M')}")
    _format_run_font(time_run, size=9.5, color=MUTED)


def _render_empty_state(document, *, range_active: bool = False) -> None:
    title = document.add_paragraph(style="Zhaoxi Empty Title")
    title.paragraph_format.page_break_before = True
    title.paragraph_format.keep_with_next = True
    run = title.add_run("所选日期范围内还没有写下日记" if range_active else "还没有写下日记")
    _format_run_font(run, size=22, bold=True, color=TERRACOTTA)

    body = document.add_paragraph(style="Zhaoxi Empty Text")
    hint = (
        "换一段日期，或把日期范围留空，就能看到其他日子写下的内容。"
        if range_active
        else "等某一天，你想说点什么的时候，这里会为你留一页。"
    )
    body_run = body.add_run(hint)
    _format_run_font(body_run, size=11, color=MUTED)


def _entry_html_blocks(entry: dict) -> list[dict]:
    html = entry.get("contentHtml")
    if isinstance(html, str) and html.strip():
        return _trim_blank_edges(parse_diary_html(html))
    return []


def _render_diary(
    document,
    store,
    day: dt.date,
    entry: dict,
    *,
    first: bool,
    audio_manifest=None,
) -> None:
    heading = document.add_paragraph(style="Heading 1")
    heading.paragraph_format.page_break_before = first
    heading.paragraph_format.space_before = Pt(0 if first else 28)
    heading.paragraph_format.keep_with_next = True
    heading.paragraph_format.keep_together = True
    heading_run = heading.add_run(_date_heading(day))
    _format_run_font(heading_run, size=17, bold=True, color=TERRACOTTA)

    meta = document.add_paragraph(style="Zhaoxi Meta")
    meta.paragraph_format.keep_with_next = True
    _set_paragraph_box(
        meta,
        border_edge="bottom",
        border_color=HAIRLINE,
        border_size=6,
        border_space=6,
    )
    meta_run = meta.add_run(_meta_text(entry))
    _format_run_font(meta_run, size=9.5, color=MUTED)

    blocks = _entry_html_blocks(entry)

    if _blocks_have_content(blocks):
        _write_blocks(document, store, blocks, day=day, audio_manifest=audio_manifest)
        return

    # HTML 没有留下任何可见内容时，退回纯文本 contentText；再没有才提示空白
    fallback = entry.get("contentText")
    if isinstance(fallback, str) and fallback.strip():
        lines = fallback.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if lines:
            for line in lines:
                paragraph = document.add_paragraph(style="Zhaoxi Body")
                if line.strip():
                    run = paragraph.add_run(line)
                    _format_run_font(run, size=10.5, color=INK)
                else:
                    paragraph.paragraph_format.space_after = Pt(2)
            return

    empty = document.add_paragraph(style="Zhaoxi Empty Body")
    empty_run = empty.add_run(EMPTY_BODY_TEXT)
    _format_run_font(empty_run, size=10.5, color=MUTED)


def _add_placeholder(document, text: str) -> None:
    paragraph = document.add_paragraph(style="Zhaoxi Attachment")
    paragraph.paragraph_format.keep_together = True
    _set_paragraph_box(
        paragraph,
        fill="F7F2EC",
        border_edge="left",
        border_color=QUOTE_BORDER,
        border_size=12,
        border_space=8,
    )
    run = paragraph.add_run(text)
    _format_run_font(run, size=9.5, color=MUTED)


def _try_picture(document, source):
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = paragraph.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(10)
    pf.line_spacing = 1.0
    pf.keep_together = True
    run = paragraph.add_run()
    try:
        shape = run.add_picture(source, width=IMAGE_WIDTH)
        return paragraph, shape
    except Exception:
        parent = paragraph._p.getparent()
        if parent is not None:
            parent.remove(paragraph._p)
        return None, None


def _convert_with_pil(path: Path):
    """对 python-docx 不能直接读取的图片格式（如 WebP）做本地转码；失败返回 None。"""

    try:
        from PIL import Image as PILImage

        with PILImage.open(path) as image:
            if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
                image = image.convert("RGBA")
            elif image.mode != "RGB":
                image = image.convert("RGB")
            buffer = BytesIO()
            image.save(buffer, format="PNG")
        buffer.seek(0)
        return buffer
    except Exception:
        return None


def _add_image_block(document, store, block: dict) -> None:
    path, display_name = _resolve_attachment(store, block.get("src") or "")
    alt = (block.get("alt") or "").strip()
    if not display_name or display_name == "图片":
        display_name = alt or "图片"
    shape = None
    if path is not None:
        _, shape = _try_picture(document, str(path))
        if shape is None:
            converted = _convert_with_pil(path)
            if converted is not None:
                _, shape = _try_picture(document, converted)
    if shape is None:
        _add_placeholder(document, f"[图片：{display_name}]")
        return
    if shape.height > IMAGE_MAX_HEIGHT:
        ratio = (shape.width / float(shape.height)) if shape.height else 1.0
        new_height = int(IMAGE_MAX_HEIGHT)
        shape.height = new_height
        shape.width = int(round(new_height * ratio))


def _add_sticky(document, block: dict) -> None:
    fill, border, title_color = NOTE_PALETTE.get(
        str(block.get("color") or "amber"), NOTE_PALETTE["amber"]
    )
    paragraph = document.add_paragraph(style="Zhaoxi Quote")
    paragraph.paragraph_format.keep_together = True
    _set_paragraph_box(
        paragraph,
        fill=fill,
        border_edge="left",
        border_color=border,
        border_size=24,
        border_space=10,
    )
    title = block.get("title") or ""
    content = block.get("content") or ""
    wrote = False
    if title:
        title_run = paragraph.add_run(title)
        _format_run_font(title_run, size=10.5, bold=True, color=title_color)
        wrote = True
    if content:
        if wrote:
            paragraph.add_run().add_break()
        for index, line in enumerate(content.split("\n")):
            if index > 0:
                paragraph.add_run().add_break()
            if line:
                run = paragraph.add_run(line)
                _format_run_font(run, size=10.5, color=INK)
        wrote = True
    if not wrote:
        run = paragraph.add_run("[便签]")
        _format_run_font(run, size=10.5, color=MUTED)


def _add_quote_runs(document, runs: list[tuple[str, frozenset]]) -> None:
    paragraph = document.add_paragraph(style="Zhaoxi Quote")
    paragraph.paragraph_format.keep_together = True
    _set_paragraph_box(
        paragraph,
        fill=QUOTE_FILL,
        border_edge="left",
        border_color=QUOTE_BORDER,
        border_size=24,
        border_space=10,
    )
    _write_runs(paragraph, runs)


def _add_divider(document) -> None:
    paragraph = document.add_paragraph(style="Zhaoxi Body")
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(10)
    _set_paragraph_box(
        paragraph,
        border_edge="bottom",
        border_color=HAIRLINE,
        border_size=4,
        border_space=1,
    )


def _resolve_audio_manifest_entry(audio_manifest, day: dt.date | None, stored: str) -> str:
    """在 ``audio_manifest`` 中查找 ``(iso_date, stored_name)`` 对应的 ZIP 内相对路径。"""

    if not audio_manifest or day is None or not stored or not isinstance(audio_manifest, Mapping):
        return ""
    try:
        value = audio_manifest.get((day.isoformat(), stored))
    except TypeError:
        return ""
    if isinstance(value, str) and value.strip():
        return value.strip()
    return ""


def _placeholder_text(block: dict, day: dt.date | None, audio_manifest) -> str:
    text = block.get("text") or ""
    audio = block.get("audio")
    if not isinstance(audio, dict):
        return text
    attached = _resolve_audio_manifest_entry(
        audio_manifest, day, str(audio.get("stored") or "")
    )
    if not attached:
        return text
    name = str(audio.get("name") or "").strip() or "语音"
    return f"[语音：{name} · 附件：{attached}]"


def _write_blocks(
    document,
    store,
    blocks: list[dict],
    *,
    day: dt.date | None = None,
    audio_manifest=None,
) -> None:
    for block in blocks:
        kind = block.get("type")
        if kind == "paragraph":
            runs = block.get("runs") or []
            if block.get("quote"):
                _add_quote_runs(document, runs)
                continue
            if block.get("pre"):
                paragraph = document.add_paragraph(style="Zhaoxi Code")
                paragraph.paragraph_format.keep_together = True
                _set_paragraph_box(
                    paragraph,
                    fill="F7F2EC",
                    border_edge="left",
                    border_color="E3D5C8",
                    border_size=12,
                    border_space=8,
                )
                _write_runs(paragraph, runs)
                continue
            if block.get("heading"):
                paragraph = document.add_paragraph(style="Zhaoxi Subheading")
                _write_runs(paragraph, runs)
                continue
            if "list_depth" in block:
                paragraph = document.add_paragraph(style="Zhaoxi List")
                depth = int(block.get("list_depth") or 0)
                paragraph.paragraph_format.left_indent = Cm(0.75 * (depth + 1))
                paragraph.paragraph_format.first_line_indent = Cm(-0.45)
                _write_runs(paragraph, runs)
                continue
            paragraph = document.add_paragraph(style="Zhaoxi Body")
            if not runs:
                paragraph.paragraph_format.space_after = Pt(2)
                continue
            _write_runs(paragraph, runs)
        elif kind == "image":
            _add_image_block(document, store, block)
        elif kind == "placeholder":
            _add_placeholder(document, _placeholder_text(block, day, audio_manifest))
        elif kind == "sticky":
            _add_sticky(document, block)
        elif kind == "divider":
            _add_divider(document)


# ===========================================================================
# 6. 公开入口
# ===========================================================================
def _render_document(
    store,
    entries: list[tuple[dt.date, dict]],
    *,
    exported_at: dt.datetime,
    audio_manifest=None,
    range_active: bool = False,
) -> bytes:
    document = Document()
    _configure_section(document)
    _setup_styles(document)
    _setup_footer(document)
    _set_core_properties(document, exported_at)

    _render_cover(document, entries, exported_at, range_active=range_active)
    if entries:
        for index, (day, entry) in enumerate(entries):
            _render_diary(
                document,
                store,
                day,
                entry,
                first=(index == 0),
                audio_manifest=audio_manifest,
            )
    else:
        _render_empty_state(document, range_active=range_active)

    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def build_diary_docx(store, start_date=None, end_date=None, audio_manifest=None) -> bytes:
    """把 ``store.data["diaries"]`` 中选定日期范围内的日记按日期升序导出为 Word 字节。

    ``start_date`` / ``end_date`` 接受 ``None``、``""``、``datetime.date`` 或
    ``YYYY-MM-DD`` 字符串；闭区间筛选，留空表示该端不限；非法日期或倒序范围抛出
    ``ValueError``。``audio_manifest`` 为 ``{(iso_date, stored_name): zip 内相对路径}``，
    命中时语音占位会附带该路径；不传时保持旧的 ``[语音：文件名]`` 占位文本。
    """

    start, end = _parse_date_range(start_date, end_date)
    range_active = start is not None or end is not None
    entries = _collect_entries(store, start, end)
    return _render_document(
        store,
        entries,
        exported_at=dt.datetime.now(),
        audio_manifest=audio_manifest,
        range_active=range_active,
    )


# ---------------------------------------------------------------------------
# 6.1 音频附件打包（文件名清洗 / 去重 / 说明文件 / ZIP）
# ---------------------------------------------------------------------------
def _split_safe_name(name: str) -> tuple[str, str]:
    """把任意文件名清洗为安全的 ``(stem, ext)``；去除目录、非法字符与保留设备名。"""

    text = str(name or "").replace("\\", "/").rsplit("/", 1)[-1]
    text = _ILLEGAL_FILENAME_RE.sub("_", text)
    text = re.sub(r"\s+", "_", text)
    text = text.strip().strip(".").strip()
    if not text:
        return "", ""
    stem, ext = text, ""
    if "." in text:
        head, tail = text.rsplit(".", 1)
        if head and tail:
            stem, ext = head, "." + tail
    stem = stem.strip(" .")
    ext = ext.rstrip(" .")
    if len(ext) > 16:
        ext = ""
    if stem.lower() in _WINDOWS_RESERVED_NAMES:
        stem = "_" + stem
    if len(stem) > 60:
        stem = stem[:60].rstrip(" .")
    if not stem:
        return "", ""
    return stem, ext


def _audio_package_parts(display_name: str, stored_name: str) -> tuple[str, str]:
    """生成可读的包内音频文件主体名与扩展名，优先保留原显示名与原始扩展名。"""

    display_text = str(display_name or "").strip()
    display_stem, display_ext = _split_safe_name(display_text)
    stored_stem, stored_ext = _split_safe_name(stored_name)
    generic = display_text in ("", "语音")
    if display_stem and not generic:
        stem, ext = display_stem, display_ext or stored_ext
    else:
        stem, ext = stored_stem or display_stem, stored_ext or display_ext
    if not stem:
        stem = "语音"
    if not ext:
        ext = stored_ext or display_ext
    return stem, ext


def _unique_audio_name(date_iso: str, display_name: str, stored_name: str, used: set[str]) -> str:
    stem, ext = _audio_package_parts(display_name, stored_name)
    base = f"{date_iso}_{stem}"
    candidate = f"{base}{ext}"
    index = 2
    while candidate.lower() in used:
        candidate = f"{base}_{index}{ext}"
        index += 1
    used.add(candidate.lower())
    return candidate


def _collect_audio_assets(
    store, entries: list[tuple[dt.date, dict]]
) -> tuple[list[dict], dict[tuple[str, str], str], list[dict]]:
    """扫描正文音频引用并读取本地字节；调用方需已持有 ``store.lock``（只读、不写盘）。"""

    audio_files: list[dict] = []
    manifest: dict[tuple[str, str], str] = {}
    missing: list[dict] = []
    seen_refs: set[tuple[str, str]] = set()
    seen_missing: set[tuple[str, str]] = set()
    used_names: set[str] = set()

    for day, entry in entries:
        day_iso = day.isoformat()
        for block in _entry_html_blocks(entry):
            if block.get("type") != "placeholder":
                continue
            audio = block.get("audio")
            if not isinstance(audio, dict):
                continue
            name = str(audio.get("name") or "").strip() or "语音"
            src = str(audio.get("src") or "")
            stored = str(audio.get("stored") or "")

            if not stored:
                # 外链、data URI、非法路径或没有 src：不读取、不打包，仅记录缺失
                miss_key = (day_iso, "src:" + (src or name))
                if miss_key not in seen_missing:
                    seen_missing.add(miss_key)
                    missing.append({"date": day_iso, "name": name})
                continue

            ref_key = (day_iso, stored)
            if ref_key in seen_refs:
                # 同一篇日记里多次引用同一份音频只打包一次
                continue
            seen_refs.add(ref_key)

            path, resolved = _resolve_attachment(store, src)
            raw: bytes | None = None
            if path is not None:
                try:
                    raw = Path(path).read_bytes()
                except OSError:
                    raw = None
            if raw is None:
                if ref_key not in seen_missing:
                    seen_missing.add(ref_key)
                    missing.append({"date": day_iso, "name": name})
                continue

            entry_name = _unique_audio_name(day_iso, name, stored, used_names)
            arc_path = f"{AUDIO_FOLDER}/{entry_name}"
            audio_files.append(
                {
                    "date": day_iso,
                    "name": name,
                    "path": arc_path,
                    "stored": resolved or stored,
                    "bytes": raw,
                }
            )
            manifest[(day_iso, resolved or stored)] = arc_path

    return audio_files, manifest, missing


def _describe_export_range(start: dt.date | None, end: dt.date | None) -> str:
    if start is not None and end is not None:
        return f"{start.isoformat()} 至 {end.isoformat()}（含首尾）"
    if start is not None:
        return f"{start.isoformat()} 起（不设结束日期）"
    if end is not None:
        return f"截至 {end.isoformat()}（不设开始日期）"
    return "全部日期（不设日期范围）"


def _build_export_readme(
    entries: list[tuple[dt.date, dict]],
    start: dt.date | None,
    end: dt.date | None,
    docx_name: str,
    audio_files: list[dict],
    missing: list[dict],
    exported_at: dt.datetime,
) -> str:
    lines = [
        "朝夕日记 · 导出说明",
        "=" * 24,
        "",
        f"导出时间：{exported_at.strftime('%Y-%m-%d %H:%M')}",
        f"导出日期范围：{_describe_export_range(start, end)}",
        f"日记篇数：{len(entries)} 篇",
    ]
    if entries:
        lines.append(
            f"实际记录日期：{entries[0][0].isoformat()} 至 {entries[-1][0].isoformat()}"
        )
    lines.append(f"Word 文档：{docx_name}")
    lines.extend(["", "【音频附件】"])
    if audio_files:
        lines.append(f"共 {len(audio_files)} 个音频文件：")
        for index, item in enumerate(audio_files, 1):
            lines.append(f"{index}. 日期：{item['date']}")
            lines.append(f"   原始文件名：{item['name']}")
            lines.append(f"   包内路径：{item['path']}")
    else:
        lines.append("（无）")
    lines.extend(["", "【缺失提示】"])
    if missing:
        lines.append("以下语音在日记正文中被引用，但本机找不到可打包的附件，Word 中仅保留语音占位文字：")
        for index, item in enumerate(missing, 1):
            lines.append(f"{index}. 日期：{item['date']}；文件名：{item['name']}")
    else:
        lines.append("无。所选日记中引用的语音均已打包。")
    lines.append("")
    return "\n".join(lines)


def _build_zip_bytes(
    docx_name: str,
    docx_bytes: bytes,
    audio_files: list[dict],
    readme_text: str,
) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(docx_name, docx_bytes)
        for item in audio_files:
            archive.writestr(item["path"], item["bytes"])
        archive.writestr(README_FILENAME, readme_text.encode("utf-8"))
    return buffer.getvalue()


def build_export_bundle(store, start_date=None, end_date=None, package_audio=True) -> dict:
    """在 ``store.lock`` 下做一致性只读快照，在内存中生成导出包。

    - 当 ``package_audio`` 为真且所选日记正文里至少有一个通过 ``_resolve_attachment``
      校验的本地音频时，返回携带 ``朝夕日记_YYYY-MM-DD.docx``、``音频附件/`` 与
      ``导出说明.txt`` 的 ZIP；否则返回纯 ``.docx``。
    - 不修改 ``store``、不写任何临时或业务文件、不联网。
    """

    start, end = _parse_date_range(start_date, end_date)
    range_active = start is not None or end is not None
    with _lock_guard(store):
        diaries = _copy_diaries(store)
        entries = _entries_from_diaries(diaries, start, end)
        if package_audio:
            audio_files, audio_manifest, missing = _collect_audio_assets(store, entries)
        else:
            audio_files, audio_manifest, missing = [], {}, []

    exported_at = dt.datetime.now()
    docx_name = export_filename(exported_at, extension="docx")
    docx_bytes = _render_document(
        store,
        entries,
        exported_at=exported_at,
        audio_manifest=audio_manifest,
        range_active=range_active,
    )

    public_audio = [
        {"date": item["date"], "name": item["name"], "path": item["path"]}
        for item in audio_files
    ]
    result = {
        "ok": True,
        "data": docx_bytes,
        "kind": "docx",
        "filename": docx_name,
        "diaryCount": len(entries),
        "firstDate": entries[0][0].isoformat() if entries else None,
        "lastDate": entries[-1][0].isoformat() if entries else None,
        "audioFiles": [],
        "missingAudio": missing,
    }

    if audio_files:
        zip_name = export_filename(exported_at, extension="zip")
        readme = _build_export_readme(
            entries, start, end, docx_name, audio_files, missing, exported_at
        )
        result["data"] = _build_zip_bytes(docx_name, docx_bytes, audio_files, readme)
        result["kind"] = "zip"
        result["filename"] = zip_name
        result["audioFiles"] = public_audio
    return result

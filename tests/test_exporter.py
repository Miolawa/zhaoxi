# -*- coding: utf-8 -*-
"""backend.exporter 的单元测试。

全部在临时目录中构造 Store，不读取、不写入真实用户数据。
"""

from __future__ import annotations

import copy
import datetime as dt
import html
import re
import sys
import zipfile
from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
for _entry in (str(ROOT), str(ROOT / "vendor")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from backend.exporter import build_diary_docx, build_export_bundle, export_filename  # noqa: E402
from backend.store import Store, count_text  # noqa: E402

EMPTY_HINT = "这一页没有留下文字，只有一段安静的空白。"


# ---------------------------------------------------------------------------
# 测试夹具：三篇不同日期、不同天气 / 心情的日记
# ---------------------------------------------------------------------------
def _new_store(tmp_path: Path, name: str = "data") -> Store:
    return Store(config_dir=tmp_path / f"{name}-config", data_dir=tmp_path / name)


def _tree_snapshot(root: Path) -> dict:
    snapshot = {}
    for item in sorted(root.rglob("*")):
        rel = item.relative_to(root).as_posix()
        if item.is_file():
            stat = item.stat()
            snapshot[rel] = ("file", stat.st_size, stat.st_mtime_ns)
        elif item.is_dir():
            snapshot[rel] = ("dir",)
    return snapshot


def _rich_html() -> str:
    """最早一篇（2024-03-05）：多段、行内格式、未知标签、列表、引用、代码块。"""
    return (
        "<div>第一段：春天的雨落在窗台上，Hello World！</div>"
        "<div>第二段有数字 12345、标点符号，以及 English words。</div>"
        "<div><br></div>"
        "<div><b>加粗</b>、<strong>强调</strong>、<i>斜体</i>、<em>斜体强调</em>、"
        "<u>下划线</u>、<s>删除线</s><br>换行后的第二行&nbsp;带空格</div>"
        "<div><custom-tag>未知标签里的文字</custom-tag>与<span>普通包裹</span></div>"
        '<div><script>alert("危险脚本")</script>可见文字</div>'
        "<ul><li>清单一：带饭</li><li>清单二：散步</li></ul>"
        "<blockquote>引用：慢慢来，比较快。</blockquote>"
        "<pre>line one\n  line two</pre>"
    )


def _embed_html() -> str:
    """中间一篇（2024-06-10）：真实图片 embed + 缺图 + 语音 + 文件 + 多行便签。"""
    return (
        "<div>端午安康，愿家人平安。</div>"
        '<div class="embed diary-image" contenteditable="false">'
        '<img src="/attachments/att_tiny.png" alt="一只小图"></div>'
        "<div>照片后面还有一句话。</div>"
        '<div class="embed diary-image"><img src="/attachments/missing_photo.png" alt="遗失的照片"></div>'
        '<div class="embed diary-audio" data-name="晚安语音.wav">'
        '<span class="audio-badge"><svg viewBox="0 0 16 16"><path d="M0 0"></path></svg></span>'
        '<span class="audio-main"><span class="audio-name">晚安语音.wav</span>'
        '<audio controls preload="metadata" src="/attachments/att_voice.wav"></audio></span>'
        '<button type="button" class="embed-remove">移除</button></div>'
        '<div class="embed diary-file" data-stored="att_notes.txt" data-name="读书笔记.txt" data-size="2048">'
        '<span class="file-badge">TXT</span><span class="file-main">'
        '<span class="file-name">读书笔记.txt</span><span class="file-meta">2.0 KB</span></span>'
        '<button type="button" class="file-open">打开</button></div>'
        '<div class="embed sticky-embed note-color-amber">'
        '<span class="sticky-title">今日便签</span>'
        '<span class="sticky-content">第一行便签内容\n第二行便签内容\n\n第四行便签内容</span></div>'
    )


def _broken_html() -> str:
    """最晚一篇（2024-10-01）：未闭合 / 未知标签、外链图片、损坏图片、另一色便签。"""
    return (
        "<div>国庆节的早晨，窗外很安静。</div>"
        "<div>未闭合的<b>粗体文字"
        '<div>下一段未知标签<unknown-tag data-x="1">未知标签里的文字</unknown-tag>仍在继续</div>'
        '<div class="embed diary-image"><img src="https://example.com/remote.png" alt="远程图片"></div>'
        '<div class="embed sticky-embed note-color-mint">'
        '<span class="sticky-content">薄荷色便签只有一行</span></div>'
        '<div class="embed diary-image"><img src="/attachments/broken.png" alt="坏掉的图片"></div>'
        "<div>&nbsp;开头带空格&nbsp;&nbsp;与多个空格<br/>换行之后</div>"
    )


@pytest.fixture()
def sample(tmp_path):
    store = _new_store(tmp_path)
    # 真实可读的 1x1 PNG 附件
    Image.new("RGB", (1, 1), (184, 92, 56)).save(store.attachments_dir / "att_tiny.png", format="PNG")
    # 损坏的图片附件：导出时不得崩溃，应降级为占位文字
    (store.attachments_dir / "broken.png").write_bytes(b"this is not a valid png")

    text_b = "第一段：春天的雨落在窗台上，Hello World！\n第二段有数字 12345、标点符号，以及 English words。"
    text_a = "端午安康，愿家人平安。照片后面还有一句话。"
    text_c = "国庆节的早晨，窗外很安静。"

    # 故意乱序保存：先中间、再最晚、最后最早
    store.save_diary(
        "2024-06-10",
        {"contentHtml": _embed_html(), "contentText": text_a, "weather": "light-rain", "mood": 42},
    )
    store.data["diaries"]["2024-06-10"]["updatedAt"] = "2024-06-10T21:07:45"
    store.save_diary(
        "2024-10-01",
        {"contentHtml": _broken_html(), "contentText": text_c, "weather": "snow", "mood": 88},
    )
    store.data["diaries"]["2024-10-01"]["updatedAt"] = "2024-10-02T09:30:59"
    store.save_diary(
        "2024-03-05",
        {"contentHtml": _rich_html(), "contentText": text_b, "weather": "sunny", "mood": 86},
    )
    store.data["diaries"]["2024-03-05"]["updatedAt"] = "2024-03-05T08:15:42"

    expected = {
        "text_b": text_b,
        "text_a": text_a,
        "text_c": text_c,
        "words_b": count_text(text_b),
        "words_a": count_text(text_a),
        "words_c": count_text(text_c),
    }
    return store, expected


def _build(store) -> tuple[bytes, Document, str]:
    data = build_diary_docx(store)
    document = Document(BytesIO(data))
    full_text = "\n".join(p.text for p in document.paragraphs)
    return data, document, full_text


def _find_run(document: Document, token: str):
    for paragraph in document.paragraphs:
        for run in paragraph.runs:
            if token in run.text:
                return run
    raise AssertionError(f"没有找到包含 {token!r} 的 run")


def _find_paragraph(document: Document, token: str, style: str | None = None):
    for paragraph in document.paragraphs:
        if token in paragraph.text and (style is None or paragraph.style.name == style):
            return paragraph
    raise AssertionError(f"没有找到包含 {token!r} 的段落（样式 {style}）")


# ---------------------------------------------------------------------------
# 文件名与文档容器
# ---------------------------------------------------------------------------
def test_export_filename_with_date_datetime_and_default():
    assert export_filename(dt.date(2026, 12, 23)) == "朝夕日记_2026-12-23.docx"
    assert export_filename(dt.datetime(2025, 1, 2, 3, 4, 5)) == "朝夕日记_2025-01-02.docx"
    default_name = export_filename()
    today = dt.date.today().isoformat()
    assert default_name == f"朝夕日记_{today}.docx"
    assert default_name.endswith(".docx")


def test_docx_container_is_valid_zip_and_document(sample):
    store, _ = sample
    data = build_diary_docx(store)
    assert isinstance(data, bytes)
    assert data.startswith(b"PK")
    assert len(data) > 10_000
    with zipfile.ZipFile(BytesIO(data)) as archive:
        assert archive.testzip() is None
        names = set(archive.namelist())
        assert "word/document.xml" in names
        assert "[Content_Types].xml" in names
        assert any(name.startswith("word/media/") for name in names)
        assert any(name.startswith("word/footer") for name in names)
        document_xml = archive.read("word/document.xml").decode("utf-8")
        assert "PAGE" not in document_xml  # 页码域位于页脚，而不是正文
    document = Document(BytesIO(data))
    assert len(document.paragraphs) > 10


def test_page_size_margins_and_footer(sample):
    store, _ = sample
    _, document, _ = _build(store)
    section = document.sections[0]
    # A4 210mm x 297mm
    assert abs(section.page_width - Cm(21.0)) <= Cm(0.05)
    assert abs(section.page_height - Cm(29.7)) <= Cm(0.05)
    # 合理页边距
    assert abs(section.top_margin - Cm(2.4)) <= Cm(0.05)
    assert abs(section.bottom_margin - Cm(2.4)) <= Cm(0.05)
    assert abs(section.left_margin - Cm(2.4)) <= Cm(0.05)
    assert abs(section.right_margin - Cm(2.4)) <= Cm(0.05)
    # 封面不显示页脚，正文页脚含品牌文字与 PAGE 域
    assert section.different_first_page_header_footer is True
    footer = section.footer
    footer_text = "\n".join(p.text for p in footer.paragraphs)
    assert "朝夕 · 只保存在本机的日记" in footer_text
    footer_xml = "".join(p._p.xml for p in footer.paragraphs)
    assert "PAGE" in footer_xml
    assert "fldChar" in footer_xml


# ---------------------------------------------------------------------------
# 封面
# ---------------------------------------------------------------------------
def test_cover_has_brand_title_subtitle_range_and_export_time(sample):
    store, _ = sample
    exported_at = dt.datetime.now()
    _, document, full_text = _build(store)
    assert "朝夕" in full_text
    assert "日记合集" in full_text
    assert "愿每一个认真生活的日子，都被温柔地记住。" in full_text
    assert "2024年3月5日 — 2024年10月1日 · 共 3 篇" in full_text
    assert re.search(r"导出时间：\d{4}-\d{2}-\d{2} \d{2}:\d{2}", full_text)
    stamp = re.search(r"导出时间：(\d{4}-\d{2}-\d{2} \d{2}:\d{2})", full_text).group(1)
    parsed = dt.datetime.strptime(stamp, "%Y-%m-%d %H:%M")
    assert abs((parsed - exported_at.replace(second=0, microsecond=0)).total_seconds()) <= 120
    # 封面段落排在最前面：品牌、标题、副标题
    assert document.paragraphs[0].text == "朝夕"
    assert document.paragraphs[1].text == "日记合集"
    assert document.paragraphs[2].text == "愿每一个认真生活的日子，都被温柔地记住。"
    # 封面之后分页：第一篇日记标题带 pageBreakBefore
    headings = [p for p in document.paragraphs if p.style.name == "Heading 1"]
    assert headings[0].paragraph_format.page_break_before is True
    assert all(h.paragraph_format.page_break_before is not True for h in headings[1:])


# ---------------------------------------------------------------------------
# 排序、日期标题、元信息
# ---------------------------------------------------------------------------
def test_entries_sorted_ascending_with_weekday_and_festival(sample):
    store, _ = sample
    _, document, full_text = _build(store)
    headings = [p for p in document.paragraphs if p.style.name == "Heading 1"]
    assert [p.text for p in headings] == [
        "2024年3月5日 · 星期二",
        "2024年6月10日 · 星期一 · 端午节",
        "2024年10月1日 · 星期二 · 国庆节",
    ]
    # 标题不与正文分离：keep_with_next 生效，且标题与元信息相邻
    paragraphs = document.paragraphs
    heading_indices = [i for i, p in enumerate(paragraphs) if p.style.name == "Heading 1"]
    assert len(heading_indices) == 3
    for idx in heading_indices:
        assert paragraphs[idx].paragraph_format.keep_with_next is True
        meta = paragraphs[idx + 1]
        assert meta.style.name == "Zhaoxi Meta"
        assert meta.paragraph_format.keep_with_next is True
    # 全文中的出现顺序与日期升序一致
    positions = [full_text.index(p.text) for p in headings]
    assert positions == sorted(positions)
    assert paragraphs[heading_indices[0]].text.startswith("2024年3月5日")
    assert paragraphs[heading_indices[0]].style.name == "Heading 1"


def test_meta_line_weather_mood_wordcount_and_edited_time(sample):
    store, expected = sample
    _, document, full_text = _build(store)
    metas = [p.text for p in document.paragraphs if p.style.name == "Zhaoxi Meta"]
    assert len(metas) == 3

    assert "天气：晴" in metas[0]
    assert "心情：愉快（86）" in metas[0]
    assert f"字数：{expected['words_b']} 字" in metas[0]
    assert "最后编辑：2024-03-05 08:15" in metas[0]
    # 精确到分钟：秒数不应出现
    assert "08:15:42" not in full_text

    assert "天气：小雨" in metas[1]
    assert "心情：微涩（42）" in metas[1]
    assert f"字数：{expected['words_a']} 字" in metas[1]
    assert "最后编辑：2024-06-10 21:07" in metas[1]

    assert "天气：雪" in metas[2]
    assert "心情：开心（88）" in metas[2]
    assert f"字数：{expected['words_c']} 字" in metas[2]
    assert "最后编辑：2024-10-02 09:30" in metas[2]


# ---------------------------------------------------------------------------
# 正文 HTML 与行内格式
# ---------------------------------------------------------------------------
def test_body_text_formatting_and_unknown_tags(sample):
    store, _ = sample
    _, document, full_text = _build(store)
    # 中文、英文、数字、标点、多段
    assert "第一段：春天的雨落在窗台上，Hello World！" in full_text
    assert "第二段有数字 12345、标点符号，以及 English words。" in full_text
    assert "端午安康，愿家人平安。" in full_text
    assert "照片后面还有一句话。" in full_text
    assert "国庆节的早晨，窗外很安静。" in full_text
    # &nbsp; / <br> 的可见结果
    assert "换行后的第二行 带空格" in full_text
    assert "开头带空格 与多个空格" in full_text
    assert "换行之后" in full_text
    # 未知标签递归取文字；script 被忽略
    assert "未知标签里的文字" in full_text
    assert "普通包裹" in full_text
    assert "可见文字" in full_text
    assert "危险脚本" not in full_text
    assert "alert(" not in full_text
    # 未闭合 HTML 的内容都被保留
    assert "未闭合的粗体文字" in full_text
    assert "下一段未知标签未知标签里的文字仍在继续" in full_text

    # 行内格式
    bold = _find_run(document, "加粗")
    assert bold.bold is True
    assert bold.font.color.rgb == RGBColor(0xB8, 0x5C, 0x38)
    strong = _find_run(document, "强调")
    assert strong.bold is True
    italic = _find_run(document, "斜体")
    assert italic.italic is True
    em = _find_run(document, "斜体强调")
    assert em.italic is True
    underline = _find_run(document, "下划线")
    assert underline.font.underline is True
    strike = _find_run(document, "删除线")
    assert strike.font.strike is True

    # <br> 在同一个 Word 段落内表现为换行
    wrap_para = _find_paragraph(document, "换行后的第二行 带空格")
    assert "换行后的第二行 带空格" in wrap_para.text
    assert "\n" in wrap_para.text

    # 列表、引用、代码块
    list_texts = [p.text for p in document.paragraphs if p.style.name == "Zhaoxi List"]
    assert "• 清单一：带饭" in list_texts
    assert "• 清单二：散步" in list_texts
    quote = _find_paragraph(document, "引用：慢慢来，比较快。", style="Zhaoxi Quote")
    assert quote._p.pPr.find(qn("w:shd")).get(qn("w:fill")) == "F8F4EF"
    assert quote._p.pPr.find(qn("w:pBdr")).find(qn("w:left")) is not None
    code = _find_paragraph(document, "line one", style="Zhaoxi Code")
    assert "line two" in code.text
    assert "\n  line two" in code.text
    code_run = _find_run(document, "line one")
    assert code_run.font.name == "Consolas"
    assert code_run._element.rPr.rFonts.get(qn("w:ascii")) == "Consolas"


# ---------------------------------------------------------------------------
# 图片 / 语音 / 文件 / 便签嵌入
# ---------------------------------------------------------------------------
def test_images_embeds_and_placeholders(sample):
    store, _ = sample
    _, document, full_text = _build(store)
    # 真实存在的 1x1 PNG 被嵌入，宽度约 13cm 且保持 1:1 比例
    assert len(document.inline_shapes) == 1
    shape = document.inline_shapes[0]
    assert abs(shape.width - Cm(13.0)) <= Cm(0.1)
    assert abs(shape.width - shape.height) <= Cm(0.05)

    # 成功嵌入的图片不再出现占位文字
    assert "[图片：att_tiny.png]" not in full_text
    # 缺失 / 损坏 / 外链图片一律降级为占位文字，且不联网
    assert "[图片：missing_photo.png]" in full_text
    assert "[图片：broken.png]" in full_text
    assert "[图片：remote.png]" in full_text
    # 音频与文件占位
    assert "[语音：晚安语音.wav]" in full_text
    assert "[文件：读书笔记.txt]" in full_text
    # 嵌入控件上的按钮文字 / SVG 图标不应泄漏进正文
    assert "移除" not in full_text
    assert "打开" not in full_text
    # 图片独立成段、居中、keep_together
    image_paras = [p for p in document.paragraphs if p._p.xpath(".//w:drawing")]
    assert len(image_paras) == 1
    assert image_paras[0].alignment == 1  # WD_ALIGN_PARAGRAPH.CENTER
    assert image_paras[0].paragraph_format.keep_together is True


def test_sticky_blocks_keep_shading_border_text_and_line_breaks(sample):
    store, _ = sample
    _, document, full_text = _build(store)
    sticky = _find_paragraph(document, "今日便签", style="Zhaoxi Quote")
    assert sticky.text == (
        "今日便签\n第一行便签内容\n第二行便签内容\n\n第四行便签内容"
    )
    pPr = sticky._p.pPr
    shd = pPr.find(qn("w:shd"))
    assert shd is not None and shd.get(qn("w:fill")) == "FDF3DF"
    left = pPr.find(qn("w:pBdr")).find(qn("w:left"))
    assert left is not None
    assert left.get(qn("w:color")) == "D9A441"
    assert left.get(qn("w:sz")) == "24"

    mint = _find_paragraph(document, "薄荷色便签只有一行", style="Zhaoxi Quote")
    assert mint.text == "薄荷色便签只有一行"
    mint_pPr = mint._p.pPr
    assert mint_pPr.find(qn("w:shd")).get(qn("w:fill")) == "E9F5EE"
    assert mint_pPr.find(qn("w:pBdr")).find(qn("w:left")).get(qn("w:color")) == "6BA88A"

    # 三个引用块：一个 blockquote + 两个便签
    quote_paras = [p for p in document.paragraphs if p.style.name == "Zhaoxi Quote"]
    assert len(quote_paras) == 3
    for paragraph in quote_paras:
        assert paragraph.paragraph_format.keep_together is True
    assert "第一行便签内容" in full_text and "第四行便签内容" in full_text


# ---------------------------------------------------------------------------
# 空正文、空 store、非破坏性
# ---------------------------------------------------------------------------
def test_empty_body_hint_and_plain_text_fallback(tmp_path):
    store = _new_store(tmp_path, "edge")
    # 直接注入内存数据，覆盖空正文 / 仅 <br> / 缺字段等边界（无需落盘）
    store.data["diaries"]["2024-07-07"] = {
        "date": "2024-07-07",
        "contentHtml": "",
        "contentText": "",
        "wordCount": 0,
        "weather": "wind",
        "mood": 55,
        "updatedAt": "2024-07-07T12:00:10",
    }
    store.data["diaries"]["2024-07-08"] = {
        "date": "2024-07-08",
        "contentHtml": "<div><br></div>",
        "contentText": "纯文本回退\n第二行纯文本",
        "wordCount": 12,
        "weather": "fog",
        "mood": 12,
        "updatedAt": "2024-07-08T06:05:00",
    }
    _, document, full_text = _build(store)
    assert EMPTY_HINT in full_text
    assert full_text.count(EMPTY_HINT) == 1
    assert "天气：风" in full_text
    assert "心情：一般（55）" in full_text
    assert "字数：0 字" in full_text
    assert "最后编辑：2024-07-07 12:00" in full_text
    # HTML 没有可见内容时退回 contentText（保留两行）
    assert "纯文本回退" in full_text
    assert "第二行纯文本" in full_text
    assert "天气：雾" in full_text
    assert "心情：难过（12）" in full_text
    headings = [p.text for p in document.paragraphs if p.style.name == "Heading 1"]
    assert headings[0].startswith("2024年7月7日 · 星期日")
    assert headings[1].startswith("2024年7月8日 · 星期一")
    assert len(document.inline_shapes) == 0
    # 空正文提示段落使用弱化样式
    hint_para = _find_paragraph(document, EMPTY_HINT)
    assert hint_para.style.name == "Zhaoxi Empty Body"


def test_missing_metadata_falls_back_gracefully(tmp_path):
    store = _new_store(tmp_path, "sparse")
    store.data["diaries"]["2024-02-29"] = {
        "date": "2024-02-29",
        "contentHtml": "<p>只有正文和日期。</p>",
    }
    _, document, full_text = _build(store)
    headings = [p.text for p in document.paragraphs if p.style.name == "Heading 1"]
    assert headings == ["2024年2月29日 · 星期四"]
    assert "天气：未记录" in full_text
    assert "最后编辑：未记录" in full_text
    assert "心情：一般（50）" in full_text
    assert "字数：0 字" in full_text  # contentText / wordCount 都缺失时的安全默认值
    assert "只有正文和日期。" in full_text


def test_empty_store_still_builds_valid_docx(tmp_path):
    store = _new_store(tmp_path, "empty")
    before_data = copy.deepcopy(store.data)
    before_tree = _tree_snapshot(store.root)
    data = build_diary_docx(store)
    assert data.startswith(b"PK")
    with zipfile.ZipFile(BytesIO(data)) as archive:
        assert archive.testzip() is None
    document = Document(BytesIO(data))
    full_text = "\n".join(p.text for p in document.paragraphs)
    assert "朝夕" in full_text
    assert "日记合集" in full_text
    assert "共 0 篇" in full_text
    assert "还没有写下日记" in full_text
    assert re.search(r"导出时间：\d{4}-\d{2}-\d{2} \d{2}:\d{2}", full_text)
    assert len(document.inline_shapes) == 0
    assert not any(p.style.name == "Heading 1" for p in document.paragraphs)
    empty_title = _find_paragraph(document, "还没有写下日记")
    assert empty_title.paragraph_format.page_break_before is True
    # 页脚在空文档中同样存在
    footer_text = "\n".join(p.text for p in document.sections[0].footer.paragraphs)
    assert "朝夕 · 只保存在本机的日记" in footer_text
    assert "PAGE" in document.sections[0].footer.paragraphs[0]._p.xml
    # 不修改数据、不创建任何文件
    assert store.data == before_data
    assert _tree_snapshot(store.root) == before_tree


def test_build_does_not_modify_store_or_write_temp_files(sample):
    store, _ = sample
    data_file = store.root / "zhaoxi_data.json"
    before_data = copy.deepcopy(store.data)
    before_file = data_file.read_bytes()
    before_tree = _tree_snapshot(store.root)
    before_stat = data_file.stat()

    first = build_diary_docx(store)
    second = build_diary_docx(store)
    assert first.startswith(b"PK") and second.startswith(b"PK")

    assert store.data == before_data
    assert data_file.read_bytes() == before_file
    after_stat = data_file.stat()
    assert (after_stat.st_size, after_stat.st_mtime_ns) == (before_stat.st_size, before_stat.st_mtime_ns)
    assert _tree_snapshot(store.root) == before_tree
    # 快照中的附件仍保持原字节
    assert (store.attachments_dir / "broken.png").read_bytes() == b"this is not a valid png"
    assert (store.attachments_dir / "att_tiny.png").stat().st_size > 0


# ---------------------------------------------------------------------------
# 样式与字体
# ---------------------------------------------------------------------------
def test_theme_fonts_colors_spacing(sample):
    store, _ = sample
    data, document, full_text = _build(store)
    styles = document.styles

    normal = styles["Normal"]
    normal_rfonts = normal.element.rPr.rFonts
    assert normal_rfonts.get(qn("w:eastAsia")) == "微软雅黑"
    assert normal_rfonts.get(qn("w:ascii")) == "Microsoft YaHei"
    assert normal.font.size == Pt(10.5)
    assert normal.font.color.rgb == RGBColor(0x3A, 0x35, 0x32)
    assert normal.paragraph_format.line_spacing == 1.5

    heading = styles["Heading 1"]
    assert heading.font.bold is True
    assert heading.font.color.rgb == RGBColor(0xB8, 0x5C, 0x38)
    assert heading.paragraph_format.keep_with_next is True
    heading_rfonts = heading.element.rPr.rFonts
    assert heading_rfonts.get(qn("w:eastAsia")) == "微软雅黑"
    # 不能残留模板里的蓝色主题色 / 主题字体属性
    color_el = heading.element.rPr.find(qn("w:color"))
    assert color_el.get(qn("w:themeColor")) is None
    assert heading_rfonts.get(qn("w:asciiTheme")) is None
    assert heading_rfonts.get(qn("w:eastAsiaTheme")) is None

    body = styles["Zhaoxi Body"]
    assert body.font.color.rgb == RGBColor(0x3A, 0x35, 0x32)
    assert body.paragraph_format.line_spacing == 1.5
    assert body.paragraph_format.space_after == Pt(8)
    assert body.element.rPr.rFonts.get(qn("w:eastAsia")) == "微软雅黑"

    cover_title = styles["Zhaoxi Cover Title"]
    assert cover_title.font.size == Pt(40)
    assert cover_title.font.color.rgb == RGBColor(0xB8, 0x5C, 0x38)
    assert cover_title.font.bold is True

    # 标题 run 使用陶土色，正文段落样式为 Zhaoxi Body
    heading_para = next(p for p in document.paragraphs if p.style.name == "Heading 1")
    assert heading_para.runs[0].font.color.rgb == RGBColor(0xB8, 0x5C, 0x38)
    assert heading_para.runs[0].bold is True
    assert heading_para.runs[0]._element.rPr.rFonts.get(qn("w:eastAsia")) == "微软雅黑"
    body_paras = [p for p in document.paragraphs if p.style.name == "Zhaoxi Body"]
    assert any("第一段：春天的雨落在窗台上" in p.text for p in body_paras)

    with zipfile.ZipFile(BytesIO(data)) as archive:
        styles_xml = archive.read("word/styles.xml").decode("utf-8")
        document_xml = archive.read("word/document.xml").decode("utf-8")
    assert 'w:eastAsia="微软雅黑"' in styles_xml
    assert 'w:fill="FDF3DF"' in document_xml
    assert 'w:fill="F9F3DF"' not in document_xml  # 占位文字保持素净


# ---------------------------------------------------------------------------
# 仅嵌入内容、无文字正文的日记 / span 版本 embed
# ---------------------------------------------------------------------------
def test_embed_only_diary_and_span_style_image(tmp_path):
    store = _new_store(tmp_path, "embed_only")
    Image.new("RGB", (3, 2), (108, 159, 198)).save(store.attachments_dir / "att_only.png", format="PNG")
    html = (
        '<span class="embed diary-image" contenteditable="false">'
        '<img src="/attachments/att_only.png" alt="图片"></span>'
    )
    result = store.save_diary(
        "2024-08-08", {"contentHtml": html, "contentText": "", "weather": "partly", "mood": 71}
    )
    assert result["hasDiary"] is True
    store.data["diaries"]["2024-08-08"]["updatedAt"] = "2024-08-08T18:00:59"

    _, document, full_text = _build(store)
    assert len(document.inline_shapes) == 1
    shape = document.inline_shapes[0]
    # 3:2 图片按 13cm 宽等比缩放
    assert abs(shape.width - Cm(13.0)) <= Cm(0.1)
    assert abs(shape.width / shape.height - 1.5) <= 0.02
    assert "天气：多云" in full_text
    assert "心情：平静（71）" in full_text
    assert "字数：0 字" in full_text
    assert EMPTY_HINT not in full_text
    assert "[图片：att_only.png]" not in full_text


# ---------------------------------------------------------------------------
# v0.4：日期范围筛选、音频附件 ZIP 打包与旧调用兼容
# ---------------------------------------------------------------------------
def _audio_embed_html(display_name: str, stored: str, *, raw_src: str | None = None) -> str:
    """构造与前端 app.js 一致的语音 embed HTML（属性值做 HTML 转义）。"""

    name = html.escape(display_name, quote=True)
    src = raw_src if raw_src is not None else f"/attachments/{stored}"
    src_attr = html.escape(src, quote=True)
    return (
        f'<span class="embed diary-audio" contenteditable="false" data-name="{name}">'
        '<span class="audio-badge"><svg viewBox="0 0 16 16"><path d="M0 0"></path></svg></span>'
        f'<span class="audio-main"><span class="audio-name">{name}</span>'
        f'<audio controls preload="metadata" src="{src_attr}"></audio></span>'
        '<button type="button" class="embed-remove">移除</button></span>'
    )


def _headings(document: Document) -> list[str]:
    return [p.text for p in document.paragraphs if p.style.name == "Heading 1"]


def _paragraph_by_style(document: Document, style: str) -> list[str]:
    return [p.text for p in document.paragraphs if p.style.name == style]


def _build_audio_store(tmp_path: Path, name: str = "audio"):
    """构造含本地音频、同日重复引用、跨日同名音频、范围外音频与缺失音频的 store。"""

    store = _new_store(tmp_path, name)
    payloads = {
        "att_a.wav": b"RIFF\x00\x01voice-A-original-bytes\xff\xfe\x00",
        "att_b.mp3": b"ID3\x04\x00\x00night-B-mp3-bytes\xff\xfb\x90\x00",
        "att_c.wav": b"RIFF\x00\x02voice-C-for-22nd\xfe\xff\x00\x7f",
        "att_old.wav": b"OLD-AUDIO-outside-range-bytes",
    }
    for filename, raw in payloads.items():
        (store.attachments_dir / filename).write_bytes(raw)

    html_20 = "<div>范围外的日记。</div>" + _audio_embed_html("old.wav", "att_old.wav")
    html_21 = (
        "<div>二十一日的正文，录了两段声音。</div>"
        + _audio_embed_html("voice.wav", "att_a.wav")
        + "<div>中间文字。</div>"
        + _audio_embed_html("voice.wav", "att_a.wav")
        + _audio_embed_html("night.mp3", "att_b.mp3")
    )
    html_22 = (
        "<div>二十二日的正文。</div>"
        + _audio_embed_html("voice.wav", "att_c.wav")
        + _audio_embed_html("missing.wav", "att_gone.wav")
    )
    store.save_diary(
        "2025-12-20",
        {"contentHtml": html_20, "contentText": "范围外的日记。", "weather": "sunny", "mood": 80},
    )
    store.save_diary(
        "2025-12-21",
        {
            "contentHtml": html_21,
            "contentText": "二十一日的正文，录了两段声音。",
            "weather": "partly",
            "mood": 70,
        },
    )
    store.save_diary(
        "2025-12-22",
        {
            "contentHtml": html_22,
            "contentText": "二十二日的正文。",
            "weather": "wind",
            "mood": 60,
        },
    )
    store.save_diary(
        "2025-12-23",
        {
            "contentHtml": "<div>二十三日没有录音。</div>",
            "contentText": "二十三日没有录音。",
            "weather": "sunny",
            "mood": 75,
        },
    )
    return store, payloads


class _TrackingLock:
    """记录进入次数的 RLock 代理，用于验证导出时确实在 store.lock 下取快照。"""

    def __init__(self, inner):
        self.inner = inner
        self.enter_count = 0

    def __enter__(self):
        self.enter_count += 1
        return self.inner.__enter__()

    def __exit__(self, exc_type, exc, tb):
        return self.inner.__exit__(exc_type, exc, tb)


# ---------------------------------------------------------------------------
# 文件名扩展参数与校验
# ---------------------------------------------------------------------------
def test_export_filename_extensions_and_validation():
    assert export_filename(dt.date(2026, 12, 23)) == "朝夕日记_2026-12-23.docx"
    assert export_filename(dt.date(2026, 12, 23), extension="zip") == "朝夕日记_2026-12-23.zip"
    assert (
        export_filename(dt.datetime(2025, 1, 2, 3, 4, 5), extension=".ZIP")
        == "朝夕日记_2025-01-02.zip"
    )
    assert (
        export_filename(dt.date(2026, 12, 23), extension="..DOCX")
        == "朝夕日记_2026-12-23.docx"
    )
    # 传入范围不改变文件名格式，仍只含导出日期
    assert (
        export_filename(dt.date(2026, 12, 23), "2026-12-01", "2026-12-31", ".zip")
        == "朝夕日记_2026-12-23.zip"
    )
    assert (
        export_filename(dt.date(2026, 12, 23), extension="docx.")
        == "朝夕日记_2026-12-23.docx"
    )
    for bad_ext in ("pdf", "", ".", "tar.gz", "zipx", None, 123):
        with pytest.raises(ValueError):
            export_filename(dt.date(2026, 12, 23), extension=bad_ext)
    with pytest.raises(ValueError):
        export_filename(dt.date(2026, 12, 23), start_date="2026-12-31", end_date="2026-12-01")
    with pytest.raises(ValueError):
        export_filename(dt.date(2026, 12, 23), start_date="2026-02-30")


# ---------------------------------------------------------------------------
# 日期范围筛选与空范围
# ---------------------------------------------------------------------------
def test_docx_date_range_inclusive_and_one_sided(sample):
    store, _ = sample
    expected_all = [
        "2024年3月5日 · 星期二",
        "2024年6月10日 · 星期一 · 端午节",
        "2024年10月1日 · 星期二 · 国庆节",
    ]

    # 旧调用与空字符串 / 留空都表示不限
    for kwargs in (
        {},
        {"start_date": None, "end_date": None},
        {"start_date": "", "end_date": ""},
        {"start_date": "   ", "end_date": ""},
    ):
        data = build_diary_docx(store, **kwargs)
        assert data.startswith(b"PK")
        document = Document(BytesIO(data))
        assert _headings(document) == expected_all

    # 闭区间：首尾边界都包含，范围外日记不导出
    data = build_diary_docx(store, start_date="2024-06-10", end_date="2024-10-01")
    document = Document(BytesIO(data))
    full_text = "\n".join(p.text for p in document.paragraphs)
    assert _headings(document) == expected_all[1:]
    assert "2024年6月10日 — 2024年10月1日 · 共 2 篇" in full_text
    assert "春天的雨" not in full_text
    assert "2024年3月5日" not in full_text
    assert "[语音：晚安语音.wav]" in full_text  # 未传 manifest，占位保持原样

    # 支持 datetime.date 且同样含首尾
    data = build_diary_docx(store, start_date=dt.date(2024, 3, 5), end_date=dt.date(2024, 6, 10))
    document = Document(BytesIO(data))
    assert _headings(document) == expected_all[:2]
    assert "2024年3月5日 — 2024年6月10日 · 共 2 篇" in "\n".join(
        p.text for p in document.paragraphs
    )

    # 单日范围
    data = build_diary_docx(store, start_date="2024-06-10", end_date="2024-06-10")
    document = Document(BytesIO(data))
    assert _headings(document) == expected_all[1:2]
    assert "共 1 篇" in "\n".join(p.text for p in document.paragraphs)

    # 只填一端
    document = Document(BytesIO(build_diary_docx(store, start_date="2024-06-10")))
    assert _headings(document) == expected_all[1:]
    document = Document(BytesIO(build_diary_docx(store, end_date="2024-06-10")))
    assert _headings(document) == expected_all[:2]
    document = Document(BytesIO(build_diary_docx(store, start_date="", end_date="2024-06-10")))
    assert _headings(document) == expected_all[:2]
    document = Document(BytesIO(build_diary_docx(store, start_date=" 2024-06-10 ", end_date=None)))
    assert _headings(document) == expected_all[1:]
    # 按日期升序，与 store 内的存储顺序无关
    document = Document(BytesIO(build_diary_docx(store, start_date="2024-10-01", end_date="2024-10-01")))
    assert _headings(document) == expected_all[2:3]


def test_range_empty_result_keeps_valid_docx_and_range_copy(tmp_path, sample):
    # 无范围的空 store：保留旧文案
    empty_store = _new_store(tmp_path, "empty_plain")
    document = Document(BytesIO(build_diary_docx(empty_store)))
    assert _paragraph_by_style(document, "Zhaoxi Cover Meta") == ["尚无记录 · 共 0 篇"]
    assert _paragraph_by_style(document, "Zhaoxi Empty Title") == ["还没有写下日记"]

    # 有范围的空 store：范围空文案
    data = build_diary_docx(empty_store, start_date="2026-12-01", end_date="2026-12-31")
    assert data.startswith(b"PK")
    with zipfile.ZipFile(BytesIO(data)) as archive:
        assert archive.testzip() is None
    document = Document(BytesIO(data))
    assert _paragraph_by_style(document, "Zhaoxi Cover Meta") == ["所选范围内尚无记录 · 共 0 篇"]
    assert _paragraph_by_style(document, "Zhaoxi Empty Title") == ["所选日期范围内还没有写下日记"]
    assert _headings(document) == []
    empty_title = _find_paragraph(document, "所选日期范围内还没有写下日记")
    assert empty_title.paragraph_format.page_break_before is True
    footer_text = "\n".join(p.text for p in document.sections[0].footer.paragraphs)
    assert "朝夕 · 只保存在本机的日记" in footer_text

    # 非空 store 但所选范围内 0 篇：同样返回有效 docx 与范围空文案
    store, _ = sample
    data = build_diary_docx(store, start_date="2024-06-11", end_date="2024-09-30")
    with zipfile.ZipFile(BytesIO(data)) as archive:
        assert archive.testzip() is None
    document = Document(BytesIO(data))
    full_text = "\n".join(p.text for p in document.paragraphs)
    assert _paragraph_by_style(document, "Zhaoxi Cover Meta") == ["所选范围内尚无记录 · 共 0 篇"]
    assert _paragraph_by_style(document, "Zhaoxi Empty Title") == ["所选日期范围内还没有写下日记"]
    assert _headings(document) == []
    assert "春天的雨" not in full_text
    assert "端午安康" not in full_text
    assert len(document.inline_shapes) == 0

    # 只填一端且该端之后 / 之前无记录时，也按范围空状态处理
    document = Document(BytesIO(build_diary_docx(store, start_date="2025-01-01")))
    assert _paragraph_by_style(document, "Zhaoxi Cover Meta") == ["所选范围内尚无记录 · 共 0 篇"]
    document = Document(BytesIO(build_diary_docx(store, end_date="2024-01-01")))
    assert _paragraph_by_style(document, "Zhaoxi Cover Meta") == ["所选范围内尚无记录 · 共 0 篇"]


def test_invalid_dates_and_reversed_range_raise_value_error(sample):
    store, _ = sample
    bad_values = [
        "2024/06/10",
        "2024-6-1",
        "2024-13-01",
        "2024-02-30",
        "20240610",
        "2024-06-10T00:00:00",
        "2024-06-10abc",
        "not-a-date",
        20240610,
        object(),
    ]
    for bad in bad_values:
        with pytest.raises(ValueError) as start_exc:
            build_diary_docx(store, start_date=bad)
        assert "开始日期" in str(start_exc.value)
        with pytest.raises(ValueError) as end_exc:
            build_diary_docx(store, end_date=bad)
        assert "结束日期" in str(end_exc.value)
        with pytest.raises(ValueError):
            build_export_bundle(store, start_date=bad)
        with pytest.raises(ValueError):
            build_export_bundle(store, end_date=bad)

    with pytest.raises(ValueError) as reversed_exc:
        build_diary_docx(store, start_date="2024-10-01", end_date="2024-06-10")
    message = str(reversed_exc.value)
    assert "开始日期" in message and "结束日期" in message and "不能晚于" in message
    with pytest.raises(ValueError):
        build_diary_docx(store, start_date="2024-06-11", end_date="2024-06-10")
    with pytest.raises(ValueError):
        build_export_bundle(store, start_date="2024-10-01", end_date="2024-06-10")

    # 合法闰日与相等端点不报错
    assert build_diary_docx(store, start_date="2024-02-29", end_date="2024-02-29").startswith(b"PK")
    assert build_export_bundle(store, start_date="2024-02-29", end_date="2024-02-29")["ok"] is True


# ---------------------------------------------------------------------------
# audio_manifest 与旧语音占位兼容
# ---------------------------------------------------------------------------
def test_build_docx_audio_manifest_and_legacy_placeholder(sample):
    store, _ = sample
    # 旧调用：语音 / 文件 / 图片占位保持原样
    document = Document(BytesIO(build_diary_docx(store)))
    full_text = "\n".join(p.text for p in document.paragraphs)
    assert "[语音：晚安语音.wav]" in full_text
    assert "附件：" not in full_text
    assert "[文件：读书笔记.txt]" in full_text
    assert "[图片：missing_photo.png]" in full_text
    assert "[图片：broken.png]" in full_text
    assert "[图片：remote.png]" in full_text
    assert len(document.inline_shapes) == 1

    manifest = {("2024-06-10", "att_voice.wav"): "音频附件/2024-06-10_晚安语音.wav"}
    raw = build_diary_docx(store, audio_manifest=manifest)
    document = Document(BytesIO(raw))
    full_text = "\n".join(p.text for p in document.paragraphs)
    expected = "[语音：晚安语音.wav · 附件：音频附件/2024-06-10_晚安语音.wav]"
    assert expected in full_text
    assert "[语音：晚安语音.wav]" not in [
        p.text for p in document.paragraphs
    ]
    audio_para = _find_paragraph(document, "晚安语音.wav", style="Zhaoxi Attachment")
    assert audio_para.text == expected
    # 其他嵌入不受影响
    assert "[文件：读书笔记.txt]" in full_text
    assert "[图片：missing_photo.png]" in full_text
    assert len(document.inline_shapes) == 1

    # manifest 未命中（日期或存储名不一致 / 空值）时保持旧占位
    for miss in (
        {("2024-06-11", "att_voice.wav"): "音频附件/2024-06-11_晚安语音.wav"},
        {("2024-06-10", "att_other.wav"): "音频附件/2024-06-10_other.wav"},
        {("2024-06-10", "att_voice.wav"): ""},
        {("2024-06-10", "att_voice.wav"): "   "},
    ):
        document = Document(BytesIO(build_diary_docx(store, audio_manifest=miss)))
        full_text = "\n".join(p.text for p in document.paragraphs)
        assert "[语音：晚安语音.wav]" in full_text
        assert "附件：" not in full_text


# ---------------------------------------------------------------------------
# build_export_bundle：带本地音频时打包 ZIP
# ---------------------------------------------------------------------------
def test_bundle_with_audio_packages_zip_docx_audio_and_readme(tmp_path):
    store, payloads = _build_audio_store(tmp_path)
    result = build_export_bundle(store, start_date="2025-12-21", end_date="2025-12-22")

    assert result["ok"] is True
    assert result["kind"] == "zip"
    today = dt.date.today().isoformat()
    assert result["filename"] == f"朝夕日记_{today}.zip"
    assert result["diaryCount"] == 2
    assert result["firstDate"] == "2025-12-21"
    assert result["lastDate"] == "2025-12-22"
    assert result["audioFiles"] == [
        {"date": "2025-12-21", "name": "voice.wav", "path": "音频附件/2025-12-21_voice.wav"},
        {"date": "2025-12-21", "name": "night.mp3", "path": "音频附件/2025-12-21_night.mp3"},
        {"date": "2025-12-22", "name": "voice.wav", "path": "音频附件/2025-12-22_voice.wav"},
    ]
    assert result["missingAudio"] == [{"date": "2025-12-22", "name": "missing.wav"}]
    assert isinstance(result["data"], bytes) and result["data"].startswith(b"PK")

    docx_name = f"朝夕日记_{today}.docx"
    with zipfile.ZipFile(BytesIO(result["data"])) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names))
        assert names[0] == docx_name
        assert set(names) == {
            docx_name,
            "音频附件/2025-12-21_voice.wav",
            "音频附件/2025-12-21_night.mp3",
            "音频附件/2025-12-22_voice.wav",
            "导出说明.txt",
        }
        # 范围外日记的音频不会被打包
        assert not any("old" in name or "2025-12-20" in name for name in names)
        # 音频字节原样复制，不转码
        assert archive.read("音频附件/2025-12-21_voice.wav") == payloads["att_a.wav"]
        assert archive.read("音频附件/2025-12-21_night.mp3") == payloads["att_b.mp3"]
        assert archive.read("音频附件/2025-12-22_voice.wav") == payloads["att_c.wav"]
        # ZIP_DEFLATED 且中文文件名带 UTF-8 标志
        for info in archive.infolist():
            assert info.compress_type == zipfile.ZIP_DEFLATED
            if any(ord(ch) > 127 for ch in info.filename):
                assert info.flag_bits & 0x800
        docx_bytes = archive.read(docx_name)
        assert docx_bytes.startswith(b"PK")
        docx_document = Document(BytesIO(docx_bytes))
        docx_text = "\n".join(p.text for p in docx_document.paragraphs)
        for path in (
            "音频附件/2025-12-21_voice.wav",
            "音频附件/2025-12-21_night.mp3",
            "音频附件/2025-12-22_voice.wav",
        ):
            assert path in docx_text
        # 同日重复引用：Word 中两次占位都带同一附件路径
        assert (
            docx_text.count("[语音：voice.wav · 附件：音频附件/2025-12-21_voice.wav]") == 2
        )
        assert "[语音：night.mp3 · 附件：音频附件/2025-12-21_night.mp3]" in docx_text
        # 跨日同名音频不覆盖，各自指向不同包内路径
        assert "[语音：voice.wav · 附件：音频附件/2025-12-22_voice.wav]" in docx_text
        # 缺失音频只保留旧占位
        assert "[语音：missing.wav]" in docx_text
        assert "missing.wav · 附件" not in docx_text
        assert "移除" not in docx_text
        assert _headings(docx_document) == [
            "2025年12月21日 · 星期日",
            "2025年12月22日 · 星期一",
        ]
        assert "2025年12月21日 — 2025年12月22日 · 共 2 篇" in docx_text
        assert "范围外的日记" not in docx_text
        assert "二十三日没有录音" not in docx_text

        readme = archive.read("导出说明.txt").decode("utf-8")
        assert "导出日期范围：2025-12-21 至 2025-12-22（含首尾）" in readme
        assert "日记篇数：2 篇" in readme
        assert f"Word 文档：{docx_name}" in readme
        assert "音频附件" in readme
        assert "原始文件名：voice.wav" in readme
        assert "包内路径：音频附件/2025-12-21_voice.wav" in readme
        assert "包内路径：音频附件/2025-12-21_night.mp3" in readme
        assert "包内路径：音频附件/2025-12-22_voice.wav" in readme
        assert "缺失提示" in readme
        assert "missing.wav" in readme
    # 原附件未被移动或改写
    for filename, raw in payloads.items():
        assert (store.attachments_dir / filename).read_bytes() == raw


# ---------------------------------------------------------------------------
# 打包文件名：路径穿越 / 非法字符 / 重名 / 保留扩展名
# ---------------------------------------------------------------------------
def test_bundle_audio_names_sanitized_unique_and_extension_preserved(tmp_path):
    store = _new_store(tmp_path, "names")
    specs = [
        ("att_1.wav", "../../evil<:>.wav", b"EVIL-1\x00\x01"),
        ("att_2.wav", "voice.wav", b"VOICE-2\x02"),
        ("att_3.wav", "voice.wav", b"VOICE-3\x03"),
        ("att_4.mp3", "语音", b"GENERIC-4\x04"),
        ("att_5.ogg", "备忘", b"NOEXT-5\x05"),
        ("att_6.m4a", "CON", b"RESERVED-6\x06"),
        ("att_7.wav", "...   ", b"DOTS-7\x07"),
        ("att_8.wav", "a/b\\c:d.wav", b"SLASH-8\x08"),
        ("att_9.wav", "VOICE.WAV", b"UPPER-9\x09"),
    ]
    for stored, _, raw in specs:
        (store.attachments_dir / stored).write_bytes(raw)
    html_parts = [_audio_embed_html(display, stored) for stored, display, _ in specs]
    store.save_diary(
        "2025-12-21",
        {"contentHtml": "<div>命名测试</div>" + "".join(html_parts), "contentText": "命名测试"},
    )

    result = build_export_bundle(store, start_date="2025-12-21", end_date="2025-12-21")
    assert result["kind"] == "zip"
    assert result["missingAudio"] == []
    expected_paths = [
        "音频附件/2025-12-21_evil___.wav",
        "音频附件/2025-12-21_voice.wav",
        "音频附件/2025-12-21_voice_2.wav",
        "音频附件/2025-12-21_att_4.mp3",
        "音频附件/2025-12-21_备忘.ogg",
        "音频附件/2025-12-21__CON.m4a",
        "音频附件/2025-12-21_att_7.wav",
        "音频附件/2025-12-21_c_d.wav",
        "音频附件/2025-12-21_VOICE_3.WAV",
    ]
    assert [item["path"] for item in result["audioFiles"]] == expected_paths
    assert [item["name"] for item in result["audioFiles"]] == [display.strip() for _, display, _ in specs]
    assert [item["date"] for item in result["audioFiles"]] == ["2025-12-21"] * len(specs)
    assert len({p.lower() for p in expected_paths}) == len(specs)

    illegal = re.compile(r'[<>:"\\|?*\x00-\x1f\x7f]')
    with zipfile.ZipFile(BytesIO(result["data"])) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        for spec, path in zip(specs, expected_paths):
            stored, _, raw = spec
            assert path in names
            assert archive.read(path) == raw
            # 安全：只有一级 音频附件/ 目录，无路径穿越、无非法字符
            assert path.startswith("音频附件/")
            assert path.count("/") == 1
            base = path.split("/", 1)[1]
            assert ".." not in base and "\\" not in base
            assert not illegal.search(base)
            assert not base.lower().startswith("con.") and base.lower() != "con"
            assert base.startswith("2025-12-21_")
        docx_entry = f"朝夕日记_{dt.date.today().isoformat()}.docx"
        document = Document(BytesIO(archive.read(docx_entry)))
        text = "\n".join(p.text for p in document.paragraphs)
        for (_, display, _), path in zip(specs, expected_paths):
            assert f"[语音：{display.strip()} · 附件：{path}]" in text


# ---------------------------------------------------------------------------
# 无音频 / 关闭打包 / 缺失音频降级为纯 docx
# ---------------------------------------------------------------------------
def test_bundle_package_audio_false_and_plain_store(sample, tmp_path):
    # sample 中只有缺失的语音引用，没有本地音频文件
    store, _ = sample
    result = build_export_bundle(store)
    assert result["ok"] is True
    assert result["kind"] == "docx"
    today = dt.date.today().isoformat()
    assert result["filename"] == f"朝夕日记_{today}.docx"
    assert result["diaryCount"] == 3
    assert result["firstDate"] == "2024-03-05"
    assert result["lastDate"] == "2024-10-01"
    assert result["audioFiles"] == []
    assert result["missingAudio"] == [{"date": "2024-06-10", "name": "晚安语音.wav"}]
    assert result["data"].startswith(b"PK")
    with zipfile.ZipFile(BytesIO(result["data"])) as archive:
        assert "word/document.xml" in archive.namelist()
        assert not any(name.startswith("音频附件/") for name in archive.namelist())
    document = Document(BytesIO(result["data"]))
    full_text = "\n".join(p.text for p in document.paragraphs)
    assert "[语音：晚安语音.wav]" in full_text
    assert "附件：" not in full_text
    assert _headings(document) == [
        "2024年3月5日 · 星期二",
        "2024年6月10日 · 星期一 · 端午节",
        "2024年10月1日 · 星期二 · 国庆节",
    ]

    # 关闭 package_audio：即便有本地音频也只产出 docx，不读取音频诊断
    disabled = build_export_bundle(store, package_audio=False)
    assert disabled["kind"] == "docx"
    assert disabled["filename"].endswith(".docx")
    assert disabled["audioFiles"] == []
    assert disabled["missingAudio"] == []

    audio_store, _ = _build_audio_store(tmp_path, "audio_disabled")
    disabled = build_export_bundle(audio_store, start_date="2025-12-21", end_date="2025-12-22", package_audio=False)
    assert disabled["ok"] is True
    assert disabled["kind"] == "docx"
    assert disabled["filename"] == f"朝夕日记_{today}.docx"
    assert disabled["diaryCount"] == 2
    assert disabled["firstDate"] == "2025-12-21"
    assert disabled["lastDate"] == "2025-12-22"
    assert disabled["audioFiles"] == []
    assert disabled["missingAudio"] == []
    document = Document(BytesIO(disabled["data"]))
    full_text = "\n".join(p.text for p in document.paragraphs)
    assert "[语音：voice.wav]" in full_text
    assert "附件：" not in full_text
    with zipfile.ZipFile(BytesIO(disabled["data"])) as archive:
        assert "word/document.xml" in archive.namelist()
        assert not any(name.startswith("音频附件/") for name in archive.namelist())

    # 完全没有任何音频的普通 store
    plain_store = _new_store(tmp_path, "plain")
    plain_store.save_diary(
        "2024-05-01",
        {"contentHtml": "<div>普通的一天。</div>", "contentText": "普通的一天。", "weather": "sunny", "mood": 80},
    )
    plain = build_export_bundle(plain_store, package_audio=True)
    assert plain["kind"] == "docx"
    assert plain["filename"] == f"朝夕日记_{today}.docx"
    assert plain["diaryCount"] == 1
    assert plain["firstDate"] == "2024-05-01"
    assert plain["lastDate"] == "2024-05-01"
    assert plain["audioFiles"] == []
    assert plain["missingAudio"] == []
    assert "普通的一天。" in "\n".join(p.text for p in Document(BytesIO(plain["data"])).paragraphs)


def test_bundle_only_missing_external_and_unsafe_audio_degrades_to_docx(tmp_path):
    store = _new_store(tmp_path, "missing")
    # 放在 attachments 之外的同名 / 上级文件：路径穿越引用不得读取
    (store.root / "outside.wav").write_bytes(b"SECRET-OUTSIDE-AUDIO")
    html_parts = [
        "<div>只有无法打包的语音。</div>",
        _audio_embed_html("遗失.wav", "att_gone.wav"),
        _audio_embed_html("遗失.wav", "att_gone.wav"),  # 重复缺失引用只提示一次
        _audio_embed_html("remote.wav", "", raw_src="https://example.com/remote.wav"),
        _audio_embed_html("proto.wav", "", raw_src="//cdn.example.com/proto.wav"),
        _audio_embed_html("inline.wav", "", raw_src="data:audio/wav;base64,QUJDREVG"),
        _audio_embed_html("outside.wav", "", raw_src="../outside.wav"),
        '<audio controls src="https://example.com/direct.wav"></audio>',
    ]
    store.save_diary(
        "2025-12-21",
        {
            "contentHtml": "".join(html_parts),
            "contentText": "只有无法打包的语音。",
            "weather": "overcast",
            "mood": 50,
        },
    )
    result = build_export_bundle(store, package_audio=True)
    assert result["ok"] is True
    assert result["kind"] == "docx"
    assert result["filename"] == f"朝夕日记_{dt.date.today().isoformat()}.docx"
    assert result["diaryCount"] == 1
    assert result["firstDate"] == "2025-12-21"
    assert result["lastDate"] == "2025-12-21"
    assert result["audioFiles"] == []
    assert result["missingAudio"] == [
        {"date": "2025-12-21", "name": "遗失.wav"},
        {"date": "2025-12-21", "name": "remote.wav"},
        {"date": "2025-12-21", "name": "proto.wav"},
        {"date": "2025-12-21", "name": "inline.wav"},
        {"date": "2025-12-21", "name": "outside.wav"},
        {"date": "2025-12-21", "name": "direct.wav"},
    ]
    assert result["data"].startswith(b"PK")
    with zipfile.ZipFile(BytesIO(result["data"])) as archive:
        names = archive.namelist()
        assert "word/document.xml" in names
        assert "导出说明.txt" not in names
        assert not any(name.startswith("音频附件/") for name in names)
    assert b"SECRET-OUTSIDE-AUDIO" not in result["data"]
    document = Document(BytesIO(result["data"]))
    full_text = "\n".join(p.text for p in document.paragraphs)
    for name in ("遗失.wav", "remote.wav", "proto.wav", "inline.wav", "outside.wav", "direct.wav"):
        assert f"[语音：{name}]" in full_text
    assert "附件：" not in full_text
    # 外链 / 本地文件都未被改动
    assert (store.root / "outside.wav").read_bytes() == b"SECRET-OUTSIDE-AUDIO"

    # 只有缺失引用时关闭打包或未开启同样不产出 zip
    disabled = build_export_bundle(store, package_audio=False)
    assert disabled["kind"] == "docx" and disabled["audioFiles"] == [] and disabled["missingAudio"] == []


# ---------------------------------------------------------------------------
# 元信息、只读快照、不落盘
# ---------------------------------------------------------------------------
def test_bundle_metadata_full_one_sided_and_empty_range(tmp_path, sample):
    store, _ = sample
    today = dt.date.today().isoformat()
    full = build_export_bundle(store)
    assert full["ok"] is True and full["kind"] == "docx"
    assert full["filename"] == f"朝夕日记_{today}.docx"
    assert full["diaryCount"] == 3
    assert full["firstDate"] == "2024-03-05"
    assert full["lastDate"] == "2024-10-01"
    assert full["audioFiles"] == []
    assert full["missingAudio"] == [{"date": "2024-06-10", "name": "晚安语音.wav"}]
    assert _headings(Document(BytesIO(full["data"]))) == [
        "2024年3月5日 · 星期二",
        "2024年6月10日 · 星期一 · 端午节",
        "2024年10月1日 · 星期二 · 国庆节",
    ]

    start_only = build_export_bundle(store, start_date="2024-06-10")
    assert start_only["kind"] == "docx"
    assert start_only["diaryCount"] == 2
    assert start_only["firstDate"] == "2024-06-10"
    assert start_only["lastDate"] == "2024-10-01"
    assert _headings(Document(BytesIO(start_only["data"]))) == [
        "2024年6月10日 · 星期一 · 端午节",
        "2024年10月1日 · 星期二 · 国庆节",
    ]

    end_only = build_export_bundle(store, end_date="2024-06-10")
    assert end_only["kind"] == "docx"
    assert end_only["diaryCount"] == 2
    assert end_only["firstDate"] == "2024-03-05"
    assert end_only["lastDate"] == "2024-06-10"

    gap = build_export_bundle(store, start_date="2024-06-11", end_date="2024-09-30")
    assert gap["ok"] is True and gap["kind"] == "docx"
    assert gap["diaryCount"] == 0
    assert gap["firstDate"] is None and gap["lastDate"] is None
    assert gap["audioFiles"] == [] and gap["missingAudio"] == []
    document = Document(BytesIO(gap["data"]))
    assert _paragraph_by_style(document, "Zhaoxi Cover Meta") == ["所选范围内尚无记录 · 共 0 篇"]
    assert _paragraph_by_style(document, "Zhaoxi Empty Title") == ["所选日期范围内还没有写下日记"]

    empty_store = _new_store(tmp_path, "empty_bundle")
    empty = build_export_bundle(empty_store)
    assert empty["ok"] is True and empty["kind"] == "docx"
    assert empty["filename"] == f"朝夕日记_{today}.docx"
    assert empty["diaryCount"] == 0
    assert empty["firstDate"] is None and empty["lastDate"] is None
    assert empty["audioFiles"] == [] and empty["missingAudio"] == []
    document = Document(BytesIO(empty["data"]))
    assert _paragraph_by_style(document, "Zhaoxi Cover Meta") == ["尚无记录 · 共 0 篇"]
    assert _paragraph_by_style(document, "Zhaoxi Empty Title") == ["还没有写下日记"]

    # 旧接口与 bundle 的纯 docx 路径在相同输入下内容都有效
    assert build_diary_docx(empty_store).startswith(b"PK")


def test_bundle_snapshots_under_lock_without_modifying_store_or_writing_files(tmp_path):
    store, payloads = _build_audio_store(tmp_path, "readonly")
    before_data = copy.deepcopy(store.data)
    before_tree = _tree_snapshot(tmp_path)
    tracking = _TrackingLock(store.lock)
    store.lock = tracking

    result = build_export_bundle(store, start_date="2025-12-21", end_date="2025-12-22", package_audio=True)
    assert result["kind"] == "zip"
    assert tracking.enter_count == 1

    disabled = build_export_bundle(store, package_audio=False)
    assert disabled["kind"] == "docx"
    assert tracking.enter_count == 2

    assert store.data == before_data
    assert _tree_snapshot(tmp_path) == before_tree
    for filename, raw in payloads.items():
        assert (store.attachments_dir / filename).read_bytes() == raw
    # 返回值全部在内存中：没有在 store / 工作目录下留下导出文件
    assert not any(
        item.suffix in (".docx", ".zip") for item in Path(tmp_path).rglob("*") if item.is_file()
    )
    # 返回的二进制仍是完整可读的 ZIP / DOCX
    with zipfile.ZipFile(BytesIO(result["data"])) as archive:
        assert archive.testzip() is None
    with zipfile.ZipFile(BytesIO(disabled["data"])) as archive:
        assert archive.testzip() is None
        assert "word/document.xml" in archive.namelist()

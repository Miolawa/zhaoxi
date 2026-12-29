"""朝夕的数据仓库：本地 JSON、附件、设置与存储迁移。

设计原则：
- 所有用户数据只保存在本机，不发起任何网络请求；
- 写入使用临时文件 + 原子替换，并按天保留最近 7 份自动备份；
- 更改存储位置时先完整复制并校验，再切换指针，最后才清理旧位置中的朝夕数据。
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import mimetypes
import os
import re
import shutil
import threading
import uuid
from pathlib import Path

from . import __version__
from .calendar_data import MAX_YEAR, MIN_YEAR, WEEKDAY_CN, festival_info, get_year_calendar

APP_NAME = "朝夕"
DATA_FILE = "zhaoxi_data.json"
SCHEMA_VERSION = 1

WEATHER_OPTIONS = [
    "sunny",
    "partly",
    "overcast",
    "light-rain",
    "heavy-rain",
    "thunder",
    "snow",
    "fog",
    "wind",
]
NOTE_COLORS = ["amber", "mint", "peach", "sky", "lavender"]
THEMES = ["light", "dark", "custom"]
DEFAULT_USERNAME = "小柚同学"
LEGACY_DEFAULT_USERNAMES = ("小悦同学", "朝夕同学")
SECTION_ICONS = ["note", "star", "heart", "spark", "book", "feather", "sun", "moon"]
DEFAULT_ICON_BY_SECTION = {"todo": "check", "spark": "spark", "study": "book"}
CUSTOM_SECTION_HINT = "新的角落，留给想记下的东西。"

DEFAULT_SECTIONS = [
    {
        "id": "todo",
        "name": "今日待办",
        "icon": "check",
        "hint": "日历里的日程会来到这里。",
        "special": "todo",
    },
    {
        "id": "spark",
        "name": "灵感便签",
        "icon": "spark",
        "hint": "收好一闪而过的念头。",
    },
    {
        "id": "study",
        "name": "学习清单",
        "icon": "book",
        "hint": "把要学的事，一件件写下来。",
    },
]

IMAGE_EXTS = {"jpg", "jpeg", "png", "webp", "gif", "bmp"}
AUDIO_EXTS = {"mp3", "wav", "m4a", "aac", "ogg", "oga", "opus", "flac", "weba", "webm"}
ALLOWED_MEDIA_EXTS = {"jpg", "jpeg", "png", "webp", "gif", "bmp"}
MIME_TO_EXT = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/bmp": "bmp",
}
MAX_AVATAR_BYTES = 5 * 1024 * 1024
MAX_BACKGROUND_BYTES = 15 * 1024 * 1024
MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024

_WS_RE = re.compile(r"[\s\u200b\u200c\u200d\ufeff]+")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class StoreError(Exception):
    """带 HTTP 状态码的业务错误，消息可直接展示给用户。"""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def now_local() -> dt.datetime:
    return dt.datetime.now().replace(microsecond=0)


def now_iso() -> str:
    return now_local().isoformat()


def today_local() -> dt.date:
    return dt.date.today()


def count_text(text: str) -> int:
    """字数统计：去除空白后按字符计数，标点与换行外的符号均计入。"""
    return len(_WS_RE.sub("", text or ""))


def parse_date(value: str) -> dt.date:
    if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
        raise StoreError("日期格式不正确，应为 YYYY-MM-DD")
    try:
        day = dt.date.fromisoformat(value)
    except ValueError:
        raise StoreError("日期不存在，请检查")
    if not (MIN_YEAR <= day.year <= MAX_YEAR):
        raise StoreError(f"日期需在 {MIN_YEAR}–{MAX_YEAR} 年之间")
    return day


def _default_data() -> dict:
    stamp = now_iso()
    return {
        "schema": SCHEMA_VERSION,
        "createdAt": stamp,
        "settings": {
            "username": DEFAULT_USERNAME,
            "usernameCustomized": False,
            "avatar": None,
            "theme": "light",
            "customBg": None,
            "bgName": None,
            "trayEnabled": True,
            "autoStart": False,
        },
        "diaries": {},
        "events": [],
        "notes": [],
        "quotes": {},
        "sections": copy.deepcopy(DEFAULT_SECTIONS),
        "sectionOrder": [s["id"] for s in DEFAULT_SECTIONS],
    }


def _normalize_data(raw: dict) -> dict:
    base = _default_data()
    if not isinstance(raw, dict):
        return base
    data = copy.deepcopy(raw)
    data["schema"] = SCHEMA_VERSION
    data.setdefault("createdAt", base["createdAt"])

    settings = data.get("settings") if isinstance(data.get("settings"), dict) else {}
    merged_settings = copy.deepcopy(base["settings"])
    merged_settings.update({k: v for k, v in settings.items() if k in merged_settings})
    if not isinstance(merged_settings.get("username"), str) or not merged_settings["username"].strip():
        merged_settings["username"] = base["settings"]["username"]
    # 旧版本的默认昵称（「朝夕同学」「小悦同学」）在用户没有手动改名时，无缝升级到当前默认昵称。
    if not settings.get("usernameCustomized") and merged_settings.get("username") in LEGACY_DEFAULT_USERNAMES:
        merged_settings["username"] = DEFAULT_USERNAME
    if not isinstance(merged_settings.get("usernameCustomized"), bool):
        merged_settings["usernameCustomized"] = False
    for bool_key, default_value in (("trayEnabled", True), ("autoStart", False)):
        if not isinstance(merged_settings.get(bool_key), bool):
            merged_settings[bool_key] = default_value
    if merged_settings.get("theme") not in THEMES:
        merged_settings["theme"] = "light"
    if merged_settings.get("theme") == "custom" and not merged_settings.get("customBg"):
        merged_settings["theme"] = "light"
    data["settings"] = merged_settings

    if not isinstance(data.get("diaries"), dict):
        data["diaries"] = {}
    for key, diary in list(data["diaries"].items()):
        if not isinstance(diary, dict) or not isinstance(key, str):
            data["diaries"].pop(key, None)

    for list_key in ("events", "notes"):
        if not isinstance(data.get(list_key), list):
            data[list_key] = []
        data[list_key] = [item for item in data[list_key] if isinstance(item, dict) and item.get("id")]
    if not isinstance(data.get("quotes"), dict):
        data["quotes"] = {}

    raw_sections = data.get("sections") if isinstance(data.get("sections"), list) else []
    sections = []
    seen_section_ids = set()
    for raw_section in raw_sections:
        if not isinstance(raw_section, dict):
            continue
        sid = raw_section.get("id")
        name = raw_section.get("name")
        if not isinstance(sid, str) or not sid or sid in seen_section_ids:
            continue
        if not isinstance(name, str) or not name.strip():
            continue
        section = copy.deepcopy(raw_section)
        section["name"] = re.sub(r"\s+", " ", name).strip()[:12]
        icon_name = section.get("icon")
        section["icon"] = (
            icon_name
            if icon_name in SECTION_ICONS or icon_name in DEFAULT_ICON_BY_SECTION.values()
            else DEFAULT_ICON_BY_SECTION.get(sid, "note")
        )
        seen_section_ids.add(sid)
        sections.append(section)
    existing_ids = {s["id"] for s in sections}
    for default in DEFAULT_SECTIONS:
        if default["id"] not in existing_ids:
            sections.append(copy.deepcopy(default))
            existing_ids.add(default["id"])
    data["sections"] = sections

    valid_ids = [s["id"] for s in sections]
    order_raw = data.get("sectionOrder") if isinstance(data.get("sectionOrder"), list) else []
    order: list[str] = []
    for sid in order_raw:
        if sid in valid_ids and sid not in order:
            order.append(sid)
    for sid in valid_ids:
        if sid not in order:
            order.append(sid)
    data["sectionOrder"] = order
    return data


class Store:
    def __init__(self, config_dir: str | Path | None = None, data_dir: str | Path | None = None):
        self.lock = threading.RLock()
        self.config_dir = Path(config_dir).expanduser().resolve() if config_dir else self._resolve_config_dir()
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.config_dir / "zhaoxi.log"

        explicit = data_dir or os.environ.get("ZHAOXI_DATA_DIR")
        if explicit:
            self.root = Path(explicit).expanduser().resolve()
        else:
            configured = self._read_config_root()
            self.root = configured or self._default_root()
        self.root = self.root.resolve()
        self._ensure_dirs()
        self._data_file = self.root / DATA_FILE
        self.data = self._load_data()

    @property
    def settings(self) -> dict:
        """当前设置字典（与 data['settings'] 同步）。"""
        return self.data.setdefault("settings", {})

    # ------------------------------------------------------------------ paths
    @staticmethod
    def _resolve_config_dir() -> Path:
        env = os.environ.get("ZHAOXI_CONFIG_DIR")
        if env:
            return Path(env).expanduser().resolve()
        appdata = os.environ.get("APPDATA")
        if appdata:
            return (Path(appdata) / "Zhaoxi").resolve()
        return (Path.home() / ".config" / "zhaoxi").resolve()

    @staticmethod
    def _default_root() -> Path:
        home = Path(os.environ.get("USERPROFILE") or str(Path.home()))
        return (home / "Documents" / "朝夕").resolve()

    def _config_file(self) -> Path:
        return self.config_dir / "config.json"

    def _read_config_root(self) -> Path | None:
        cfg_file = self._config_file()
        if not cfg_file.exists():
            return None
        try:
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            raw = cfg.get("data_dir")
            if isinstance(raw, str) and raw.strip():
                return Path(raw).expanduser().resolve()
        except Exception:
            return None
        return None

    def _write_config_root(self, root: Path) -> None:
        cfg_file = self._config_file()
        cfg: dict = {}
        if cfg_file.exists():
            try:
                loaded = json.loads(cfg_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    cfg = loaded
            except Exception:
                cfg = {}
        cfg["data_dir"] = str(root)
        cfg["updatedAt"] = now_iso()
        tmp = cfg_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, cfg_file)

    @property
    def data_file(self) -> Path:
        return self.root / DATA_FILE

    @property
    def attachments_dir(self) -> Path:
        return self.root / "attachments"

    @property
    def media_dir(self) -> Path:
        return self.root / "media"

    @property
    def backups_dir(self) -> Path:
        return self.root / "backups"

    def _ensure_dirs(self) -> None:
        for folder in (self.root, self.attachments_dir, self.media_dir, self.backups_dir):
            folder.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------- persistence
    def _load_data(self) -> dict:
        path = self.root / DATA_FILE
        if not path.exists():
            data = _default_data()
            self.data = data
            self._write_data_locked(data, rotate=False)
            return data
        loaded = self._read_json_file(path)
        if loaded is not None:
            data = _normalize_data(loaded)
            self.data = data
            return data

        # 主数据损坏：保留现场，再尝试最近一份备份
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            shutil.copy2(path, self.backups_dir / f"corrupt-{stamp}.json")
        except Exception:
            pass
        for backup in sorted(self.backups_dir.glob("zhaoxi-*.json"), reverse=True):
            restored = self._read_json_file(backup)
            if restored is not None:
                data = _normalize_data(restored)
                self.data = data
                self._write_data_locked(data, rotate=False)
                return data
        data = _default_data()
        self.data = data
        self._write_data_locked(data, rotate=False)
        return data

    @staticmethod
    def _read_json_file(path: Path) -> dict | None:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else None
        except Exception:
            return None

    def _rotate_backup(self) -> None:
        if not self.data_file.exists():
            return
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        target = self.backups_dir / f"zhaoxi-{dt.date.today().isoformat()}.json"
        if not target.exists():
            try:
                shutil.copy2(self.data_file, target)
            except Exception:
                pass
        backups = sorted(self.backups_dir.glob("zhaoxi-*.json"))
        for old in backups[:-7]:
            try:
                old.unlink()
            except Exception:
                pass

    def _write_data_locked(self, data: dict, rotate: bool = True) -> None:
        root_file = self.root / DATA_FILE
        if rotate:
            self._rotate_backup()
        tmp = self.root / f".{DATA_FILE}.tmp"
        text = json.dumps(data, ensure_ascii=False, indent=2)
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, root_file)

    def _save(self) -> None:
        self._write_data_locked(self.data)

    def bootstrap_data(self) -> dict:
        with self.lock:
            return copy.deepcopy(self.data)

    # ---------------------------------------------------------------- settings
    def update_settings(self, patch: dict) -> dict:
        if not isinstance(patch, dict):
            raise StoreError("设置参数不正确")
        with self.lock:
            settings = self.data["settings"]
            if "username" in patch:
                name = patch["username"]
                if not isinstance(name, str):
                    raise StoreError("用户名格式不正确")
                name = re.sub(r"[\r\n\t]+", " ", name).strip()
                if not name:
                    raise StoreError("用户名不能为空")
                if len(name) > 20:
                    raise StoreError("用户名最多 20 个字符")
                settings["username"] = name
                settings["usernameCustomized"] = True
            if "theme" in patch:
                theme = patch["theme"]
                if theme not in THEMES:
                    raise StoreError("未知的外观模式")
                if theme == "custom" and not settings.get("customBg"):
                    raise StoreError("请先选择一张自定义背景")
                settings["theme"] = theme
            for key in ("trayEnabled", "autoStart"):
                if key in patch:
                    if not isinstance(patch[key], bool):
                        raise StoreError("系统设置参数不正确")
                    settings[key] = patch[key]
            self._save()
            return copy.deepcopy(settings)

    @staticmethod
    def _image_ext(filename: str, mimetype: str | None) -> str | None:
        raw = os.path.basename((filename or "").replace("\\", "/"))
        ext = raw.rsplit(".", 1)[-1].lower() if "." in raw else ""
        if ext == "jfif":
            ext = "jpg"
        if ext not in ALLOWED_MEDIA_EXTS and mimetype:
            ext = MIME_TO_EXT.get(mimetype.lower(), "")
        return ext if ext in ALLOWED_MEDIA_EXTS else None

    @staticmethod
    def _looks_like_image(path: Path, ext: str) -> bool:
        try:
            with open(path, "rb") as fh:
                head = fh.read(16)
        except OSError:
            return False
        if ext in ("jpg", "jpeg"):
            return head.startswith(b"\xff\xd8\xff")
        if ext == "png":
            return head.startswith(b"\x89PNG\r\n\x1a\n")
        if ext == "gif":
            return head.startswith(b"GIF87a") or head.startswith(b"GIF89a")
        if ext == "bmp":
            return head.startswith(b"BM")
        if ext == "webp":
            return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
        return False

    def save_image_upload(self, upload, kind: str) -> dict:
        """kind: avatar / background。upload 为 Flask FileStorage。"""
        if kind not in ("avatar", "background"):
            raise StoreError("未知的图片类型")
        if upload is None or not getattr(upload, "filename", ""):
            raise StoreError("没有选择图片")
        ext = self._image_ext(upload.filename, upload.mimetype)
        if not ext:
            raise StoreError("请选择 JPG、PNG、WebP、GIF 或 BMP 图片")
        limit = MAX_AVATAR_BYTES if kind == "avatar" else MAX_BACKGROUND_BYTES
        prefix = "avatar" if kind == "avatar" else "bg"
        filename = f"{prefix}_{uuid.uuid4().hex}.{ext}"
        with self.lock:
            self.media_dir.mkdir(parents=True, exist_ok=True)
            destination = self.media_dir / filename
            upload.save(destination)
            try:
                size = destination.stat().st_size
                if size == 0:
                    raise StoreError("图片内容为空，请重新选择")
                if size > limit:
                    raise StoreError(
                        f"图片不能超过 {limit // (1024 * 1024)}MB，请压缩后再试"
                    )
                if not self._looks_like_image(destination, ext):
                    raise StoreError("这个文件看起来不是有效的图片")
            except Exception:
                destination.unlink(missing_ok=True)
                raise

            settings = self.data["settings"]
            old_name = settings.get("avatar") if kind == "avatar" else settings.get("customBg")
            if kind == "avatar":
                settings["avatar"] = filename
            else:
                settings["customBg"] = filename
                settings["bgName"] = os.path.basename(upload.filename.replace("\\", "/"))[:120]
                settings["theme"] = "custom"
            self._save()
            if old_name and old_name != filename:
                try:
                    (self.media_dir / old_name).unlink(missing_ok=True)
                except Exception:
                    pass
            return copy.deepcopy(settings)

    def reset_avatar(self) -> dict:
        with self.lock:
            settings = self.data["settings"]
            old_name = settings.get("avatar")
            settings["avatar"] = None
            self._save()
            if old_name:
                try:
                    (self.media_dir / old_name).unlink(missing_ok=True)
                except Exception:
                    pass
            return copy.deepcopy(settings)

    def remove_background(self) -> dict:
        with self.lock:
            settings = self.data["settings"]
            old_name = settings.get("customBg")
            settings["customBg"] = None
            settings["bgName"] = None
            if settings.get("theme") == "custom":
                settings["theme"] = "light"
            self._save()
            if old_name:
                try:
                    (self.media_dir / old_name).unlink(missing_ok=True)
                except Exception:
                    pass
            return copy.deepcopy(settings)

    # ----------------------------------------------------------------- diaries
    def save_diary(self, date_str: str, payload: dict) -> dict:
        day = parse_date(date_str)
        if day > today_local():
            raise StoreError("还未发生之事，请勿匆匆下笔", 403)
        if not isinstance(payload, dict):
            raise StoreError("日记内容格式不正确")
        content_html = payload.get("contentHtml", "")
        content_text = payload.get("contentText", "")
        if not isinstance(content_html, str) or not isinstance(content_text, str):
            raise StoreError("日记内容格式不正确")
        if len(content_html) > 1_500_000:
            raise StoreError("日记内容过长，请精简后再保存")
        if len(content_text) > 300_000:
            raise StoreError("日记内容过长，请精简后再保存")

        weather = payload.get("weather", "sunny")
        if weather not in WEATHER_OPTIONS:
            weather = "sunny"
        try:
            mood = int(payload.get("mood", 50))
        except (TypeError, ValueError):
            mood = 50
        mood = max(0, min(100, mood))
        words = count_text(content_text)
        # 只有图片 / 语音 / 文件 / 便签卡片、没有正文文字的日记同样是一篇完整的记录，
        # 不能因为字数为 0 就被当成空日记删掉。
        has_embed = bool(re.search(r'class="embed\s', content_html))

        with self.lock:
            previous = self.data["diaries"].get(date_str)
            if words == 0 and not has_embed:
                if previous is not None:
                    self.data["diaries"].pop(date_str, None)
                    self._save()
                return {"diary": None, "hasDiary": False}
            stamp = now_iso()
            entry = {
                "date": date_str,
                "contentHtml": content_html,
                "contentText": content_text,
                "wordCount": words,
                "weather": weather,
                "mood": mood,
                "updatedAt": stamp,
                "createdAt": (previous or {}).get("createdAt", stamp),
            }
            self.data["diaries"][date_str] = entry
            self._save()
            return {"diary": copy.deepcopy(entry), "hasDiary": True}

    def set_quote(self, date_str: str, payload: dict) -> dict:
        day = parse_date(date_str)
        if day > today_local():
            raise StoreError("未来的页签，留到那一天再写吧", 403)
        if not isinstance(payload, dict):
            raise StoreError("句签格式不正确")
        text = payload.get("text", "")
        if not isinstance(text, str):
            raise StoreError("句签格式不正确")
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > 160:
            raise StoreError("自题句签最多 160 个字符")
        with self.lock:
            if not text:
                self.data["quotes"].pop(date_str, None)
                self._save()
                return {"quote": None}
            entry = {"text": text, "updatedAt": now_iso()}
            self.data["quotes"][date_str] = entry
            self._save()
            return {"quote": copy.deepcopy(entry)}

    # ------------------------------------------------------------------ events
    @staticmethod
    def _clean_event_payload(payload: dict, partial: bool = False) -> dict:
        if not isinstance(payload, dict):
            raise StoreError("日程格式不正确")
        cleaned: dict = {}
        if "date" in payload or not partial:
            parse_date(payload.get("date"))
            cleaned["date"] = payload["date"]
        if "title" in payload or not partial:
            title = payload.get("title")
            if not isinstance(title, str) or not title.strip():
                raise StoreError("日程标题不能为空")
            title = re.sub(r"\s+", " ", title).strip()
            if len(title) > 80:
                raise StoreError("日程标题最多 80 个字符")
            cleaned["title"] = title
        if "time" in payload or not partial:
            time_value = payload.get("time", "") or ""
            if not isinstance(time_value, str):
                raise StoreError("时间格式不正确")
            time_value = time_value.strip()
            if time_value and not _TIME_RE.match(time_value):
                raise StoreError("时间格式不正确，应为 HH:MM")
            cleaned["time"] = time_value
        if "note" in payload or not partial:
            note = payload.get("note", "") or ""
            if not isinstance(note, str):
                raise StoreError("备注格式不正确")
            note = note.strip()
            if len(note) > 500:
                raise StoreError("备注最多 500 个字符")
            cleaned["note"] = note
        if "done" in payload:
            cleaned["done"] = bool(payload["done"])
        return cleaned

    def create_event(self, payload: dict) -> dict:
        cleaned = self._clean_event_payload(payload, partial=False)
        stamp = now_iso()
        event = {
            "id": uuid.uuid4().hex,
            "date": cleaned["date"],
            "title": cleaned["title"],
            "time": cleaned["time"],
            "note": cleaned["note"],
            "done": False,
            "createdAt": stamp,
            "updatedAt": stamp,
        }
        with self.lock:
            self.data["events"].append(event)
            self._save()
            return copy.deepcopy(event)

    def update_event(self, event_id: str, payload: dict) -> dict:
        cleaned = self._clean_event_payload(payload, partial=True)
        with self.lock:
            for idx, event in enumerate(self.data["events"]):
                if event.get("id") == event_id:
                    event.update(cleaned)
                    event["updatedAt"] = now_iso()
                    self.data["events"][idx] = event
                    self._save()
                    return copy.deepcopy(event)
        raise StoreError("这条日程已经不存在了", 404)

    def delete_event(self, event_id: str) -> bool:
        with self.lock:
            before = len(self.data["events"])
            self.data["events"] = [e for e in self.data["events"] if e.get("id") != event_id]
            if len(self.data["events"]) == before:
                raise StoreError("这条日程已经不存在了", 404)
            self._save()
            return True

    # ------------------------------------------------------------------- notes
    def _section_ids(self) -> set[str]:
        return {s["id"] for s in self.data["sections"]}

    def _clean_note_payload(self, payload: dict, partial: bool = False) -> dict:
        if not isinstance(payload, dict):
            raise StoreError("便签格式不正确")
        cleaned: dict = {}
        if "date" in payload or not partial:
            parse_date(payload.get("date"))
            cleaned["date"] = payload["date"]
        if "sectionId" in payload or not partial:
            section_id = payload.get("sectionId")
            if section_id not in self._section_ids():
                raise StoreError("请选择一个有效的便签板块")
            cleaned["sectionId"] = section_id
        if "title" in payload or not partial:
            title = payload.get("title", "") or ""
            if not isinstance(title, str):
                raise StoreError("便签标题格式不正确")
            title = re.sub(r"\s+", " ", title).strip()
            if len(title) > 40:
                raise StoreError("便签标题最多 40 个字符")
            cleaned["title"] = title
        if "content" in payload or not partial:
            content = payload.get("content", "")
            if not isinstance(content, str):
                raise StoreError("便签内容格式不正确")
            content = content.replace("\r\n", "\n").strip()
            if not content:
                raise StoreError("便签内容不能为空")
            if len(content) > 2000:
                raise StoreError("便签内容最多 2000 个字符")
            cleaned["content"] = content
        if "color" in payload or not partial:
            color = payload.get("color", "amber")
            if color not in NOTE_COLORS:
                color = "amber"
            cleaned["color"] = color
        return cleaned

    def create_note(self, payload: dict) -> dict:
        cleaned = self._clean_note_payload(payload, partial=False)
        stamp = now_iso()
        note = {
            "id": uuid.uuid4().hex,
            "date": cleaned["date"],
            "sectionId": cleaned["sectionId"],
            "title": cleaned["title"],
            "content": cleaned["content"],
            "color": cleaned["color"],
            "createdAt": stamp,
            "updatedAt": stamp,
        }
        with self.lock:
            self.data["notes"].append(note)
            self._save()
            return copy.deepcopy(note)

    def update_note(self, note_id: str, payload: dict) -> dict:
        cleaned = self._clean_note_payload(payload, partial=True)
        with self.lock:
            for idx, note in enumerate(self.data["notes"]):
                if note.get("id") == note_id:
                    note.update(cleaned)
                    note["updatedAt"] = now_iso()
                    self.data["notes"][idx] = note
                    self._save()
                    return copy.deepcopy(note)
        raise StoreError("这张便签已经不存在了", 404)

    def delete_note(self, note_id: str) -> bool:
        with self.lock:
            before = len(self.data["notes"])
            self.data["notes"] = [n for n in self.data["notes"] if n.get("id") != note_id]
            if len(self.data["notes"]) == before:
                raise StoreError("这张便签已经不存在了", 404)
            self._save()
            return True

    def reorder_sections(self, order: list) -> list[str]:
        if not isinstance(order, list) or any(not isinstance(item, str) for item in order):
            raise StoreError("板块顺序格式不正确")
        valid_ids = [s["id"] for s in self.data["sections"]]
        if len(order) != len(valid_ids) or set(order) != set(valid_ids):
            raise StoreError("板块顺序不完整")
        with self.lock:
            self.data["sectionOrder"] = list(order)
            self._save()
            return list(order)

    def create_section(self, payload: dict) -> dict:
        """新建一个自定义便签板块，排在现有板块的最后。"""
        if not isinstance(payload, dict):
            raise StoreError("板块信息格式不正确")
        raw_name = payload.get("name")
        if not isinstance(raw_name, str):
            raise StoreError("板块名称格式不正确")
        name = re.sub(r"\s+", " ", raw_name).strip()
        if not name:
            raise StoreError("给这个板块起个名字吧")
        if len(name) > 12:
            raise StoreError("板块名称最多 12 个字符")
        icon_name = payload.get("icon") or "note"
        if icon_name not in SECTION_ICONS:
            raise StoreError("请选择一个可用的板块图标")
        stamp = now_iso()
        with self.lock:
            folded = name.casefold()
            if any(str(s.get("name", "")).strip().casefold() == folded for s in self.data["sections"]):
                raise StoreError("已经有同名板块了，换个名字试试")
            existing_ids = {s.get("id") for s in self.data["sections"]}
            section_id = f"custom_{uuid.uuid4().hex[:12]}"
            while section_id in existing_ids:
                section_id = f"custom_{uuid.uuid4().hex[:12]}"
            section = {
                "id": section_id,
                "name": name,
                "icon": icon_name,
                "hint": CUSTOM_SECTION_HINT,
                "custom": True,
                "createdAt": stamp,
            }
            self.data["sections"].append(section)
            if section_id not in self.data["sectionOrder"]:
                self.data["sectionOrder"].append(section_id)
            self._save()
            return copy.deepcopy(section)

    def update_section(self, section_id: str, payload: dict) -> dict:
        """重命名自定义板块或更换图标；默认板块与便签内容不受影响。"""
        if not isinstance(payload, dict):
            raise StoreError("板块信息格式不正确")
        with self.lock:
            target = next((s for s in self.data["sections"] if s.get("id") == section_id), None)
            if target is None:
                raise StoreError("这个板块已经不存在了", 404)
            if not target.get("custom"):
                raise StoreError("默认板块暂不支持修改")
            name = target.get("name", "")
            if "name" in payload:
                raw_name = payload.get("name")
                if not isinstance(raw_name, str):
                    raise StoreError("板块名称格式不正确")
                name = re.sub(r"\s+", " ", raw_name).strip()
                if not name:
                    raise StoreError("给这个板块起个名字吧")
                if len(name) > 12:
                    raise StoreError("板块名称最多 12 个字符")
            icon_name = target.get("icon") or "note"
            if "icon" in payload:
                icon_name = payload.get("icon")
                if icon_name not in SECTION_ICONS:
                    raise StoreError("请选择一个可用的板块图标")
            folded = name.casefold()
            if any(
                s.get("id") != section_id and str(s.get("name", "")).strip().casefold() == folded
                for s in self.data["sections"]
            ):
                raise StoreError("已经有同名板块了，换个名字试试")
            target["name"] = name
            target["icon"] = icon_name
            target["updatedAt"] = now_iso()
            self._save()
            return copy.deepcopy(target)

    def delete_section(self, section_id: str) -> dict:
        """删除自定义板块，并一并移除放在其中的便签；默认板块不可删除。"""
        with self.lock:
            target = next((s for s in self.data["sections"] if s.get("id") == section_id), None)
            if target is None:
                raise StoreError("这个板块已经不存在了", 404)
            if not target.get("custom"):
                raise StoreError("默认板块不能删除")
            before_notes = len(self.data["notes"])
            self.data["notes"] = [n for n in self.data["notes"] if n.get("sectionId") != section_id]
            removed_notes = before_notes - len(self.data["notes"])
            self.data["sections"] = [s for s in self.data["sections"] if s.get("id") != section_id]
            self.data["sectionOrder"] = [sid for sid in self.data["sectionOrder"] if sid != section_id]
            self._save()
            return {
                "id": section_id,
                "removedNotes": removed_notes,
                "sectionOrder": list(self.data["sectionOrder"]),
            }

    # --------------------------------------------------------------- attachments
    NA_IMAGE_MAGIC = True  # 仅作为可读标记，实际校验在 _looks_like_image 中

    def save_attachment(self, upload) -> dict:
        if upload is None or not getattr(upload, "filename", ""):
            raise StoreError("没有选择文件")
        original = os.path.basename(upload.filename.replace("\\", "/")).strip() or "未命名文件"
        if len(original) > 160:
            stem, dot, ext_part = original.rpartition(".")
            original = (stem[:120] + dot + ext_part[:20]) if dot else original[:160]
        ext_raw = original.rsplit(".", 1)[-1].lower() if "." in original else ""
        ext_safe = re.sub(r"[^a-z0-9]", "", ext_raw)[:10]
        mime_guess = mimetypes.guess_type(original)[0] or (upload.mimetype or "")
        is_image = ext_raw in IMAGE_EXTS and mime_guess.lower().startswith("image/")
        is_audio = ext_raw in AUDIO_EXTS or mime_guess.lower().startswith("audio/")
        if is_image:
            kind = "image"
        elif is_audio:
            kind = "audio"
        else:
            kind = "file"
        stored_name = f"att_{uuid.uuid4().hex}" + (f".{ext_safe}" if ext_safe else "")
        with self.lock:
            self.attachments_dir.mkdir(parents=True, exist_ok=True)
            destination = self.attachments_dir / stored_name
            upload.save(destination)
            try:
                size = destination.stat().st_size
                if size == 0:
                    raise StoreError("文件内容为空，请重新选择")
                if size > MAX_ATTACHMENT_BYTES:
                    raise StoreError("单个附件不能超过 50MB")
                if kind == "image" and not self._looks_like_image(destination, ext_raw):
                    raise StoreError("这个图片文件似乎已损坏，无法插入")
                if size > 0:
                    mime = mimetypes.guess_type(stored_name)[0] or mime_guess or "application/octet-stream"
            except Exception:
                destination.unlink(missing_ok=True)
                raise
        return {
            "storedName": stored_name,
            "url": f"/attachments/{stored_name}",
            "name": original,
            "size": size,
            "mime": mime,
            "kind": kind,
        }

    def attachment_path(self, stored_name: str) -> Path | None:
        safe = os.path.basename(stored_name or "")
        if not safe or safe != stored_name or not re.match(r"^[A-Za-z0-9_.-]+$", safe):
            return None
        path = self.attachments_dir / safe
        return path if path.is_file() else None

    def media_path(self, filename: str) -> Path | None:
        safe = os.path.basename(filename or "")
        if not safe or safe != filename or not re.match(r"^[A-Za-z0-9_.-]+$", safe):
            return None
        path = self.media_dir / safe
        return path if path.is_file() else None

    def attachment_kind_by_name(self, stored_name: str) -> str:
        path = self.attachment_path(stored_name)
        if path is None:
            return "missing"
        ext = path.suffix.lower().lstrip(".")
        if ext in IMAGE_EXTS:
            return "image"
        if ext in AUDIO_EXTS:
            return "audio"
        return "file"

    def resolve_attachment_for_open(self, stored_name: str) -> Path:
        path = self.attachment_path(stored_name)
        if path is None:
            raise StoreError("附件不存在，可能已在磁盘上被移除", 404)
        return path

    # ------------------------------------------------------------------ storage
    def _dir_size(self, folder: Path) -> tuple[int, int]:
        total = 0
        files = 0
        if not folder.exists():
            return 0, 0
        for item in folder.rglob("*"):
            if item.is_file():
                try:
                    total += item.stat().st_size
                    files += 1
                except OSError:
                    pass
        return total, files

    def storage_stats(self) -> dict:
        with self.lock:
            root = self.root
            data_bytes = 0
            data_files = 0
            for item in root.iterdir():
                if item.is_file():
                    try:
                        size = item.stat().st_size
                    except OSError:
                        continue
                    data_bytes += size
                    data_files += 1
            att_bytes, att_files = self._dir_size(self.attachments_dir)
            media_bytes, media_files = self._dir_size(self.media_dir)
            backup_bytes, backup_files = self._dir_size(self.backups_dir)
            total = data_bytes + att_bytes + media_bytes + backup_bytes
            categories = [
                {"key": "data", "label": "日记与数据", "bytes": data_bytes, "files": data_files},
                {
                    "key": "attachments",
                    "label": "图片、语音与文件",
                    "bytes": att_bytes,
                    "files": att_files,
                },
                {"key": "media", "label": "头像与背景", "bytes": media_bytes, "files": media_files},
                {"key": "backups", "label": "自动备份", "bytes": backup_bytes, "files": backup_files},
            ]
            try:
                disk = shutil.disk_usage(root)
                free_bytes, disk_total = disk.free, disk.total
            except OSError:
                free_bytes, disk_total = None, None
            with_data = self.data["diaries"]
            return {
                "path": str(root),
                "totalBytes": total,
                "totalFiles": data_files + att_files + media_files + backup_files,
                "categories": categories,
                "freeBytes": free_bytes,
                "diskTotalBytes": disk_total,
                "counts": {
                    "diaries": sum(
                        1
                        for d in with_data.values()
                        if d.get("wordCount", 0) > 0 or 'class="embed ' in (d.get("contentHtml") or "")
                    ),
                    "events": len(self.data["events"]),
                    "notes": len(self.data["notes"]),
                    "attachments": att_files,
                },
            }

    def _merge_data(self, current: dict, incoming: dict) -> dict:
        merged = copy.deepcopy(current)
        for date_key, diary in incoming.get("diaries", {}).items():
            if date_key not in merged["diaries"]:
                merged["diaries"][date_key] = copy.deepcopy(diary)
        for date_key, quote in incoming.get("quotes", {}).items():
            if date_key not in merged["quotes"]:
                merged["quotes"][date_key] = copy.deepcopy(quote)
        existing_events = {e.get("id") for e in merged["events"]}
        for event in incoming.get("events", []):
            if event.get("id") not in existing_events:
                merged["events"].append(copy.deepcopy(event))
        existing_notes = {n.get("id") for n in merged["notes"]}
        for note in incoming.get("notes", []):
            if note.get("id") not in existing_notes:
                merged["notes"].append(copy.deepcopy(note))
        return _normalize_data(merged)

    def relocate_storage(self, path_str: str, on_conflict: str | None = None) -> dict:
        if not isinstance(path_str, str) or not path_str.strip():
            raise StoreError("请输入新的存储文件夹路径")
        raw = path_str.strip().strip('"').strip("'")
        candidate = Path(os.path.expandvars(os.path.expanduser(raw)))
        if not candidate.is_absolute():
            raise StoreError("请输入完整的文件夹路径，例如 D:\\朝夕数据")
        try:
            destination = candidate.resolve()
        except OSError as exc:
            raise StoreError(f"无法识别该路径：{exc}")
        if len(str(destination)) > 240:
            raise StoreError("路径过长，请选择更浅一些的文件夹")

        with self.lock:
            current = self.root
            if destination == current:
                return {
                    "ok": True,
                    "unchanged": True,
                    "message": "这里已经是当前的存储位置了",
                    "storage": self.storage_stats(),
                    "data": self.bootstrap_data(),
                }
            if destination.exists() and not destination.is_dir():
                raise StoreError("目标路径是一个文件，请选择一个文件夹")
            try:
                cur_r = current.resolve()
                dest_r = destination.resolve()
            except OSError:
                cur_r, dest_r = current, destination
            if dest_r.is_relative_to(cur_r) or cur_r.is_relative_to(dest_r):
                raise StoreError("新位置不能位于当前存储文件夹内部，也不能包含当前文件夹")

            conflict = (destination / DATA_FILE).exists()
            incoming_data = None
            if conflict:
                incoming_data = self._read_json_file(destination / DATA_FILE)
                if on_conflict != "merge":
                    return {
                        "ok": True,
                        "conflict": True,
                        "path": str(destination),
                        "message": "这个文件夹里已经有一份朝夕数据",
                    }
                if incoming_data is None:
                    raise StoreError("目标位置的朝夕数据文件已损坏，无法安全合并，请换一个文件夹")
                incoming_data = _normalize_data(incoming_data)

            try:
                destination.mkdir(parents=True, exist_ok=True)
                probe = destination / f".zhaoxi_write_test_{uuid.uuid4().hex}"
                probe.write_text("ok", encoding="utf-8")
                probe.unlink(missing_ok=True)
            except OSError as exc:
                raise StoreError(f"无法写入这个文件夹：{exc}")

            final_data = self._merge_data(self.data, incoming_data) if conflict else copy.deepcopy(self.data)
            try:
                for folder_name in ("attachments", "media", "backups"):
                    source_dir = current / folder_name
                    if source_dir.exists():
                        shutil.copytree(source_dir, destination / folder_name, dirs_exist_ok=True)
                tmp = destination / f".{DATA_FILE}.tmp"
                with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps(final_data, ensure_ascii=False, indent=2))
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp, destination / DATA_FILE)
                verified = self._read_json_file(destination / DATA_FILE)
                if verified is None:
                    raise OSError("迁移后的数据校验失败")
            except Exception as exc:
                raise StoreError(f"迁移失败，原数据未受影响：{exc}")

            # 先写指针，再切换内存状态；若指针写入失败则保持原状
            try:
                self._write_config_root(destination)
            except Exception as exc:
                raise StoreError(f"无法保存新的存储位置设置，原位置保持不变：{exc}")

            old_root = current
            self.root = destination
            self.data = _normalize_data(verified)
            self._data_file = destination / DATA_FILE
            try:
                self._ensure_dirs()

                # 清理旧位置里由朝夕管理的条目，绝不删除同目录中用户的其它文件
                old_data_file = old_root / DATA_FILE
                old_data_file.unlink(missing_ok=True)
                for folder_name in ("attachments", "media", "backups"):
                    old_folder = old_root / folder_name
                    if old_folder.is_dir():
                        shutil.rmtree(old_folder)
                for leftover in (".zhaoxi_data.json.tmp",):
                    (old_root / leftover).unlink(missing_ok=True)
            except Exception:
                # 旧文件清理失败不影响新位置使用
                pass

            return {
                "ok": True,
                "conflict": False,
                "merged": bool(conflict),
                "path": str(destination),
                "message": "存储位置已更新",
                "storage": self.storage_stats(),
                "data": self.bootstrap_data(),
            }

    # ------------------------------------------------------------------- search
    @staticmethod
    def _query_date(query: str, today: dt.date) -> dt.date | None:
        patterns = [
            re.compile(r"^(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})\s*日?$"),
            re.compile(r"^(\d{4})(\d{2})(\d{2})$"),
        ]
        for pattern in patterns:
            m = pattern.match(query)
            if m:
                try:
                    return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                except ValueError:
                    return None
        m = re.match(r"^(\d{1,2})\s*[-/.月]\s*(\d{1,2})\s*日?$", query)
        if m:
            month, day_num = int(m.group(1)), int(m.group(2))
            for year in (today.year, today.year + 1):
                try:
                    candidate = dt.date(year, month, day_num)
                except ValueError:
                    continue
                if year == today.year and (today - candidate).days > 30:
                    continue
                return candidate
        return None

    @staticmethod
    def _snippet(text: str, query: str, width: int = 36) -> str:
        clean = re.sub(r"\s+", " ", text or "").strip()
        if not clean:
            return ""
        lower, q = clean.lower(), query.lower()
        idx = lower.find(q)
        if idx < 0:
            return clean[:width] + ("…" if len(clean) > width else "")
        start = max(0, idx - 12)
        end = min(len(clean), start + width)
        start = max(0, end - width)
        return ("…" if start > 0 else "") + clean[start:end] + ("…" if end < len(clean) else "")

    def search(self, query: str, today_str: str | None = None) -> list[dict]:
        q = (query or "").strip()
        if not q:
            return []
        if len(q) > 80:
            q = q[:80]
        try:
            today = dt.date.fromisoformat(today_str) if today_str else today_local()
        except ValueError:
            today = today_local()
        today = max(dt.date(MIN_YEAR, 1, 1), min(dt.date(MAX_YEAR, 12, 31), today))

        with self.lock:
            data = copy.deepcopy(self.data)

        diaries = data["diaries"]
        events = data["events"]
        notes = data["notes"]
        entries: dict[str, dict] = {}

        def fmt_label(day: dt.date) -> str:
            return f"{day.year}年{day.month}月{day.day}日 · 周{WEEKDAY_CN[day.weekday()]}"

        def ensure(day: dt.date, sources: list[str] | None = None) -> dict:
            key = day.isoformat()
            if key not in entries:
                info = festival_info(day) if MIN_YEAR <= day.year <= MAX_YEAR else {}
                entries[key] = {
                    "date": key,
                    "label": fmt_label(day),
                    "year": day.year,
                    "weekday": day.weekday(),
                    "festival": info.get("festival"),
                    "lunar": info.get("lunar", ""),
                    "sources": [],
                    "snippet": "",
                    "hasContent": False,
                }
            entry = entries[key]
            for src in sources or []:
                if src not in entry["sources"]:
                    entry["sources"].append(src)
            return entry

        exact_day = self._query_date(q, today)
        if exact_day is not None and not (MIN_YEAR <= exact_day.year <= MAX_YEAR):
            exact_day = None

        exact_entry = None
        if exact_day is not None:
            exact_entry = ensure(exact_day, ["日期"])
            info = festival_info(exact_day)
            if info.get("festival"):
                exact_entry["sources"].append("节日") if "节日" not in exact_entry["sources"] else None
            diary = diaries.get(exact_day.isoformat())
            if diary:
                exact_entry["snippet"] = self._snippet(diary.get("contentText", ""), q, 44)
                exact_entry["hasContent"] = True
                if "日记" not in exact_entry["sources"]:
                    exact_entry["sources"].append("日记")
            else:
                day_events = [e for e in events if e.get("date") == exact_day.isoformat()]
                day_notes = [n for n in notes if n.get("date") == exact_day.isoformat()]
                if day_events:
                    exact_entry["snippet"] = "日程：" + "、".join(e.get("title", "") for e in day_events[:2])
                    exact_entry["hasContent"] = True
                    exact_entry["sources"].append("日程")
                elif day_notes:
                    exact_entry["snippet"] = self._snippet(day_notes[0].get("content", ""), q, 44)
                    exact_entry["hasContent"] = True
                    exact_entry["sources"].append("便签")
                else:
                    exact_entry["snippet"] = (
                        f"节日 · {info.get('festival')}" if info.get("festival") else f"农历 {info.get('lunar', '')}".strip()
                    )

        # 节日 / 农历关键词：扫描前后三年，按离今天由近到远
        date_hits: list[tuple[int, str]] = []
        if exact_day is None:
            q_lower = q.lower()
            candidates: list[tuple[int, dt.date]] = []
            for year in range(max(MIN_YEAR, today.year - 3), min(MAX_YEAR, today.year + 3) + 1):
                try:
                    year_map = get_year_calendar(year)
                except Exception:
                    continue
                for iso, info in year_map.items():
                    festival = info.get("festival") or ""
                    lunar = info.get("lunar") or ""
                    if (festival and q_lower in festival.lower()) or (
                        len(q) >= 2 and q_lower in lunar.lower()
                    ):
                        day = dt.date.fromisoformat(iso)
                        candidates.append((abs((day - today).days), day))
            candidates.sort(key=lambda item: (item[0], item[1]))
            for _, day in candidates[:4]:
                entry = ensure(day, ["日期"] + (["节日"] if festival_info(day).get("festival") else []))
                diary = diaries.get(day.isoformat())
                if diary:
                    entry["snippet"] = self._snippet(diary.get("contentText", ""), q, 40)
                    entry["hasContent"] = True
                    if "日记" not in entry["sources"]:
                        entry["sources"].append("日记")
                else:
                    entry["snippet"] = (
                        f"节日 · {entry['festival']}" if entry["festival"] else f"农历 {entry['lunar']}"
                    )
                date_hits.append((abs((day - today).days), day.isoformat()))

        content_dates: list[str] = []
        q_lower = q.lower()

        def merge_content(day: dt.date, src: str, snippet: str) -> None:
            entry = ensure(day, [src])
            key = day.isoformat()
            if not entry["hasContent"]:
                entry["snippet"] = snippet
                entry["hasContent"] = True
            if key not in content_dates and key not in {d for _, d in date_hits}:
                content_dates.append(key)

        # 日记
        for date_key in sorted(diaries.keys(), reverse=True):
            diary = diaries[date_key]
            text = diary.get("contentText", "")
            if q_lower in text.lower():
                try:
                    day = dt.date.fromisoformat(date_key)
                except ValueError:
                    continue
                merge_content(day, "日记", self._snippet(text, q, 40))

        # 日程
        for event in sorted(events, key=lambda e: e.get("date", ""), reverse=True):
            haystack = f"{event.get('title', '')} {event.get('note', '')}"
            if q_lower in haystack.lower():
                try:
                    day = dt.date.fromisoformat(event.get("date", ""))
                except ValueError:
                    continue
                time_prefix = f"{event.get('time')} " if event.get("time") else ""
                merge_content(day, "日程", f"{time_prefix}{event.get('title', '')}")

        # 便签
        for note in sorted(notes, key=lambda n: n.get("date", ""), reverse=True):
            haystack = f"{note.get('title', '')} {note.get('content', '')}"
            if q_lower in haystack.lower():
                try:
                    day = dt.date.fromisoformat(note.get("date", ""))
                except ValueError:
                    continue
                prefix = f"{note.get('title')} · " if note.get("title") else ""
                merge_content(day, "便签", self._snippet(prefix + note.get("content", ""), q, 40))

        ordered: list[str] = []
        if exact_entry is not None:
            ordered.append(exact_entry["date"])
        date_hits.sort(key=lambda item: item[0])
        for _, key in date_hits:
            if key not in ordered:
                ordered.append(key)
        for key in content_dates:
            if key not in ordered:
                ordered.append(key)

        results = []
        for key in ordered[:9]:
            entry = entries[key]
            results.append(
                {
                    "date": entry["date"],
                    "label": entry["label"],
                    "year": entry["year"],
                    "weekday": entry["weekday"],
                    "festival": entry["festival"],
                    "lunar": entry["lunar"],
                    "sources": entry["sources"],
                    "snippet": entry["snippet"],
                }
            )
        return results

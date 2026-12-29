"""朝夕的本地 HTTP 服务（Flask）。仅绑定 127.0.0.1，所有接口只在本机可访问。"""

from __future__ import annotations

import datetime as dt
import io
import mimetypes
import os
import subprocess
import sys
import traceback
from pathlib import Path

from flask import Flask, jsonify, request, send_file, send_from_directory
from werkzeug.exceptions import HTTPException

from . import __version__
from .calendar_data import MAX_YEAR, MIN_YEAR, get_year_calendar
from .store import Store, StoreError, now_local, today_local

APP_BUILD = "拾光 · Glean"


def _open_with_system(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def create_app(store: Store, static_dir: str | Path, bridge=None) -> Flask:
    static_path = Path(static_dir).resolve()
    # 页面在 frontend/index.html，静态资源在 frontend/static/ 下；Flask 的 /static 路由应指向后者。
    app = Flask(__name__, static_folder=str(static_path / "static"), static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
    app.config["JSON_AS_ASCII"] = False
    app.json.ensure_ascii = False
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.extensions["zhaoxi_store"] = store
    app.extensions["zhaoxi_bridge"] = bridge

    # ------------------------------------------------------------- middleware
    @app.after_request
    def _headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
            "style-src 'self' 'unsafe-inline'; font-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'",
        )
        if request.path == "/" or request.path.startswith("/api/") or request.path.startswith("/attachments/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def body() -> dict:
        data = request.get_json(silent=True)
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise StoreError("请求格式不正确")
        return data

    def log_exception(exc: Exception) -> None:
        try:
            with open(store.log_path, "a", encoding="utf-8") as fh:
                fh.write(f"\n[{now_local().isoformat()}] {request.method} {request.path}\n")
                fh.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
        except Exception:
            pass

    def system_state() -> dict:
        bridge = app.extensions.get("zhaoxi_bridge")
        if bridge is not None and callable(getattr(bridge, "system_state", None)):
            return bridge.system_state()
        return {
            "desktop": False,
            "trayAvailable": False,
            "trayEnabled": bool(store.settings.get("trayEnabled", True)),
            "autoStartSupported": False,
            "autoStart": False,
        }

    def refresh_tray() -> None:
        """在日记或日程变化后，同步托盘图标的徽标、提示文字与菜单。"""
        bridge = app.extensions.get("zhaoxi_bridge")
        refresher = getattr(bridge, "refresh_tray_status", None)
        if callable(refresher):
            try:
                refresher()
            except Exception:
                pass

    # ---------------------------------------------------------- error handlers
    @app.errorhandler(StoreError)
    def _store_error(exc: StoreError):
        return jsonify({"ok": False, "error": exc.message}), exc.status

    @app.errorhandler(413)
    def _too_large(_exc):
        return jsonify({"ok": False, "error": "文件过大：单个文件不能超过 50MB，请压缩或分次插入"}), 413

    @app.errorhandler(404)
    def _not_found(_exc):
        if request.path.startswith("/api/") or request.path.startswith("/attachments/") or request.path.startswith("/media/"):
            return jsonify({"ok": False, "error": "没有找到请求的资源"}), 404
        return jsonify({"ok": False, "error": "页面不存在"}), 404

    @app.errorhandler(405)
    def _not_allowed(_exc):
        return jsonify({"ok": False, "error": "不支持该请求方式"}), 405

    @app.errorhandler(Exception)
    def _unexpected(exc: Exception):
        if isinstance(exc, HTTPException):
            return exc
        log_exception(exc)
        return jsonify({"ok": False, "error": "朝夕遇到了一点内部问题，已记录到日志；你的数据不会因此丢失"}), 500

    # ------------------------------------------------------------------ pages
    @app.get("/")
    def index():
        return send_from_directory(static_path, "index.html")

    @app.get("/favicon.ico")
    def favicon():
        icon = static_path / "favicon.ico"
        if icon.exists():
            return send_file(icon)
        return ("", 204)

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "app": "朝夕", "version": __version__, "time": now_local().isoformat()})

    @app.get("/api/bootstrap")
    def bootstrap():
        return jsonify(
            {
                "ok": True,
                "app": "朝夕",
                "version": __version__,
                "build": APP_BUILD,
                "beta": False,
                "today": today_local().isoformat(),
                "serverTime": now_local().isoformat(),
                "minYear": MIN_YEAR,
                "maxYear": MAX_YEAR,
                "system": system_state(),
                "data": store.bootstrap_data(),
            }
        )

    @app.get("/api/calendar/<int:year>")
    def calendar(year: int):
        if not (MIN_YEAR <= year <= MAX_YEAR):
            raise StoreError(f"仅支持 {MIN_YEAR}–{MAX_YEAR} 年")
        return jsonify({"ok": True, "year": year, "days": get_year_calendar(year)})

    # --------------------------------------------------------------- settings
    @app.post("/api/settings")
    def update_settings():
        settings = store.update_settings(body())
        return jsonify({"ok": True, "settings": settings})

    @app.post("/api/settings/avatar")
    def upload_avatar():
        settings = store.save_image_upload(request.files.get("file"), "avatar")
        return jsonify({"ok": True, "settings": settings})

    @app.delete("/api/settings/avatar")
    def reset_avatar():
        return jsonify({"ok": True, "settings": store.reset_avatar()})

    @app.post("/api/settings/background")
    def upload_background():
        settings = store.save_image_upload(request.files.get("file"), "background")
        return jsonify({"ok": True, "settings": settings})

    @app.delete("/api/settings/background")
    def remove_background():
        return jsonify({"ok": True, "settings": store.remove_background()})

    # ----------------------------------------------------------------- diaries
    @app.put("/api/diaries/<date_str>")
    def save_diary(date_str: str):
        result = store.save_diary(date_str, body())
        refresh_tray()
        return jsonify({"ok": True, **result})

    @app.put("/api/quotes/<date_str>")
    def save_quote(date_str: str):
        result = store.set_quote(date_str, body())
        return jsonify({"ok": True, **result})

    # ------------------------------------------------------------------ events
    @app.post("/api/events")
    def create_event():
        event = store.create_event(body())
        refresh_tray()
        return jsonify({"ok": True, "event": event})

    @app.put("/api/events/<event_id>")
    def update_event(event_id: str):
        event = store.update_event(event_id, body())
        refresh_tray()
        return jsonify({"ok": True, "event": event})

    @app.delete("/api/events/<event_id>")
    def delete_event(event_id: str):
        store.delete_event(event_id)
        refresh_tray()
        return jsonify({"ok": True})

    # ------------------------------------------------------------------- notes
    @app.post("/api/notes")
    def create_note():
        return jsonify({"ok": True, "note": store.create_note(body())})

    @app.put("/api/notes/<note_id>")
    def update_note(note_id: str):
        return jsonify({"ok": True, "note": store.update_note(note_id, body())})

    @app.delete("/api/notes/<note_id>")
    def delete_note(note_id: str):
        store.delete_note(note_id)
        return jsonify({"ok": True})

    @app.post("/api/sections")
    def create_section():
        section = store.create_section(body())
        return jsonify({"ok": True, "section": section, "sectionOrder": list(store.data["sectionOrder"])})

    @app.put("/api/sections/<section_id>")
    def update_section(section_id: str):
        section = store.update_section(section_id, body())
        return jsonify({"ok": True, "section": section, "sectionOrder": list(store.data["sectionOrder"])})

    @app.delete("/api/sections/<section_id>")
    def delete_section(section_id: str):
        result = store.delete_section(section_id)
        return jsonify({"ok": True, **result})

    @app.put("/api/sections/order")
    def reorder_sections():
        payload = body()
        if "order" not in payload:
            raise StoreError("缺少板块顺序")
        order = store.reorder_sections(payload["order"])
        return jsonify({"ok": True, "sectionOrder": order})

    # -------------------------------------------------------------- attachments
    @app.post("/api/attachments")
    def upload_attachment():
        attachment = store.save_attachment(request.files.get("file"))
        return jsonify({"ok": True, "attachment": attachment})

    @app.post("/api/attachments/<stored_name>/open")
    def open_attachment(stored_name: str):
        path = store.resolve_attachment_for_open(stored_name)
        try:
            _open_with_system(path)
        except Exception as exc:
            raise StoreError(f"无法调用系统程序打开这个文件：{exc}")
        return jsonify({"ok": True})

    @app.get("/attachments/<stored_name>")
    def serve_attachment(stored_name: str):
        path = store.attachment_path(stored_name)
        if path is None:
            raise StoreError("附件不存在，可能已在磁盘上被移除", 404)
        kind = store.attachment_kind_by_name(stored_name)
        if kind in ("image", "audio"):
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            return send_file(path, mimetype=mime, conditional=True, as_attachment=False, max_age=3600)
        return send_file(
            path,
            mimetype="application/octet-stream",
            as_attachment=True,
            download_name=path.name,
            conditional=True,
        )

    @app.get("/media/<filename>")
    def serve_media(filename: str):
        path = store.media_path(filename)
        if path is None:
            raise StoreError("图片不存在", 404)
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return send_file(path, mimetype=mime, conditional=True, max_age=3600)

    # ------------------------------------------------------------------ storage
    @app.get("/api/storage")
    def get_storage():
        return jsonify({"ok": True, "storage": store.storage_stats()})

    @app.post("/api/storage/relocate")
    def relocate_storage():
        payload = body()
        conflict = payload.get("onConflict")
        result = store.relocate_storage(payload.get("path"), conflict)
        return jsonify(result)

    @app.post("/api/storage/open-folder")
    def open_storage_folder():
        try:
            store.root.mkdir(parents=True, exist_ok=True)
            _open_with_system(store.root)
        except Exception as exc:
            raise StoreError(f"无法打开文件夹：{exc}")
        return jsonify({"ok": True})

    @app.post("/api/system/pick-folder")
    def pick_folder():
        bridge = app.extensions.get("zhaoxi_bridge")
        picker = getattr(bridge, "pick_folder", None)
        if not callable(picker):
            return jsonify({"ok": False, "supported": False, "error": "当前环境不支持系统文件夹选择，请直接粘贴路径"})
        try:
            picked = picker()
        except Exception as exc:
            return jsonify({"ok": False, "supported": True, "error": f"无法打开文件夹选择器：{exc}"})
        return jsonify({"ok": True, "supported": True, "path": picked})

    @app.get("/api/system/info")
    def system_info():
        return jsonify({"ok": True, "system": system_state()})

    @app.post("/api/system/settings")
    def update_system_settings():
        payload = body()
        bridge = app.extensions.get("zhaoxi_bridge")
        if "trayEnabled" in payload:
            value = payload.get("trayEnabled")
            if not isinstance(value, bool):
                raise StoreError("trayEnabled 必须是布尔值")
            if bridge is None or not callable(getattr(bridge, "apply_tray_enabled", None)):
                raise StoreError("系统托盘常驻仅在朝夕桌面版中可用", 400)
            try:
                bridge.apply_tray_enabled(value)
            except RuntimeError as exc:
                raise StoreError(str(exc), 400)
        if "autoStart" in payload:
            value = payload.get("autoStart")
            if not isinstance(value, bool):
                raise StoreError("autoStart 必须是布尔值")
            if bridge is None or not callable(getattr(bridge, "apply_autostart", None)):
                raise StoreError("开机自启动仅在朝夕桌面版中可用", 400)
            try:
                bridge.apply_autostart(value)
            except RuntimeError as exc:
                raise StoreError(str(exc), 400)
        if "trayEnabled" not in payload and "autoStart" not in payload:
            raise StoreError("缺少要更新的系统设置")
        refresh_tray()
        return jsonify({"ok": True, "system": system_state()})

    @app.post("/api/system/tray-refresh")
    def system_tray_refresh():
        bridge = app.extensions.get("zhaoxi_bridge")
        refresher = getattr(bridge, "refresh_tray_status", None)
        if not callable(refresher):
            return jsonify({"ok": True, "supported": False})
        try:
            summary = refresher()
        except Exception as exc:
            raise StoreError(f"托盘状态刷新失败：{exc}", 500)
        return jsonify({"ok": True, "supported": True, "summary": summary})

    # ------------------------------------------------------------------- export
    @app.get("/api/export/word")
    def export_word():
        from .exporter import build_export_bundle

        start = (request.args.get("start") or "").strip() or None
        end = (request.args.get("end") or "").strip() or None
        package_audio = request.args.get("audio", "1").strip().lower() in ("1", "true", "yes", "on")
        try:
            bundle = build_export_bundle(store, start_date=start, end_date=end, package_audio=package_audio)
        except ValueError as exc:
            raise StoreError(str(exc) or "日期范围不正确", 400)
        except Exception as exc:
            log_exception(exc)
            raise StoreError(f"Word 文档生成失败：{exc}", 500)
        is_zip = bundle.get("kind") == "zip"
        filename = bundle.get("filename") or f"朝夕日记_{now_local().strftime('%Y-%m-%d')}.{'zip' if is_zip else 'docx'}"
        return send_file(
            io.BytesIO(bundle["data"]),
            mimetype="application/zip" if is_zip else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            as_attachment=True,
            download_name=filename,
            max_age=0,
            etag=False,
        )

    # ------------------------------------------------------------------- search
    @app.get("/api/search")
    def search():
        results = store.search(request.args.get("q", ""), request.args.get("today"))
        return jsonify({"ok": True, "results": results})

    return app

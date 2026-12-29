"""朝夕 —— Windows 桌面应用入口。

用法：
    pythonw app.py                启动桌面窗口（默认）
    python app.py --no-window     只启动本地服务，便于开发与自动化测试
    python app.py --version       查看版本
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# 随应用分发的 lunardate 优先于系统 site-packages
_vendor = BASE_DIR / "vendor"
if _vendor.is_dir():
    if str(_vendor) not in sys.path:
        sys.path.insert(1, str(_vendor))
elif (BASE_DIR.parent / "vendor").is_dir():
    sys.path.insert(1, str(BASE_DIR.parent / "vendor"))

from backend import __version__  # noqa: E402


def _ensure_std_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _frontend_dir() -> Path:
    candidates = [BASE_DIR / "frontend", BASE_DIR.parent / "frontend", Path(__file__).resolve().parent / "frontend"]
    for candidate in candidates:
        if (candidate / "index.html").exists():
            return candidate.resolve()
    raise FileNotFoundError("找不到前端资源目录 frontend/index.html")


def _fatal(title: str, message: str) -> None:
    print(f"[{title}] {message}", file=sys.stderr)
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
        except Exception:
            pass


def _initial_window_size() -> tuple[int, int]:
    """按桌面可用工作区决定初始大小，避免在 1366×768 等小屏上窗口超出屏幕。"""
    width, height = 1480, 940
    if sys.platform.startswith("win"):
        try:
            import ctypes
            from ctypes import wintypes

            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                work_w = int(rect.right - rect.left)
                work_h = int(rect.bottom - rect.top)
                if work_w > 0 and work_h > 0:
                    width = max(1080, min(1480, work_w))
                    height = max(680, min(940, work_h))
        except Exception:
            pass
    return width, height


def main(argv: list[str] | None = None) -> int:
    _ensure_std_streams()
    parser = argparse.ArgumentParser(prog="朝夕", description="朝夕（Windows 桌面应用）")
    parser.add_argument("--no-window", action="store_true", help="只启动本地服务，不创建桌面窗口")
    parser.add_argument("--port", type=int, default=0, help="本地服务端口，默认自动选择空闲端口")
    parser.add_argument("--debug", action="store_true", help="打开 WebView 调试模式（F12）")
    parser.add_argument("--data-dir", default=None, help="指定数据目录（默认在“文档/朝夕”）")
    parser.add_argument("--config-dir", default=None, help="指定配置目录（调试用）")
    parser.add_argument("--open-browser", action="store_true", help="配合 --no-window 自动打开系统浏览器")
    parser.add_argument("--autostart", action="store_true", help="由开机启动项自动拉起：托盘常驻开启时静默进入托盘")
    parser.add_argument("--version", action="store_true", help="显示版本号")
    args = parser.parse_args(argv)

    if args.version:
        print(f"朝夕 v{__version__}（{'测试版' if '-' in __version__ else '正式版'}）")
        return 0

    try:
        from backend.server import create_app
        from backend.store import Store
        from werkzeug.serving import make_server
    except Exception as exc:  # 依赖缺失
        _fatal("朝夕无法启动", f"缺少运行依赖或程序文件不完整：{exc}")
        return 2

    try:
        static_dir = _frontend_dir()
        store = Store(config_dir=args.config_dir or None, data_dir=args.data_dir or None)
    except Exception as exc:
        _fatal("朝夕无法启动", f"初始化数据目录失败：{exc}")
        return 3
    logging.basicConfig(
        filename=str(store.log_path),
        level=logging.INFO,
        encoding="utf-8",
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    bridge = None
    if not args.no_window:
        from backend.desktop import DesktopBridge

        bridge = DesktopBridge(store, icon_path=str(static_dir / "static" / "assets" / "icon.ico"))
    app = create_app(store, static_dir, bridge=bridge)
    try:
        server = make_server("127.0.0.1", args.port, app, threaded=True)
    except Exception as exc:
        _fatal("朝夕无法启动", f"无法启动本地服务：{exc}")
        return 4
    port = server.server_port
    url = f"http://127.0.0.1:{port}/"
    server_thread = threading.Thread(target=server.serve_forever, name="zhaoxi-http", daemon=True)
    server_thread.start()

    if args.no_window:
        print(f"朝夕 v{__version__} 已启动：{url}")
        print(f"数据目录：{store.root}")
        if args.open_browser:
            webbrowser.open(url)
        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("正在关闭朝夕…")
        finally:
            server.shutdown()
        return 0

    try:
        import webview

        win_w, win_h = _initial_window_size()
        theme = store.settings.get("theme", "light")
        if theme == "dark":
            bg = "#101418"
        elif theme == "custom":
            bg = "#d8cfbf"
        else:
            bg = "#F4EFE5"
        start_hidden = bool(
            args.autostart
            and store.settings.get("trayEnabled", True)
            and bridge is not None
            and bridge.tray_available()
        )
        window = webview.create_window(
            "朝夕",
            url,
            width=win_w,
            height=win_h,
            min_size=(1080, 680),
            background_color=bg,
            js_api=bridge,
            text_select=True,
            frameless=True,
            easy_drag=False,
            shadow=True,
            hidden=start_hidden,
        )
        if bridge is not None:
            bridge.attach(window, start_hidden=start_hidden)

        kwargs = dict(
            gui="edgechromium",
            debug=args.debug,
            private_mode=False,
            storage_path=str(store.config_dir / "webview"),
        )
        icon = static_dir / "static" / "assets" / "icon.ico"
        if icon.exists():
            kwargs["icon"] = str(icon)
        try:
            webview.start(**kwargs)
        except TypeError:
            # 兼容不同 pywebview 版本的参数差异
            for optional in ("icon", "storage_path"):
                kwargs.pop(optional, None)
            webview.start(**kwargs)
    except Exception as exc:
        try:
            with open(store.log_path, "a", encoding="utf-8") as fh:
                import traceback

                fh.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] desktop startup error\n")
                fh.write(traceback.format_exc())
        except Exception:
            pass
        _fatal("朝夕无法启动", f"创建桌面窗口失败：{exc}\n\n可尝试运行 `python app.py --no-window --open-browser` 在浏览器中使用。")
        server.shutdown()
        return 5

    if bridge is not None:
        bridge.shutdown()
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

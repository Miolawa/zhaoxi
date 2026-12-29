"""朝夕桌面端原生桥接：无边框窗口、系统托盘、开机启动与原生导出对话框。

浏览器（--no-window）模式下不会创建 DesktopBridge，前端会自动降级。
"""

from __future__ import annotations

import copy
import ctypes
import logging
import os
import re
import sys
import threading
import time
from pathlib import Path

from . import autostart
from .store import today_local

log = logging.getLogger("zhaoxi.desktop")

# Win32 常量
WM_NCLBUTTONDOWN = 0x00A1
WM_CLOSE = 0x0010
HTCAPTION = 2
HTLEFT, HTRIGHT, HTTOP, HTTOPLEFT, HTTOPRIGHT, HTBOTTOM, HTBOTTOMLEFT, HTBOTTOMRIGHT = range(10, 18)
HT_MAP = {
    "w": HTLEFT,
    "e": HTRIGHT,
    "n": HTTOP,
    "nw": HTTOPLEFT,
    "ne": HTTOPRIGHT,
    "s": HTBOTTOM,
    "sw": HTBOTTOMLEFT,
    "se": HTBOTTOMRIGHT,
}


def _user32():
    if not sys.platform.startswith("win"):
        return None
    try:
        u = ctypes.windll.user32
        u.SendMessageW.restype = ctypes.c_ssize_t
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        u.ReleaseCapture.restype = ctypes.c_bool
        u.IsZoomed.argtypes = [ctypes.c_void_p]
        u.IsZoomed.restype = ctypes.c_bool
        u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        return u
    except Exception:
        return None


def build_tray_status(store, today: str | None = None) -> dict:
    """计算托盘提示：今日未完成待办数 + 今日日记是否还未落笔（未读）。"""
    day = today or today_local().isoformat()
    with store.lock:
        events = copy.deepcopy(store.data.get("events", []))
        diary_today = (store.data.get("diaries") or {}).get(day)
    pending = sum(1 for ev in events if isinstance(ev, dict) and ev.get("date") == day and not ev.get("done"))
    unread = 0 if diary_today else 1
    if pending and unread:
        tooltip = f"朝夕 · 待办 {pending} 项 · 今日有 1 页未读"
        detail = f"还有 {pending} 项待办，今天这一页也还没落笔。单击托盘图标回来看看。"
    elif pending:
        tooltip = f"朝夕 · 今日待办 {pending} 项未完成"
        detail = f"今天还有 {pending} 项待办未完成。单击托盘图标回来看看。"
    elif unread:
        tooltip = "朝夕 · 今日有 1 页未读（还没落笔）"
        detail = "今天这一页还没落笔。单击托盘图标，回来写下几行。"
    else:
        tooltip = "朝夕 · 今日已落笔，待办已清空"
        detail = "今天已落笔，待办也清空啦。单击托盘图标就能回来。"
    return {
        "today": day,
        "pendingTodos": pending,
        "unreadToday": unread,
        "badge": pending + unread,
        "tooltip": tooltip,
        "todoLabel": f"今日待办：{pending} 项未完成" if pending else "今日待办：已全部完成",
        "diaryLabel": "今日日记：还未落笔（1 页未读）" if unread else "今日日记：已落笔，无未读",
        "trayNotice": detail,
    }


def build_tray_badge(base_image, pending: int = 0, unread: int = 0):
    """在应用图标右下角叠加未读/待办数字徽标；没有提示时原样返回。"""
    total = max(0, int(pending)) + max(0, int(unread))
    if total <= 0:
        return base_image.copy()
    try:
        from PIL import ImageDraw, ImageFont

        image = base_image.convert("RGBA").copy()
        w, h = image.size
        draw = ImageDraw.Draw(image)
        d = int(min(w, h) * 0.46)
        x1, y1 = w - 1, h - 1
        x0, y0 = x1 - d, y1 - d
        ring = max(2, int(d * 0.10))
        draw.ellipse((x0 - ring, y0 - ring, x1 + ring, y1 + ring), fill=(255, 252, 246, 255))
        fill = (198, 86, 58, 255) if int(pending) > 0 else (63, 124, 103, 255)
        draw.ellipse((x0, y0, x1, y1), fill=fill)
        label = "99+" if total > 99 else str(total)
        font = None
        font_size = int(d * (0.62 if len(label) == 1 else 0.48 if len(label) == 2 else 0.38))
        for candidate in ("segoeuib.ttf", "arialbd.ttf", "msyhbd.ttc"):
            try:
                font = ImageFont.truetype(candidate, max(8, font_size))
                break
            except Exception:
                continue
        if font is None:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((x0 + (d - tw) / 2 - bbox[0], y0 + (d - th) / 2 - bbox[1]), label, font=font, fill=(255, 255, 255, 255))
        return image
    except Exception as exc:
        log.debug("托盘徽标绘制失败: %s", exc)
        return base_image.copy()


class TrayController:
    """pystray 封装：独立线程运行，可反复启停。"""

    def __init__(
        self,
        icon_path: str,
        tooltip: str,
        on_open,
        on_quit,
        is_autostart,
        on_toggle_autostart,
    ) -> None:
        self.icon_path = str(icon_path)
        self.tooltip = tooltip
        self._on_open = on_open
        self._on_quit = on_quit
        self._is_autostart = is_autostart
        self._on_toggle_autostart = on_toggle_autostart
        self._icon = None
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._lock = threading.Lock()
        self._running = False
        self._base_image = None
        self._pending = 0
        self._unread = 0
        self._status = {
            "pendingTodos": 0,
            "unreadToday": 0,
            "badge": 0,
            "tooltip": tooltip,
            "todoLabel": "今日待办：加载中…",
            "diaryLabel": "今日日记：加载中…",
        }

    @property
    def running(self) -> bool:
        return self._running

    def _load_image(self):
        from PIL import Image

        path = Path(self.icon_path)
        if not path.exists():
            for name in ("icon-256.png", "icon.ico"):
                candidate = path.with_name(name)
                if candidate.exists():
                    path = candidate
                    break
        img = Image.open(path)
        return img.convert("RGBA")

    def start(self) -> bool:
        if self._running and self._icon is not None:
            return True
        try:
            import pystray
            from pystray import Menu, MenuItem
        except Exception as exc:
            log.warning("pystray 不可用: %s", exc)
            return False
        try:
            image = self._load_image()
            self._base_image = image
        except Exception as exc:
            log.warning("托盘图标读取失败: %s", exc)
            return False

        def safe(fn):
            def handler(icon=None, item=None):
                try:
                    fn()
                except Exception:
                    log.exception("托盘菜单操作失败")

            return handler

        def toggle_autostart(icon=None, item=None):
            try:
                self._on_toggle_autostart(not bool(self._is_autostart()))
                self._refresh_menu()
            except Exception:
                log.exception("托盘切换开机自启动失败")

        menu = Menu(
            MenuItem(lambda item: self._status.get("todoLabel") or "今日待办", None, enabled=False),
            MenuItem(lambda item: self._status.get("diaryLabel") or "今日日记", None, enabled=False),
            Menu.SEPARATOR,
            MenuItem("打开朝夕", safe(self._on_open), default=True),
            MenuItem("开机自启动", toggle_autostart, checked=lambda item: bool(self._is_autostart())),
            Menu.SEPARATOR,
            MenuItem("退出朝夕", safe(self._on_quit)),
        )
        badged = build_tray_badge(image, self._pending, self._unread)
        icon = pystray.Icon("Zhaoxi", badged, self._status.get("tooltip") or self.tooltip, menu)
        self._icon = icon
        self._ready.clear()
        with self._lock:
            self._running = True
        self._thread = threading.Thread(target=self._run, name="zhaoxi-tray", daemon=True)
        self._thread.start()
        self._ready.wait(3.0)
        if not self._ready.is_set():
            # 某些 pystray 版本不会调用 setup，只要线程还活着仍视为已启动
            self._running = bool(self._thread.is_alive())
        return self._running

    def _run(self) -> None:
        icon = self._icon
        if icon is None:
            self._running = False
            return
        try:
            icon.run(setup=self._setup)
        except Exception:
            log.exception("系统托盘运行失败")
            self._running = False
            self._ready.set()

    def _setup(self, icon=None) -> None:
        try:
            if icon is not None:
                icon.visible = True
        except Exception:
            pass
        self._running = True
        self._ready.set()

    def _refresh_menu(self) -> None:
        icon = self._icon
        if icon is not None:
            try:
                icon.update_menu()
            except Exception:
                pass

    def notify(self, title: str, message: str) -> None:
        icon = self._icon
        if icon is None or not self._running:
            return
        try:
            icon.notify(message, title)
        except Exception as exc:
            log.debug("托盘通知不可用: %s", exc)

    def stop(self) -> None:
        icon = self._icon
        self._running = False
        self._icon = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                log.debug("停止托盘图标时忽略异常", exc_info=True)

    def refresh(self) -> None:
        self._refresh_menu()

    def update_status(self, summary: dict | None) -> None:
        """更新徽标、tooltip 与菜单里的今日待办/未读提示。"""
        if not isinstance(summary, dict):
            return
        self._status = dict(summary)
        self._pending = max(0, int(summary.get("pendingTodos") or 0))
        self._unread = max(0, int(summary.get("unreadToday") or 0))
        icon = self._icon
        if icon is None:
            return
        try:
            base = self._base_image if self._base_image is not None else self._load_image()
            if self._base_image is None:
                self._base_image = base
            icon.icon = build_tray_badge(base, self._pending, self._unread)
            icon.title = (summary.get("tooltip") or "朝夕")[:127]
            icon.update_menu()
        except Exception:
            log.debug("更新托盘提示失败", exc_info=True)


class DesktopBridge:
    """暴露给前端 js_api 的桌面能力。所有实例属性必须以下划线开头。

    pywebview 注入 js_api 时会递归遍历公开属性；把原生窗口存成公开属性可能
    顺着 WinForms 的 AccessibilityObject 无限递归。因此这里只存放私有引用，
    对外只暴露方法。
    """

    def __init__(self, store, icon_path: str | None = None) -> None:
        self._window = None
        self._last_dir = str(Path.home())
        self._store = store
        self._icon_path = str(icon_path) if icon_path else ""
        self._quitting = False
        self._tray: TrayController | None = None
        self._start_hidden = False
        self._closing_hooked = False
        self._shown_hooked = False

    # ------------------------------------------------------------------ 窗口生命周期
    def attach(self, window, start_hidden: bool = False) -> None:
        self._window = window
        self._start_hidden = bool(start_hidden)
        if not self._closing_hooked:
            window.events.closing += self._on_closing
            window.events.shown += self._on_shown
            self._closing_hooked = True
            self._shown_hooked = True

    def set_start_hidden(self, hidden: bool) -> None:
        self._start_hidden = bool(hidden)

    def _hwnd(self):
        try:
            native = getattr(self._window, "native", None)
            return int(native.Handle.ToInt32()) if native is not None else None
        except Exception:
            return None

    def _on_shown(self) -> None:
        enabled = True
        try:
            enabled = bool(self._store.settings.get("trayEnabled", True))
        except Exception:
            pass
        tray_ok = False
        if enabled:
            tray_ok = self._ensure_tray()
        if self._start_hidden and self._window is not None:
            if tray_ok:
                self._notify_later(
                    "朝夕",
                    "朝夕已随开机启动，在系统托盘守候。点一下图标，记下今天的片刻。",
                    2.2,
                )
                log.info("开机自启动：朝夕已静默进入系统托盘")
            else:
                # 托盘启动失败时兜底显示主窗口，避免用户看不到界面
                threading.Timer(0.35, self._show_window).start()

    def _on_closing(self):
        if self._quitting:
            return None
        tray_enabled = bool(self._store.settings.get("trayEnabled", True))
        if tray_enabled and self._tray is not None and self._tray.running:
            self.hide_to_tray(notify=True)
            return False  # 取消关闭，窗口缩进托盘
        return None

    def _notify_later(self, title: str, message: str, delay: float = 0.0) -> None:
        def send():
            time.sleep(max(0.0, delay))
            if self._tray is not None:
                self._tray.notify(title, message)

        threading.Thread(target=send, daemon=True, name="zhaoxi-notify").start()

    def _on_window_drag(self) -> None:
        try:
            self._native_nonclient_drag(HTCAPTION)
        except Exception:
            log.debug("拖动窗口失败", exc_info=True)

    def _run_on_ui_thread(self, callback) -> None:
        """在 WinForms UI 线程执行原生调用；pywebview 的 js_api 运行在后台线程。"""
        native = getattr(self._window, "native", None) if self._window is not None else None
        if native is not None and hasattr(native, "Invoke"):
            try:
                from System import Func, Type

                if getattr(native, "InvokeRequired", False):
                    native.Invoke(Func[Type](callback))
                    return
            except Exception:
                log.debug("WinForms Invoke 不可用，直接在当前线程执行", exc_info=True)
        callback()

    def _native_nonclient_drag(self, hit_test: int) -> bool:
        """在 UI 线程释放鼠标捕获并进入 Windows 原生拖动/缩放循环。"""
        u = _user32()
        hwnd = self._hwnd()
        if u is None or not hwnd:
            return False

        def drag():
            # 必须在拥有鼠标捕获的 UI 线程调用 ReleaseCapture，否则 WebView2
            # 仍扣着鼠标，Windows 的非客户区拖动循环不会跟随指针移动。
            u.ReleaseCapture()
            u.SendMessageW(hwnd, WM_NCLBUTTONDOWN, hit_test, 0)

        self._run_on_ui_thread(drag)
        return True

    def begin_drag(self) -> bool:
        """标题栏按下时调用：交给 Windows 原生非客户区拖动（带贴边吸附）。"""
        u = _user32()
        hwnd = self._hwnd()
        if u is None or not hwnd:
            return False
        try:
            # 最大化时先恢复再拖动，体验与原生标题栏一致
            if u.IsZoomed(hwnd):
                # 必须通过 pywebview / WinForms 自带的状态切换来还原窗口：
                # 直接调用 user32.ShowWindow 会绕过 WinForms 的 WindowState，
                # 导致还原后虽然 IsZoomed 为 False，原生标题栏拖动却失效。
                self._restore_window()
                try:
                    self._window.evaluate_js("window.__zhaoxiAfterWindowChange && window.__zhaoxiAfterWindowChange()")
                except Exception:
                    pass
            return self._native_nonclient_drag(HTCAPTION)
        except Exception:
            log.debug("拖动窗口失败", exc_info=True)
            return False

    def begin_resize(self, edge: str = "se") -> bool:
        """边框按下时调用：交给 Windows 原生八方向缩放。"""
        u = _user32()
        hwnd = self._hwnd()
        if u is None or not hwnd:
            return False
        code = HT_MAP.get(str(edge or "").lower())
        if code is None:
            return False
        try:
            if u.IsZoomed(hwnd):
                return False
            return self._native_nonclient_drag(code)
        except Exception:
            log.debug("缩放窗口失败", exc_info=True)
            return False

    def minimize_window(self) -> None:
        if self._window is not None:
            self._window.minimize()

    def _restore_window(self) -> None:
        """还原窗口，并让 WinForms 的 WindowState 与真实窗口状态保持同步。"""
        if self._window is not None:
            try:
                self._window.restore()
                return
            except Exception:
                log.debug("pywebview restore 不可用，回退到 ShowWindow", exc_info=True)
        u = _user32()
        hwnd = self._hwnd()
        if u is not None and hwnd:
            u.ShowWindow(hwnd, 9)  # SW_RESTORE

    def _maximize_window(self) -> None:
        if self._window is not None:
            try:
                self._window.maximize()
                return
            except Exception:
                log.debug("pywebview maximize 不可用，回退到 ShowWindow", exc_info=True)
        u = _user32()
        hwnd = self._hwnd()
        if u is not None and hwnd:
            u.ShowWindow(hwnd, 3)  # SW_MAXIMIZE

    def toggle_maximize(self) -> bool:
        if self._window is None:
            return False
        try:
            if self.is_maximized():
                self._restore_window()
                return False
            self._maximize_window()
            return True
        except Exception:
            log.debug("切换最大化失败", exc_info=True)
        return False

    def is_maximized(self) -> bool:
        u = _user32()
        hwnd = self._hwnd()
        try:
            return bool(u is not None and hwnd and u.IsZoomed(hwnd))
        except Exception:
            return False

    def close_window(self) -> None:
        """模拟点击原生关闭按钮：托盘常驻开启时由 closing 事件接管隐藏。"""
        u = _user32()
        hwnd = self._hwnd()
        if u is not None and hwnd:
            u.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        elif self._window is not None:
            self._window.destroy()

    def hide_to_tray(self, notify: bool = False) -> bool:
        if self._window is None:
            return False
        if self._tray is None or not self._tray.running:
            self._ensure_tray()
        if self._tray is None or not self._tray.running:
            return False
        try:
            self._window.hide()
        except Exception:
            log.exception("隐藏到托盘失败")
            return False
        # 本方法由 WinForms 的 Closing 事件（主 UI 线程）调用。pywebview 的
        # evaluate_js 需要主线程处理 WebView2 回调，若在主线程同步等待会死锁，
        # 因此把前端通知放到后台线程执行。
        self._notify_frontend_async("window.__zhaoxiOnHiddenToTray && window.__zhaoxiOnHiddenToTray()")
        if notify and self._tray is not None:
            summary = self.refresh_tray_status()
            self._notify_later("朝夕", summary.get("trayNotice") or "朝夕仍在系统托盘陪着你。单击图标就能回来。", 0.15)
        return True

    def _notify_frontend_async(self, script: str) -> None:
        """在后台线程里通知页面；失败只记录日志，不阻塞托盘逻辑。"""
        def run():
            try:
                if self._window is not None:
                    self._window.evaluate_js(script)
            except Exception:
                log.debug("前端通知执行失败", exc_info=True)

        threading.Thread(target=run, daemon=True, name="zhaoxi-webview-notify").start()

    def _show_window(self) -> None:
        if self._window is None:
            return
        try:
            hwnd = self._hwnd()
            u = _user32()
            if u is not None and hwnd:
                # 从托盘恢复走原生窗口 API：不受主线程消息循环正在等待的影响。
                if u.IsIconic(hwnd):
                    u.ShowWindow(hwnd, 9)  # SW_RESTORE：仅最小化时恢复原大小
                else:
                    u.ShowWindow(hwnd, 5)  # SW_SHOW：保留关闭前的最大化/普通状态
                u.SetForegroundWindow(hwnd)
            else:
                self._window.show()
            self._notify_frontend_async("window.__zhaoxiOnTrayRestore && window.__zhaoxiOnTrayRestore()")
        except Exception:
            log.exception("从托盘恢复窗口失败")

    def _tray_toggle_autostart(self, enabled: bool) -> None:
        self.apply_autostart(bool(enabled))

    def _tray_quit(self) -> None:
        self.quit_app()

    def quit_app(self) -> None:
        """退出整个应用（包括托盘），供托盘“退出朝夕”和设置中的退出按钮调用。"""
        if self._quitting:
            return
        self._quitting = True
        self._stop_tray()
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                log.exception("退出窗口失败")
        threading.Timer(4.0, lambda: os._exit(0)).start()

    def shutdown(self) -> None:
        self._quitting = True
        self._stop_tray()

    # ------------------------------------------------------------------ 系统托盘 / 开机启动
    def autostart_supported(self) -> bool:
        return autostart.supported()

    def tray_available(self) -> bool:
        if not self._icon_path:
            return False
        try:
            import pystray  # noqa: F401
        except Exception:
            return False
        p = Path(self._icon_path)
        return p.exists() or p.with_name("icon-256.png").exists() or p.with_name("icon.ico").exists()

    def _ensure_tray(self) -> bool:
        if self._tray is not None and self._tray.running:
            return True
        if not self.tray_available():
            return False
        try:
            summary = self._tray_summary()
            controller = TrayController(
                icon_path=self._icon_path,
                tooltip=summary["tooltip"],
                on_open=self._show_window,
                on_quit=self._tray_quit,
                is_autostart=autostart.is_enabled,
                on_toggle_autostart=self._tray_toggle_autostart,
            )
            ok = controller.start()
            if ok:
                self._tray = controller
                controller.update_status(summary)
                return True
            controller.stop()
        except Exception:
            log.exception("启动系统托盘失败")
        return False

    def _tray_summary(self) -> dict:
        try:
            return build_tray_status(self._store)
        except Exception:
            log.debug("计算托盘摘要失败", exc_info=True)
            return {
                "today": "",
                "pendingTodos": 0,
                "unreadToday": 0,
                "badge": 0,
                "tooltip": "朝夕",
                "todoLabel": "今日待办：暂不可用",
                "diaryLabel": "今日日记：暂不可用",
                "trayNotice": "朝夕仍在系统托盘陪着你。单击图标就能回来。",
            }

    def refresh_tray_status(self) -> dict:
        """数据变化后刷新托盘徽标、tooltip 与菜单；未启用托盘时只返回摘要。"""
        summary = self._tray_summary()
        tray = self._tray
        if tray is not None and tray.running:
            tray.update_status(summary)
        return summary

    def _stop_tray(self) -> None:
        if self._tray is not None:
            self._tray.stop()
            self._tray = None

    def _sync_frontend_system(self) -> None:
        if self._window is None:
            return
        try:
            self._window.evaluate_js("window.__zhaoxiSyncSystem && window.__zhaoxiSyncSystem()")
        except Exception:
            pass

    def apply_tray_enabled(self, enabled: bool) -> dict:
        enabled = bool(enabled)
        if enabled:
            if not self.tray_available():
                raise RuntimeError("系统托盘组件不可用")
            self._store.update_settings({"trayEnabled": True})
            if not self._ensure_tray():
                raise RuntimeError("系统托盘启动失败，请稍后重试")
            self._notify_later("朝夕", "系统托盘常驻已开启。关掉窗口时，朝夕会在托盘里等你。", 0.15)
        else:
            self._store.update_settings({"trayEnabled": False})
            self._stop_tray()
        return self.system_state()

    def apply_autostart(self, enabled: bool) -> dict:
        enabled = bool(enabled)
        if not autostart.supported():
            raise RuntimeError("当前系统不支持开机自启动")
        try:
            actual = autostart.set_enabled(enabled)
        except Exception as exc:
            raise RuntimeError(f"写入开机启动项失败：{exc}") from exc
        self._store.update_settings({"autoStart": bool(actual)})
        if self._tray is not None:
            self._tray.refresh()
        self._sync_frontend_system()
        return self.system_state()

    def system_state(self) -> dict:
        tray_enabled = False
        try:
            tray_enabled = bool(self._store.settings.get("trayEnabled", True))
        except Exception:
            pass
        try:
            is_auto = bool(autostart.is_enabled())
        except Exception:
            is_auto = False
        return {
            "desktop": True,
            "trayAvailable": self.tray_available(),
            "trayEnabled": bool(tray_enabled and self._tray is not None and self._tray.running) if self._shown_hooked else tray_enabled,
            "autoStartSupported": autostart.supported(),
            "autoStart": is_auto,
            "autoStartCommand": autostart.startup_command() if autostart.supported() else "",
            "traySummary": self._tray_summary(),
        }

    # ------------------------------------------------------------------ 原生对话框
    def pick_folder(self) -> str | None:
        import webview

        if self._window is None:
            return None
        result = self._window.create_file_dialog(webview.FileDialog.FOLDER, directory=self._last_dir)
        if not result:
            return None
        picked = result[0] if isinstance(result, (list, tuple)) else str(result)
        if picked:
            self._last_dir = str(Path(picked).parent)
        return str(picked)

    def export_diaries(self, options: dict | None = None) -> dict:
        """打开“另存为”对话框，按日期范围导出 Word；有语音附件时打包为 ZIP。"""
        if self._window is None:
            return {"ok": False, "error": "桌面窗口尚未就绪"}
        try:
            from .exporter import build_export_bundle

            opts = options if isinstance(options, dict) else {}
            start_date = str(opts.get("startDate") or "").strip() or None
            end_date = str(opts.get("endDate") or "").strip() or None
            package_audio = opts.get("packageAudio", True)
            if isinstance(package_audio, str):
                package_audio = package_audio.strip().lower() not in ("0", "false", "no", "off", "")
            else:
                package_audio = bool(package_audio)
            # exporter 会在 Store 的锁内自行做一致性快照，这里直接传 Store 实例。
            bundle = build_export_bundle(
                self._store,
                start_date=start_date,
                end_date=end_date,
                package_audio=package_audio,
            )
            data = bundle["data"]
            kind = "zip" if bundle.get("kind") == "zip" else "docx"
            filename = bundle.get("filename") or f"朝夕日记_{today_local().strftime('%Y-%m-%d')}.{kind}"
            ext = ".zip" if kind == "zip" else ".docx"
            import webview

            result = self._window.create_file_dialog(
                webview.FileDialog.SAVE,
                save_filename=filename,
                file_types=("压缩包 (*.zip)",) if kind == "zip" else ("Word 文档 (*.docx)",),
            )
            if not result:
                return {"ok": True, "saved": False, "cancelled": True}
            picked = result[0] if isinstance(result, (list, tuple)) else str(result)
            if not picked:
                return {"ok": True, "saved": False, "cancelled": True}
            path = Path(picked)
            if path.suffix.lower() != ext:
                path = path.with_suffix(ext)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self._last_dir = str(path.parent)
            return {
                "ok": True,
                "saved": True,
                "path": str(path),
                "filename": path.name,
                "bytes": len(data),
                "kind": kind,
                "diaryCount": int(bundle.get("diaryCount") or 0),
                "audioCount": len(bundle.get("audioFiles") or []),
                "firstDate": bundle.get("firstDate"),
                "lastDate": bundle.get("lastDate"),
                "missingAudio": bundle.get("missingAudio") or [],
            }
        except ValueError as exc:
            return {"ok": False, "error": str(exc) or "日期范围不正确"}
        except Exception as exc:
            log.exception("Word 导出失败")
            return {"ok": False, "error": str(exc)}

"""开机自启动（当前用户注册表 Run 项）。

只写入 HKCU，不需要管理员权限；对非 Windows 平台安全降级为“不支持”。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Zhaoxi"


def supported() -> bool:
    return sys.platform.startswith("win") and os.name == "nt"


def startup_command() -> str:
    """返回开机启动时执行的命令行（带 --autostart 标记）。

    安装版指向安装目录里的 朝夕.exe；源码运行时使用 pythonw.exe + app.py，
    这样开机时不会弹出黑色控制台窗口。
    """
    if getattr(sys, "frozen", False):
        return subprocess.list2cmdline([str(Path(sys.executable).resolve()), "--autostart"])

    script = Path(sys.argv[0])
    if script.suffix.lower() != ".py" or not script.exists():
        script = Path(__file__).resolve().parent.parent / "app.py"
    python = Path(sys.executable).resolve()
    pythonw = python.with_name("pythonw.exe")
    launcher = pythonw if pythonw.exists() else python
    return subprocess.list2cmdline([str(launcher), str(script.resolve()), "--autostart"])


def _normalize(data: str | None) -> str:
    return (data or "").strip().strip('"').lower()


def is_enabled(key_path: str = RUN_KEY, value_name: str = VALUE_NAME) -> bool:
    """注册表里存在启动项即视为已开启（不因程序升级换了路径就误判为关闭）。"""
    if not supported():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
            value, _kind = winreg.QueryValueEx(key, value_name)
    except FileNotFoundError:
        return False
    except OSError:
        return False
    return bool(str(value).strip())


def set_enabled(enabled: bool, key_path: str = RUN_KEY, value_name: str = VALUE_NAME) -> bool:
    """开启或关闭开机自启动，返回操作后的实际状态。"""
    if not supported():
        raise RuntimeError("当前系统不支持开机自启动设置")
    import winreg

    if enabled:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, value_name, 0, winreg.REG_SZ, startup_command())
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, value_name)
        except FileNotFoundError:
            pass
    return is_enabled(key_path, value_name)


def is_enabled_for_autostart_launch() -> bool:
    """本次进程是否由注册表启动项以 --autostart 拉起（用于决定是否静默进托盘）。"""
    return "--autostart" in sys.argv[1:]

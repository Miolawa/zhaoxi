@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 朝夕 · 日历日记

where pythonw >nul 2>nul
if errorlevel 1 (
    echo 未检测到 Python。请先阅读 README.md 安装运行环境，或直接运行 release 目录中的 朝夕.exe。
    pause
    exit /b 1
)

start "" pythonw app.py
exit /b 0

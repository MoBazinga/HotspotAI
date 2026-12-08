# -*- coding: utf-8 -*-
"""多平台新闻热点聚合与 AI 分析助手 —— 启动入口
界面: ui_main.py    抓取与分析: crawler.py    插件源: sources/*.py

全网热点聚合与 AI 智能分析系统（HotspotAI）
Copyright (c) 2026 墨上烟雨. All rights reserved.
Licensed under the MIT License.
"""

__author__ = "墨上烟雨"
__version__ = "1.0.0"

import os
import sys
import ctypes

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont, QIcon

from crawler import ICON_FILE, APP_SHORT, APP_VERSION
from ui_main import MainWindow


def main():
    if os.name == "nt":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_SHORT}.Spider.{APP_VERSION}")

    app = QApplication(sys.argv)
    app.setFont(QFont("楷体", 10))
    app.setStyle("Fusion")

    if os.path.exists(ICON_FILE):
        app.setWindowIcon(QIcon(ICON_FILE))

    app.setQuitOnLastWindowClosed(False)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

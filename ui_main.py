# -*- coding: utf-8 -*-
"""界面层：无边框窗口、标题栏、弹窗与交互。
所有抓取、分析、报告逻辑都来自 crawler.py，本文件只管显示和用户操作。

全网热点聚合与 AI 智能分析系统（HotspotAI）
Copyright (c) 2026 墨上烟雨. All rights reserved.
Licensed under the MIT License.
"""

import os
import sys
import csv
import glob
import ctypes
import tempfile
import webbrowser
from datetime import datetime

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QCheckBox, QTextEdit, QFrame,
    QSpinBox, QTreeWidget, QTreeWidgetItem, QHeaderView, QMessageBox,
    QFileDialog, QDialog, QListWidget, QStackedWidget, QGridLayout,
    QSystemTrayIcon, QMenu, QStyle
)
from PySide6.QtCore import Qt, QThread, Signal, QRect, QEvent, QTimer, QTime
from PySide6.QtGui import QFont, QPixmap, QPainter, QPen, QColor, QIcon

from crawler import (
    BASE_DIR, CONFIG_FILE, SOURCES_DIR, ICON_FILE,
    load_config, save_config, load_external_sources, SOURCE_REGISTRY,
    CrawlWorker, AnalyzeWorker, INTERNAL_SOURCES,
    APP_NAME, APP_SHORT, APP_AUTHOR, APP_VERSION, APP_YEAR,
    APP_COPYRIGHT, APP_DESC, APP_DISCLAIMER,
)

# ================= 自定义无边框标题栏 =================
class TitleBar(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.setFixedHeight(48)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            "TitleBar { background-color: #0f172a; border-bottom: 2px solid #1e293b; border-top-left-radius: 12px; border-top-right-radius: 12px; }")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)

        if os.path.exists(ICON_FILE):
            icon_label = QLabel()
            pixmap = QPixmap(ICON_FILE)
            icon_label.setPixmap(pixmap.scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            layout.addWidget(icon_label)

        title = QLabel(APP_NAME)
        title.setStyleSheet("color: #38bdf8; font-size: 13pt; font-weight: bold; font-family: '楷体';")
        layout.addWidget(title)

        ver = QLabel(f"v{APP_VERSION}")
        ver.setStyleSheet("color: #e2e8f0; font-size: 9pt; font-family: 'Arial'; padding-left: 6px;")
        layout.addWidget(ver)

        self.lbl_copyright = QLabel(f"© {APP_YEAR} {APP_AUTHOR}")
        self.lbl_copyright.setStyleSheet("color: #ffffff; font-size: 10pt; font-weight: bold; font-family: '楷体'; padding-left: 10px;")
        self.lbl_copyright.setCursor(Qt.PointingHandCursor)
        self.lbl_copyright.setToolTip(f"作者：{APP_AUTHOR}｜点击查看版权与许可信息")
        self.lbl_copyright.mousePressEvent = lambda e: parent.show_about()
        layout.addWidget(self.lbl_copyright)
        layout.addStretch()

        self.btn_min = QPushButton("—")
        self.btn_max = QPushButton("❐")
        self.btn_close = QPushButton("✕")

        for b in (self.btn_min, self.btn_max, self.btn_close):
            b.setFixedSize(46, 32)
            b.setStyleSheet("""
                QPushButton { 
                    background-color: transparent; 
                    color: #94a3b8; 
                    border: none; 
                    font-size: 13pt; 
                    font-family: 'Arial'; 
                    padding-bottom: 2px;
                } 
                QPushButton:hover { 
                    color: #ffffff; 
                    background-color: #334155; 
                    border-radius: 6px; 
                }
            """)

        self.btn_close.setStyleSheet(self.btn_close.styleSheet() + """
            QPushButton:hover { background-color: #ef4444; color: white; }
        """)

        self.btn_min.clicked.connect(parent.showMinimized)
        self.btn_max.clicked.connect(parent.toggle_max_restore)
        self.btn_close.clicked.connect(parent.close)
        layout.addWidget(self.btn_min)
        layout.addWidget(self.btn_max)
        layout.addWidget(self.btn_close)

        self.drag_pos = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_pos = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):
        if self.drag_pos is not None:
            delta = event.globalPosition().toPoint() - self.drag_pos
            self.parent.move(self.parent.pos() + delta)
            self.drag_pos = event.globalPosition().toPoint()

    def mouseReleaseEvent(self, event):
        self.drag_pos = None


# ================= 美化版自定义弹窗 (亮色风格) =================
class ModernDialog(QDialog):
    def __init__(self, title, message, is_question=False, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # 背景框：亮色系
        bg_frame = QFrame()
        bg_frame.setStyleSheet("""
            QFrame {
                background-color: #f8fafc;
                border: 1px solid #cbd5e1;
                border-radius: 12px;
            }
        """)
        inner_layout = QVBoxLayout(bg_frame)
        inner_layout.setContentsMargins(24, 24, 24, 24)

        # 标题：深蓝
        title_label = QLabel(title)
        title_label.setStyleSheet(
            "color: #0284c7; font-size: 14pt; font-weight: bold; font-family: '楷体'; border: none;")
        inner_layout.addWidget(title_label)

        # 内容：深灰
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet(
            "color: #334155; font-size: 11pt; font-family: '楷体'; border: none; margin-top: 10px; margin-bottom: 24px;")
        inner_layout.addWidget(msg_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        # 按钮样式
        btn_style = """
            QPushButton {
                background-color: #e2e8f0;
                color: #475569;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 6px 24px;
                font-family: '楷体';
                font-size: 11pt;
            }
            QPushButton:hover { background-color: #cbd5e1; color: #1e293b; }
        """
        btn_primary_style = """
            QPushButton {
                background-color: #0ea5e9;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 24px;
                font-family: '楷体';
                font-size: 11pt;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #0284c7; }
        """

        if is_question:
            self.btn_no = QPushButton("取消")
            self.btn_no.setStyleSheet(btn_style)
            self.btn_no.clicked.connect(self.reject)
            btn_layout.addWidget(self.btn_no)

            self.btn_yes = QPushButton("确定")
            self.btn_yes.setStyleSheet(btn_primary_style)
            self.btn_yes.clicked.connect(self.accept)
            btn_layout.addWidget(self.btn_yes)
        else:
            self.btn_ok = QPushButton("我知道了")
            self.btn_ok.setStyleSheet(btn_primary_style)
            self.btn_ok.clicked.connect(self.accept)
            btn_layout.addWidget(self.btn_ok)

        inner_layout.addLayout(btn_layout)
        layout.addWidget(bg_frame)


# ================= 插件管理对话框 =================
class ManageSourcesDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("新闻源插件管理")
        self.setFixedSize(600, 450)
        self.setStyleSheet("""
            QDialog { background-color: #0f172a; }
            QLabel { color: #e2e8f0; font-family: '楷体'; font-size: 11pt; }
            QListWidget { background-color: #020617; color: #38bdf8; border: 1px solid #334155; font-family: 'Consolas'; font-size: 11pt; }
            QPushButton { background-color: #0ea5e9; color: white; border-radius: 4px; padding: 6px 12px; font-family: '楷体'; font-size: 11pt;}
            QPushButton:hover { background-color: #0284c7; }
            QTextEdit { background-color: #1e293b; color: #94a3b8; border: 1px solid #334155; font-family: 'Consolas'; font-size: 10pt; }
        """)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("目前已加载的新闻源列表:"))
        self.list_widget = QListWidget()
        self.list_widget.addItems(SOURCE_REGISTRY.keys())
        layout.addWidget(self.list_widget)

        btn_layout = QHBoxLayout()
        btn_open = QPushButton("📁 打开自定义源目录")
        btn_open.clicked.connect(self.open_dir)
        btn_reload = QPushButton("🔄 重新加载源")
        btn_reload.clicked.connect(self.reload_sources)
        btn_layout.addWidget(btn_open)
        btn_layout.addWidget(btn_reload)
        layout.addLayout(btn_layout)

        layout.addWidget(QLabel("自定义源代码模板 (新建 .py 文件放至 sources 目录):"))
        code_help = QTextEdit()
        code_help.setReadOnly(True)
        code_help.setText("""# 文件名: my_source.py
SOURCE_NAME = "我的自定义源"

def crawl(top):
    # 返回格式必须是列表，包含 dict
    items = []
    for i in range(1, top + 1):
        items.append({
            "source": SOURCE_NAME,
            "rank": i,
            "title": f"测试标题 {i}",
            "url": "https://example.com",
            "hot": str(1000 - i)
        })
    return items
""")
        code_help.setMaximumHeight(150)
        layout.addWidget(code_help)

    def open_dir(self):
        os.startfile(SOURCES_DIR)

    def reload_sources(self):
        load_external_sources()
        self.list_widget.clear()
        self.list_widget.addItems(SOURCE_REGISTRY.keys())
        ModernDialog("提示", "新闻源已重新加载！请关闭此窗口，主界面会同步更新。", parent=self).exec()


# ================= 两位数字输入框（时间用） =================
class TwoDigitSpin(QSpinBox):
    def textFromValue(self, value):
        return "{:02d}".format(value)

    def valueFromText(self, text):
        try:
            return int(text.strip() or 0)
        except ValueError:
            return 0


# ================= 主窗口 =================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.is_maximized = False
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(1000, 700)
        self.resize(1200, 800)
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} · {APP_AUTHOR}")

        if os.path.exists(ICON_FILE):
            self.setWindowIcon(QIcon(ICON_FILE))

        self.crawl_worker = None
        self.analyze_worker = None
        self.crawled_data = []
        self.config = load_config()

        self.schedule_times = []
        self.session_cost = 0.0
        self._quitting = False
        self.tray = None
        self._last_fired = ""
        self._scheduled_run = False
        self.latest_report = ""

        # 每 20 秒检查一次定时任务，避免错过整分钟
        self.schedule_timer = QTimer(self)
        self.schedule_timer.setInterval(20000)
        self.schedule_timer.timeout.connect(self._tick_schedule)
        self.schedule_timer.start()

        self.check_icon_path = ""
        self.arrow_up_path = ""
        self.arrow_down_path = ""

        self.resize_margin = 6
        self._resize_edge = None
        self._drag_start = None
        self._drag_geo = None
        self._current_cursor = None

        self._init_ui()
        QApplication.instance().installEventFilter(self)

    # ================= 界面构建 =================
    def _init_ui(self):
        self.create_icons()

        self.central_widget = QWidget()
        self.central_widget.setObjectName("centralWidget")
        self.setCentralWidget(self.central_widget)

        main_layout = QVBoxLayout(self.central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.title_bar = TitleBar(self)
        main_layout.addWidget(self.title_bar)

        self.content_widget = QWidget()
        self.content_widget.setObjectName("contentWidget")
        outer = QVBoxLayout(self.content_widget)
        outer.setContentsMargins(16, 12, 16, 16)
        outer.setSpacing(12)

        # ---- 顶部导航：配置 / 功能 ----
        nav = QHBoxLayout()
        nav.setSpacing(8)
        self.btn_nav_func = QPushButton("🧭  工作台")
        self.btn_nav_config = QPushButton("⚙️  配置")
        for b in (self.btn_nav_config, self.btn_nav_func):
            b.setCheckable(True)
            b.setObjectName("navBtn")
            b.setFixedHeight(34)
            b.setMinimumWidth(110)
            b.setCursor(Qt.PointingHandCursor)
        self.btn_nav_func.setChecked(True)
        self.btn_nav_func.clicked.connect(lambda: self.switch_page(0))
        self.btn_nav_config.clicked.connect(lambda: self.switch_page(1))
        nav.addWidget(self.btn_nav_func)
        nav.addWidget(self.btn_nav_config)
        nav.addStretch()

        self.lbl_task_state = QLabel("● 就绪")
        self.lbl_task_state.setObjectName("stateLabel")
        nav.addWidget(self.lbl_task_state)
        outer.addLayout(nav)

        # ---- 两页堆叠 ----
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_function_page())
        self.stack.addWidget(self._build_config_page())
        outer.addWidget(self.stack)

        main_layout.addWidget(self.content_widget)
        self.setStyleSheet(self._get_theme())

        self.btn_crawl.clicked.connect(lambda: self.on_start_crawl(False))
        self.btn_export.clicked.connect(self.on_export)
        self.btn_open_report.clicked.connect(self.on_open_latest_report)

        self.chk_autostart.toggled.connect(self.on_toggle_autostart)

        self._init_tray()
        self.apply_settings()

    def switch_page(self, index):
        self.stack.setCurrentIndex(index)
        self.btn_nav_func.setChecked(index == 0)
        self.btn_nav_config.setChecked(index == 1)

    def _card_title(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("cardTitle")
        return lbl

    def _build_config_page(self):
        page = QWidget()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(12)

        # ===== 采集设置 =====
        card_src = QFrame()
        card_src.setObjectName("card")
        c1 = QVBoxLayout(card_src)
        c1.setSpacing(10)
        c1.addWidget(self._card_title("📥 采集设置"))

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("每个源抓取数量:"))
        self.spin_top = QSpinBox()
        self.spin_top.setRange(5, 50)
        self.spin_top.setValue(15)
        self.spin_top.setFixedWidth(90)
        top_row.addWidget(self.spin_top)
        top_row.addStretch()
        c1.addLayout(top_row)

        src_row = QHBoxLayout()
        src_row.addWidget(QLabel("新闻源:"))
        src_row.addStretch()
        self.btn_manage_sources = QPushButton("⚙️ 扩展源")
        self.btn_manage_sources.setFixedSize(84, 26)
        self.btn_manage_sources.setObjectName("miniBtn")
        self.btn_manage_sources.clicked.connect(self.on_manage_sources)
        src_row.addWidget(self.btn_manage_sources)
        c1.addLayout(src_row)

        self.sources_container = QWidget()
        self.sources_layout = QGridLayout(self.sources_container)
        self.sources_layout.setContentsMargins(0, 0, 0, 0)
        self.sources_layout.setHorizontalSpacing(18)
        self.sources_layout.setVerticalSpacing(8)
        self.source_checks = {}
        self.render_source_checkboxes()
        c1.addWidget(self.sources_container)
        c1.addStretch()
        left.addWidget(card_src)

        # ===== AI 分析 =====
        card_ai = QFrame()
        card_ai.setObjectName("card")
        c2 = QVBoxLayout(card_ai)
        c2.setSpacing(10)
        c2.addWidget(self._card_title("🧠 AI 分析"))

        c2.addWidget(QLabel("DeepSeek API Key:"))
        api_row = QHBoxLayout()
        self.txt_api = QLineEdit()
        self.txt_api.setPlaceholderText("sk-...")
        self.txt_api.setText(self.config.get("deepseek_api_key", ""))
        self.txt_api.setEchoMode(QLineEdit.Password)
        btn_save_api = QPushButton("保存")
        btn_save_api.setFixedWidth(60)
        btn_save_api.clicked.connect(self.on_save_api)
        api_row.addWidget(self.txt_api)
        api_row.addWidget(btn_save_api)
        c2.addLayout(api_row)

        self.chk_auto_analyze = QCheckBox("抓取完成后自动生成 AI 分析报告")
        self.chk_auto_analyze.setChecked(True)
        c2.addWidget(self.chk_auto_analyze)

        hint = QLabel("默认开启：抓取结束即自动分析，无需再点按钮。关闭后仅抓取数据。")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        c2.addWidget(hint)
        c2.addStretch()
        left.addWidget(card_ai)
        left.addStretch()

        # ===== 定时爬取 =====
        card_time = QFrame()
        card_time.setObjectName("card")
        c3 = QVBoxLayout(card_time)
        c3.setSpacing(10)
        c3.addWidget(self._card_title("⏰ 定时爬取"))

        self.chk_schedule = QCheckBox("启用定时抓取")
        c3.addWidget(self.chk_schedule)

        time_row = QHBoxLayout()
        self.spin_hour = TwoDigitSpin()
        self.spin_hour.setRange(0, 23)
        self.spin_hour.setValue(8)
        self.spin_hour.setFixedWidth(64)
        self.spin_min = TwoDigitSpin()
        self.spin_min.setRange(0, 59)
        self.spin_min.setValue(0)
        self.spin_min.setFixedWidth(64)
        colon = QLabel(":")
        colon.setFixedWidth(6)
        self.btn_add_time = QPushButton("➕ 添加")
        self.btn_add_time.setObjectName("miniBtn")
        self.btn_add_time.clicked.connect(self.on_add_time)
        self.btn_del_time = QPushButton("➖ 删除")
        self.btn_del_time.setObjectName("miniBtn")
        self.btn_del_time.clicked.connect(self.on_remove_time)
        time_row.addWidget(self.spin_hour)
        time_row.addWidget(colon)
        time_row.addWidget(self.spin_min)
        time_row.addWidget(self.btn_add_time)
        time_row.addWidget(self.btn_del_time)
        time_row.addStretch()
        c3.addLayout(time_row)

        self.list_times = QListWidget()
        self.list_times.setObjectName("timeList")
        self.list_times.setFixedHeight(96)
        c3.addWidget(self.list_times)

        self.chk_sched_open = QCheckBox("定时任务完成后自动用浏览器打开报告")
        self.chk_sched_open.setChecked(True)
        c3.addWidget(self.chk_sched_open)

        self.chk_autostart = QCheckBox("开机自动启动（常驻托盘）")
        c3.addWidget(self.chk_autostart)

        th = QLabel("可添加多个时间点，程序运行期间到点自动抓取；若同时开启上面的开关，会一并生成报告。")
        th.setObjectName("hint")
        th.setWordWrap(True)
        c3.addWidget(th)
        c3.addStretch()
        right.addWidget(card_time)
        right.addStretch()

        row.addLayout(left, 1)
        row.addLayout(right, 1)

        # ===== 底部保存条 =====
        btn_row = QHBoxLayout()
        self.btn_save_settings = QPushButton("💾 保存配置")
        self.btn_save_settings.clicked.connect(self.on_save_settings)
        self.btn_save_settings.setFixedHeight(36)
        self.btn_save_settings.setMinimumWidth(130)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_save_settings)

        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        outer.addLayout(row, 1)
        outer.addLayout(btn_row)
        return page

    def _build_function_page(self):
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        # ---- 左：操作 + 数据 ----
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)

        btn_layout = QHBoxLayout()
        self.btn_crawl = QPushButton("🚀 开始抓取")
        self.btn_export = QPushButton("💾 导出数据")
        self.btn_open_report = QPushButton("📄 打开最新报告")
        self.btn_open_report.setObjectName("btn_ghost")
        for b in (self.btn_crawl, self.btn_export, self.btn_open_report):
            b.setFixedHeight(38)
        self.btn_export.setEnabled(False)
        self.btn_open_report.setEnabled(False)
        btn_layout.addWidget(self.btn_crawl, 2)
        btn_layout.addWidget(self.btn_export, 1)
        btn_layout.addWidget(self.btn_open_report, 2)
        left_layout.addLayout(btn_layout)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["来源", "排名", "标题", "热度/时间"])
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.Interactive)
        self.tree.header().setSectionResizeMode(3, QHeaderView.Interactive)
        self.tree.header().setStretchLastSection(True)
        self.tree.setColumnWidth(2, 300)
        self.tree.setColumnWidth(3, 150)
        left_layout.addWidget(self.tree)

        # ---- 右：日志 ----
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        log_title_layout = QHBoxLayout()
        log_title = QLabel("系统运行日志:")
        log_title.setObjectName("cardTitle")
        self.btn_clear_log = QPushButton("🧹 清空日志")
        self.btn_clear_log.setObjectName("miniBtn")
        self.btn_clear_log.clicked.connect(lambda: self.log_text.clear())
        log_title_layout.addWidget(log_title)
        log_title_layout.addStretch()
        log_title_layout.addWidget(self.btn_clear_log)
        right_layout.addLayout(log_title_layout)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        right_layout.addWidget(self.log_text)

        row.addWidget(left_panel, 6)
        row.addWidget(right_panel, 4)
        return page

    def render_source_checkboxes(self):
        for chk in self.source_checks.values():
            self.sources_layout.removeWidget(chk)
            chk.deleteLater()
        self.source_checks.clear()

        for i, src in enumerate(SOURCE_REGISTRY.keys()):
            chk = QCheckBox(src)
            chk.setChecked(True)
            self.source_checks[src] = chk
            self.sources_layout.addWidget(chk, i // 3, i % 3)

    def on_manage_sources(self):
        dialog = ManageSourcesDialog(self)
        dialog.exec()
        self.render_source_checkboxes()

    def create_icons(self):
        check_path = os.path.join(tempfile.gettempdir(), "cb_check.png")
        pix = QPixmap(20, 20)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#ffffff"), 3)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(4, 10, 8, 14)
        painter.drawLine(8, 14, 16, 5)
        painter.end()
        pix.save(check_path)
        self.check_icon_path = check_path.replace("\\", "/")

        up_path = os.path.join(tempfile.gettempdir(), "arrow_up.png")
        pix_up = QPixmap(12, 12)
        pix_up.fill(Qt.transparent)
        painter = QPainter(pix_up)
        painter.setRenderHint(QPainter.Antialiasing)
        pen_up = QPen(QColor("#38bdf8"), 2)
        painter.setPen(pen_up)
        painter.drawLine(2, 8, 6, 4)
        painter.drawLine(6, 4, 10, 8)
        painter.end()
        pix_up.save(up_path)
        self.arrow_up_path = up_path.replace("\\", "/")

        down_path = os.path.join(tempfile.gettempdir(), "arrow_down.png")
        pix_down = QPixmap(12, 12)
        pix_down.fill(Qt.transparent)
        painter = QPainter(pix_down)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(pen_up)
        painter.drawLine(2, 4, 6, 8)
        painter.drawLine(6, 8, 10, 4)
        painter.end()
        pix_down.save(down_path)
        self.arrow_down_path = down_path.replace("\\", "/")

    def _get_theme(self):
        return f"""
        QMainWindow, QWidget#centralWidget {{ 
            background-color: #020617; 
            border: 2px solid #1e293b; 
            border-radius: 14px; 
        }}
        QWidget#contentWidget {{ 
            background-color: #0f172a; 
            border-bottom-left-radius: 12px;
            border-bottom-right-radius: 12px;
        }}
        QFrame#card {{
            background-color: #1e293b;
            border: 1px solid #334155;
            border-radius: 8px;
            padding: 10px;
        }}
        QLabel {{ 
            color: #94a3b8; 
            font-family: '楷体'; 
            font-size: 11pt; 
        }}

        QCheckBox {{ 
            color: #e2e8f0; 
            font-family: '楷体'; 
            font-size: 11pt;
            spacing: 8px;
        }}
        QCheckBox::indicator {{ 
            width: 18px; 
            height: 18px; 
            border-radius: 4px;
            border: 1px solid #475569;
            background-color: #0f172a;
        }}
        QCheckBox::indicator:hover {{ border: 1px solid #38bdf8; }}
        QCheckBox::indicator:checked {{ 
            background-color: #10b981;
            border: 1px solid #10b981;
            image: url({self.check_icon_path});
        }}

        QLineEdit, QSpinBox {{ 
            background-color: #0f172a; 
            color: #e2e8f0; 
            border: 1px solid #334155; 
            border-radius: 4px; 
            padding: 4px 6px; 
            font-family: 'Consolas';
            font-size: 11pt;
        }}
        QLineEdit:focus, QSpinBox:focus {{ border: 1px solid #38bdf8; }}

        QSpinBox::up-button {{
            subcontrol-origin: border; subcontrol-position: top right; width: 22px;
            border-left: 1px solid #334155; background-color: #1e293b; border-top-right-radius: 4px;
        }}
        QSpinBox::down-button {{
            subcontrol-origin: border; subcontrol-position: bottom right; width: 22px;
            border-left: 1px solid #334155; background-color: #1e293b; border-bottom-right-radius: 4px;
        }}
        QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background-color: #475569; }}
        QSpinBox::up-arrow {{ image: url({self.arrow_up_path}); width: 12px; height: 12px; }}
        QSpinBox::down-arrow {{ image: url({self.arrow_down_path}); width: 12px; height: 12px; }}

        QPushButton {{ 
            background-color: #0ea5e9; 
            color: white; 
            border: none; 
            border-radius: 6px; 
            padding: 6px 16px; 
            font-weight: bold; 
            font-family: '楷体'; 
            font-size: 11pt;
        }}
        QPushButton:hover {{ background-color: #0284c7; }}
        QPushButton:disabled {{ background-color: #475569; color: #94a3b8; }}

        QPushButton#btn_analyze {{ background-color: #8b5cf6; }}
        QPushButton#btn_analyze:hover {{ background-color: #7c3aed; }}

        QTreeWidget {{ 
            background-color: #0f172a; 
            color: #cbd5e1; 
            border: 1px solid #334155; 
            border-radius: 6px; 
            font-family: '楷体';
            font-size: 11pt; 
            outline: none;
        }}
        QTreeWidget::item {{ padding: 4px; border-bottom: 1px solid #1e293b; }}
        QTreeWidget::item:selected {{ background-color: #1e40af; color: white; }}
        QTreeWidget::item:hover {{ background-color: #1e293b; }}
        QHeaderView::section {{ 
            background-color: #1e293b; 
            color: #38bdf8; 
            border: none; 
            padding: 6px; 
            font-weight: bold;
            font-family: '楷体';
            font-size: 11pt;
        }}

        QPushButton#navBtn {{
            background-color: #1e293b; color: #94a3b8; border: 1px solid #334155;
            border-radius: 8px; font-weight: bold; padding: 6px 18px; font-family: '楷体'; font-size: 11pt;
        }}
        QPushButton#navBtn:hover {{ background-color: #273449; color: #e2e8f0; }}
        QPushButton#navBtn:checked {{ background-color: #0ea5e9; color: #ffffff; border: 1px solid #38bdf8; }}
        QPushButton#miniBtn {{
            background-color: #334155; color: #cbd5e1; border-radius: 4px;
            font-size: 10pt; padding: 3px 10px; font-weight: normal;
        }}
        QPushButton#miniBtn:hover {{ background-color: #475569; color: #ffffff; }}
        QPushButton#btn_ghost {{
            background-color: #1e293b; color: #cbd5e1; border: 1px solid #334155;
        }}
        QPushButton#btn_ghost:hover {{ background-color: #273449; color: #ffffff; }}
        QLabel#cardTitle {{ color: #38bdf8; font-size: 12pt; font-weight: bold; }}
        QLabel#hint {{ color: #64748b; font-size: 9.5pt; }}
        QLabel#stateLabel {{ color: #10b981; font-size: 10.5pt; }}
        QListWidget#timeList {{
            background-color: #020617; color: #38bdf8; border: 1px solid #334155;
            border-radius: 6px; font-family: 'Consolas'; font-size: 11pt; outline: none;
        }}
        QListWidget#timeList::item {{ padding: 4px 8px; }}
        QListWidget#timeList::item:selected {{ background-color: #1e40af; color: #ffffff; }}
        QTimeEdit {{
            background-color: #0f172a; color: #e2e8f0; border: 1px solid #334155;
            border-radius: 4px; padding: 4px 6px; font-family: 'Consolas'; font-size: 11pt;
        }}
        QTimeEdit:focus {{ border: 1px solid #38bdf8; }}
        QStackedWidget {{ background: transparent; }}
        QTextEdit {{ 
            background-color: #000000; 
            color: #10b981; 
            border: 1px solid #1e293b; 
            border-radius: 6px; 
            font-family: '楷体'; 
            font-size: 11pt; 
            padding: 8px;
        }}
        """

    def log(self, msg, level="info"):
        color = {
            "info": "#38bdf8", "success": "#10b981",
            "warn": "#f59e0b", "error": "#ef4444", "detail": "#94a3b8"
        }.get(level, "#e2e8f0")
        prefix = {"info": "【ℹ️】", "success": "【✅】", "warn": "【⚠️】", "error": "【❌️】", "detail": "[>>]"}.get(level, "")
        t = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(
            f'<span style="color:#64748b;">[{t}]</span> <span style="color:{color}; font-weight:bold;">{prefix}</span> <span style="color:{color};">{msg}</span>')
        self.log_text.ensureCursorVisible()

    def on_save_api(self):
        key = self.txt_api.text().strip()
        self.config["deepseek_api_key"] = key
        save_config(self.config)
        self.log("DeepSeek API Key 已保存。", "success")

    # ================= 状态与设置 =================
    def set_state(self, text, color="#10b981"):
        self.lbl_task_state.setText(text)
        self.lbl_task_state.setStyleSheet(f"color:{color}; font-size:10.5pt;")

    def collect_settings(self):
        return {
            "deepseek_api_key": self.txt_api.text().strip(),
            "top_n": self.spin_top.value(),
            "sources": [s for s, c in self.source_checks.items() if c.isChecked()],
            "auto_analyze": self.chk_auto_analyze.isChecked(),
            "schedule_enabled": self.chk_schedule.isChecked(),
            "schedule_times": sorted(set(self.schedule_times)),
            "schedule_open_report": self.chk_sched_open.isChecked(),
            "autostart": self.chk_autostart.isChecked(),
        }

    def apply_settings(self):
        cfg = self.config or {}
        self.spin_top.setValue(int(cfg.get("top_n", 15) or 15))
        saved_src = cfg.get("sources") or []
        for name, chk in self.source_checks.items():
            chk.setChecked((name in saved_src) if saved_src else True)
        self.chk_auto_analyze.setChecked(bool(cfg.get("auto_analyze", True)))
        self.chk_schedule.setChecked(bool(cfg.get("schedule_enabled", False)))
        self.schedule_times = sorted(set(cfg.get("schedule_times") or []))
        self.refresh_time_list()
        self.chk_sched_open.setChecked(bool(cfg.get("schedule_open_report", True)))
        want_auto = bool(cfg.get("autostart", False))
        self.chk_autostart.blockSignals(True)
        self.chk_autostart.setChecked(want_auto)
        self.chk_autostart.blockSignals(False)
        self.set_autostart(want_auto)

    def on_save_settings(self):
        self.config.update(self.collect_settings())
        save_config(self.config)
        self.log("配置已保存。", "success")
        self.set_state("✅ 配置已保存")

    # ================= 定时任务 =================
    def refresh_time_list(self):
        self.list_times.clear()
        for t in sorted(self.schedule_times):
            self.list_times.addItem(t)

    def on_add_time(self):
        t = "{:02d}:{:02d}".format(self.spin_hour.value(), self.spin_min.value())
        if t in self.schedule_times:
            self.log(f"时间点 {t} 已存在。", "warn")
            return
        self.schedule_times.append(t)
        self.refresh_time_list()
        self.chk_schedule.setChecked(True)
        self.config.update(self.collect_settings())
        save_config(self.config)
        self.log(f"已添加定时点 {t}。", "success")

    def on_remove_time(self):
        item = self.list_times.currentItem()
        if not item:
            self.log("请先在列表中选择要删除的时间点。", "warn")
            return
        t = item.text()
        if t in self.schedule_times:
            self.schedule_times.remove(t)
        self.refresh_time_list()
        self.config.update(self.collect_settings())
        save_config(self.config)
        self.log(f"已删除定时点 {t}。", "info")

    def _tick_schedule(self):
        if not self.chk_schedule.isChecked() or not self.schedule_times:
            return
        now = datetime.now()
        cur = now.strftime("%H:%M")
        if cur not in self.schedule_times:
            return
        key = now.strftime("%Y-%m-%d %H:%M")
        if key == self._last_fired:
            return
        self._last_fired = key
        self.log(f"⏰ 定时任务触发（{cur}）", "warn")
        self.switch_page(0)
        self.on_start_crawl(True)

    # ================= 抓取 / 导出 / 分析 =================
    def on_start_crawl(self, scheduled=False):
        if self.crawl_worker and self.crawl_worker.isRunning():
            self.log("已有抓取任务在运行，本次触发已忽略。", "warn")
            return

        selected = [s for s, chk in self.source_checks.items() if chk.isChecked()]
        if not selected:
            if not scheduled:
                ModernDialog("提示", "请至少勾选一个新闻源！", parent=self).exec()
            self.log("未勾选新闻源，取消抓取。", "error")
            return

        self._scheduled_run = scheduled

        if self.chk_auto_analyze.isChecked() and not self.txt_api.text().strip():
            if scheduled:
                self.log("未配置 API Key，本次仅抓取不分析。", "warn")
            else:
                ModernDialog("提示", "已开启自动 AI 分析，请先在「配置」里填写 DeepSeek API Key。", parent=self).exec()
                self.switch_page(1)
                return

        self.btn_crawl.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.tree.clear()
        self.crawled_data.clear()
        self.set_state("⏳ 抓取中…", "#38bdf8")

        self.crawl_worker = CrawlWorker(selected, self.spin_top.value())
        self.crawl_worker.log_signal.connect(self.log)
        self.crawl_worker.data_signal.connect(self.on_data_crawled)
        self.crawl_worker.finished_signal.connect(self.on_crawl_finished)
        self.crawl_worker.start()

    def on_data_crawled(self, items):
        self.crawled_data = items
        for it in items:
            tree_item = QTreeWidgetItem([it["source"], str(it["rank"]), it["title"], it["hot"]])
            tree_item.setToolTip(2, it["title"])
            self.tree.addTopLevelItem(tree_item)

    def on_crawl_finished(self, success):
        self.btn_crawl.setEnabled(True)
        if not self.crawled_data:
            self.set_state("⚠️ 未获取到数据", "#f59e0b")
            return

        self.btn_export.setEnabled(True)
        self.set_state("✅ 抓取完成")
        if self.chk_auto_analyze.isChecked():
            self.log("抓取完成，按配置自动进入 AI 分析…", "info")
            self.on_analyze()

    def on_export(self):
        if not self.crawled_data: return
        path, _ = QFileDialog.getSaveFileName(self, "保存CSV",
                                              os.path.join(BASE_DIR, "hotspots", f"原始热搜_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"),
                                              "CSV Files (*.csv)")
        if not path: return

        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["平台", "排名", "标题", "热度", "链接"])
                for it in self.crawled_data:
                    writer.writerow([it["source"], it["rank"], it["title"], it["hot"], it["url"]])
            self.log(f"数据已导出至: {path}", "success")
        except Exception as e:
            self.log(f"导出失败: {e}", "error")

    def on_analyze(self):
        api_key = self.txt_api.text().strip()
        if not api_key:
            self.log("缺少 DeepSeek API Key，跳过 AI 分析。", "error")
            return
        if not self.crawled_data:
            self.log("没有可分析的数据，请先抓取。", "error")
            return

        self.btn_crawl.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.set_state("🧠 AI 分析中…", "#8b5cf6")

        self.analyze_worker = AnalyzeWorker(self.crawled_data, api_key)
        self.analyze_worker.log_signal.connect(self.log)
        self.analyze_worker.cost_signal.connect(self.on_cost)
        self.analyze_worker.finished_signal.connect(self.on_analyze_finished)
        self.analyze_worker.start()

    def on_analyze_finished(self, success, filepath):
        self.btn_crawl.setEnabled(True)
        self.btn_export.setEnabled(True if self.crawled_data else False)

        if not (success and filepath):
            self.set_state("❌ 分析失败", "#ef4444")
            return

        self.latest_report = filepath
        self.btn_open_report.setEnabled(True)
        self.set_state("✅ 报告已生成")

        if self._scheduled_run:
            self.log(f"定时任务完成，报告已生成：{filepath}", "success")
            if self.chk_sched_open.isChecked():
                file_url = "file:///" + os.path.abspath(filepath).replace("\\", "/")
                webbrowser.open(file_url)
                tip = f"报告已生成并已打开：{os.path.basename(filepath)}"
            else:
                tip = f"报告已生成（未自动打开）：{os.path.basename(filepath)}"
            if self.tray and self.tray.isVisible():
                self.tray.showMessage("定时任务已完成", tip, QSystemTrayIcon.Information, 4000)
        else:
            file_url = "file:///" + os.path.abspath(filepath).replace("\\", "/")
            webbrowser.open(file_url)
            ModernDialog("分析完成", f"AI 分析报告已生成，并已在浏览器中打开！\n\n保存路径：{filepath}",
                         parent=self).exec()

    # ================= 托盘常驻 =================
    def _init_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.log("系统托盘不可用，关闭窗口将直接退出。", "warn")
            return

        icon = QIcon(ICON_FILE) if os.path.exists(ICON_FILE) else self.style().standardIcon(QStyle.SP_ComputerIcon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("全网热点聚合与 AI 智能分析系统")

        menu = QMenu()
        act_show = menu.addAction("🏠 显示主界面")
        act_show.triggered.connect(self.show_from_tray)
        act_run = menu.addAction("🚀 立即抓取")
        act_run.triggered.connect(lambda: self.on_start_crawl(False))
        act_report = menu.addAction("📄 打开最新报告")
        act_report.triggered.connect(self.on_open_latest_report)
        menu.addSeparator()
        act_about = menu.addAction("ℹ️ 关于")
        act_about.triggered.connect(self.show_about)
        menu.addSeparator()
        act_quit = menu.addAction("🚪 退出程序")
        act_quit.triggered.connect(self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_from_tray()

    def show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        self._quitting = True
        self._save_now()
        self.schedule_timer.stop()
        if self.tray:
            self.tray.hide()
        if self.crawl_worker and self.crawl_worker.isRunning():
            self.crawl_worker.stop()
            self.crawl_worker.wait(3000)
        if self.analyze_worker and self.analyze_worker.isRunning():
            self.analyze_worker.terminate()
            self.analyze_worker.wait(3000)
        QApplication.instance().quit()

    # ================= 开机自启 =================
    @staticmethod
    def _autostart_cmd():
        if getattr(sys, "frozen", False):
            return '"{}"'.format(sys.executable)
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        exe = pyw if os.path.exists(pyw) else sys.executable
        return '"{}" "{}"'.format(exe, os.path.abspath(__file__))

    def set_autostart(self, enabled):
        if os.name != "nt":
            return False
        import winreg
        run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        name = "HotspotAI"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_ALL_ACCESS) as key:
                if enabled:
                    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, self._autostart_cmd())
                else:
                    try:
                        winreg.DeleteValue(key, name)
                    except FileNotFoundError:
                        pass
            return True
        except Exception as e:
            self.log(f"设置开机自启失败：{e}", "error")
            return False

    def on_toggle_autostart(self, checked):
        if self.set_autostart(checked):
            self.log("已开启开机自启，登录 Windows 后自动在托盘运行。" if checked else "已关闭开机自启。",
                     "success" if checked else "info")
            self.config.update(self.collect_settings())
            save_config(self.config)

    def _save_now(self):
        try:
            self.config.update(self.collect_settings())
            save_config(self.config)
        except Exception:
            pass

    def on_cost(self, cost):
        self.session_cost += cost
        self.log(f"本次运行累计花费 ≈ ¥{self.session_cost:.4f}", "detail")

    def on_open_latest_report(self):
        if self.latest_report and os.path.exists(self.latest_report):
            webbrowser.open("file:///" + os.path.abspath(self.latest_report).replace("\\", "/"))
            return
        reports = sorted(glob.glob(os.path.join(BASE_DIR, "hotspots", "AI分析_*.html")))
        if reports:
            self.latest_report = reports[-1]
            webbrowser.open("file:///" + os.path.abspath(self.latest_report).replace("\\", "/"))
            self.log(f"打开最近一份报告：{os.path.basename(self.latest_report)}", "info")
        else:
            self.log("还没有生成过报告。", "warn")

    def closeEvent(self, event):
        self._save_now()
        if not self._quitting and self.tray and self.tray.isVisible():
            event.ignore()
            self.hide()
            self.tray.showMessage("仍在后台运行",
                                  "窗口已收进系统托盘，定时任务照常生效；右键托盘图标可退出。",
                                  QSystemTrayIcon.Information, 3000)
            return
        self.quit_app()
        event.accept()

    def toggle_max_restore(self):
        if self.is_maximized:
            self.showNormal()
            self.is_maximized = False
            self.title_bar.btn_max.setText("❐")
        else:
            self.showMaximized()
            self.is_maximized = True
            self.title_bar.btn_max.setText("❐")

    def show_about(self):
        html = (
            "<div style='font-family:楷体; font-size:11pt; color:#1f2937;'>"
            f"<p style='font-size:13pt; font-weight:bold; color:#0284c7; margin:0 0 6px 0;'>{APP_NAME}</p>"
            f"<p style='margin:0 0 10px 0; color:#64748b; font-size:10pt;'>版本 v{APP_VERSION} · {APP_SHORT}</p>"
            f"<p style='margin:0 0 12px 0;'>{APP_DESC}</p>"
            f"<p style='margin:0 0 4px 0;'><b>作者：</b>{APP_AUTHOR}</p>"
            "<p style='margin:0 0 4px 0;'><b>许可：</b>MIT License</p>"
            f"<p style='margin:14px 0 0 0; font-size:9.5pt; color:#94a3b8;'>{APP_COPYRIGHT}</p>"
            f"<p style='margin:8px 0 0 0; font-size:9.5pt; color:#a1a8b5;'>{APP_DISCLAIMER}</p>"
            "</div>"
        )
        ModernDialog(f"关于 · {APP_SHORT}", html, parent=self).exec()

    def _detect_edge(self, pos):
        m = self.resize_margin
        x, y = pos.x(), pos.y()
        w, h = self.width(), self.height()
        parts = []
        if x <= m: parts.append('l')
        if x >= w - m: parts.append('r')
        if y <= m: parts.append('t')
        if y >= h - m: parts.append('b')
        return ''.join(parts) if parts else None

    def _cursor_for_edge(self, edge):
        if not edge: return None
        if edge in ('t', 'b'): return Qt.SizeVerCursor
        if edge in ('l', 'r'): return Qt.SizeHorCursor
        if edge in ('tl', 'br'): return Qt.SizeFDiagCursor
        if edge in ('tr', 'bl'): return Qt.SizeBDiagCursor
        return None

    def eventFilter(self, obj, event):
        et = event.type()
        if et == QEvent.MouseMove:
            if self._resize_edge:
                gp = event.globalPosition().toPoint()
                delta = gp - self._drag_start
                geo = QRect(self._drag_geo)
                if 'l' in self._resize_edge: geo.setLeft(geo.left() + delta.x())
                if 'r' in self._resize_edge: geo.setRight(geo.right() + delta.x())
                if 't' in self._resize_edge: geo.setTop(geo.top() + delta.y())
                if 'b' in self._resize_edge: geo.setBottom(geo.bottom() + delta.y())
                if geo.width() >= self.minimumWidth() and geo.height() >= self.minimumHeight():
                    self.setGeometry(geo)
                return True
            if self.isVisible():
                local = self.mapFromGlobal(event.globalPosition().toPoint())
                if self.rect().contains(local):
                    edge = self._detect_edge(local)
                    cursor = self._cursor_for_edge(edge)
                    if cursor != self._current_cursor:
                        if self._current_cursor is not None:
                            QApplication.restoreOverrideCursor()
                        if cursor is not None:
                            QApplication.setOverrideCursor(cursor)
                        self._current_cursor = cursor
                elif self._current_cursor is not None:
                    QApplication.restoreOverrideCursor()
                    self._current_cursor = None
        elif et == QEvent.MouseButtonPress:
            if event.button() == Qt.LeftButton and self.isVisible():
                local = self.mapFromGlobal(event.globalPosition().toPoint())
                if self.rect().contains(local):
                    edge = self._detect_edge(local)
                    if edge:
                        self._resize_edge = edge
                        self._drag_start = event.globalPosition().toPoint()
                        self._drag_geo = self.geometry()
                        return True
        elif et == QEvent.MouseButtonRelease:
            if self._resize_edge:
                self._resize_edge = None
                return True
        return super().eventFilter(obj, event)

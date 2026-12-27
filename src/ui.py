"""小窗界面。"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QDesktopServices, QFont
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QSlider, QSpinBox, QTextEdit, QVBoxLayout, QWidget)

from audio_stream import app_dir
from worker import TranscribeWorker

MODELS = ["auto", "large-v3-turbo", "medium", "small", "base"]
LANGS = [("中文", "zh"), ("自动检测", "auto"), ("英语", "en"), ("日语", "ja"), ("韩语", "ko")]


def get_model_cache_dir() -> str:
    if os.environ.get("HF_HUB_CACHE"):
        return os.environ["HF_HUB_CACHE"]
    if os.environ.get("HF_HOME"):
        return os.path.join(os.environ["HF_HOME"], "hub")
    cache_home = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(cache_home, "huggingface", "hub")


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("B站直播实时转写")
        self.resize(560, 520)
        self.worker: TranscribeWorker | None = None
        self.out_dir = os.path.join(app_dir(), "transcripts")
        # 记录已显示条目，支持随时切换界面时间戳显示
        self._entries: list[tuple[str | None, str]] = []

        self.room = QLineEdit()
        self.room.setPlaceholderText("粘贴直播间链接或房间号，如 https://live.bilibili.com/12345")
        self.model = QComboBox()
        self.model.addItems(MODELS)
        self.lang = QComboBox()
        for label, code in LANGS:
            self.lang.addItem(label, code)
        self.btn = QPushButton("开始转写")
        self.btn.clicked.connect(self.toggle)
        self.follow = QCheckBox("下播后自动等待并续录下一场")
        self.follow.setChecked(True)
        self.mirror = QCheckBox("使用国内镜像下载模型")
        self.mirror.setChecked(True)
        self.top = QCheckBox("窗口置顶")
        self.top.toggled.connect(self.set_top)
        self.ui_ts = QCheckBox("界面显示时间戳")
        self.ui_ts.setChecked(True)
        self.ui_ts.toggled.connect(self.rerender_view)
        self.txt_ts = QCheckBox("TXT保存时间戳")
        self.txt_ts.setChecked(True)
        self.txt_ts.toggled.connect(self.on_txt_ts_toggled)
        self._text_color = QColor("#111111")
        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(28, 22)
        self.color_btn.setToolTip("选择实时转写文字颜色")
        self.color_btn.clicked.connect(self.choose_text_color)
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(30, 100)
        self.opacity_slider.setValue(100)
        self.opacity_slider.setFixedWidth(120)
        self.opacity_slider.valueChanged.connect(self.apply_opacity)
        self.opacity_label = QLabel("100%")
        self.font_size = QSpinBox()
        self.font_size.setRange(10, 40)
        self.font_size.setValue(14)
        self.font_size.valueChanged.connect(self.apply_font)
        model_dir_btn = QPushButton("打开模型目录")
        model_dir_btn.clicked.connect(self.open_model_dir)
        open_btn = QPushButton("打开文稿目录")
        open_btn.clicked.connect(self.open_dir)
        self.status = QLabel("就绪")
        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.apply_font()
        self.apply_text_color()

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("直播间"))
        row1.addWidget(self.room, 1)
        row1.addWidget(self.btn)
        row2 = QHBoxLayout()
        for w in (QLabel("模型"), self.model, QLabel("语言"), self.lang):
            row2.addWidget(w)
        row2.addStretch(1)
        row2.addWidget(model_dir_btn)
        row2.addWidget(open_btn)
        row3 = QHBoxLayout()
        for w in (self.follow, self.mirror, self.top):
            row3.addWidget(w)
        row3.addStretch(1)
        row4 = QHBoxLayout()
        for w in (self.ui_ts, self.txt_ts):
            row4.addWidget(w)
        row4.addStretch(1)
        row5 = QHBoxLayout()
        row5.addWidget(QLabel("字号"))
        row5.addWidget(self.font_size)
        row5.addSpacing(12)
        row5.addWidget(QLabel("字体颜色"))
        row5.addWidget(self.color_btn)
        row5.addSpacing(12)
        row5.addWidget(QLabel("窗口透明度"))
        row5.addWidget(self.opacity_slider)
        row5.addWidget(self.opacity_label)
        row5.addStretch(1)

        lay = QVBoxLayout(self)
        lay.addLayout(row1)
        lay.addLayout(row2)
        lay.addLayout(row3)
        lay.addLayout(row4)
        lay.addLayout(row5)
        lay.addWidget(self.view, 1)
        lay.addWidget(self.status)

    def apply_font(self):
        self.view.setFont(QFont("Microsoft YaHei", self.font_size.value()))

    def apply_text_color(self):
        hex_color = self._text_color.name()
        self.view.setStyleSheet(f"QTextEdit {{ color: {hex_color}; }}")
        self.color_btn.setStyleSheet(
            f"background-color: {hex_color}; border: 1px solid #888; border-radius: 3px;"
        )

    def choose_text_color(self):
        color = QColorDialog.getColor(self._text_color, self, "选择字体颜色")
        if color.isValid():
            self._text_color = color
            self.apply_text_color()

    def apply_opacity(self, value: int):
        self.setWindowOpacity(value / 100.0)
        self.opacity_label.setText(f"{value}%")

    def set_top(self, on: bool):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self.show()

    def open_dir(self):
        os.makedirs(self.out_dir, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.out_dir))

    def open_model_dir(self):
        d = get_model_cache_dir()
        os.makedirs(d, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def toggle(self):
        if self.worker and self.worker.isRunning():
            self.btn.setEnabled(False)
            self.status.setText("正在停止…")
            self.worker.stop()
            return
        text = self.room.text().strip()
        if not text:
            QMessageBox.warning(self, "提示", "请先输入直播间链接或房间号")
            return
        self._entries.clear()
        self.view.clear()
        self.worker = TranscribeWorker(text, self.model.currentText(), self.lang.currentData(),
                                       self.out_dir, self.mirror.isChecked(), self.follow.isChecked(),
                                       txt_timestamp=self.txt_ts.isChecked())
        self.worker.status.connect(self.status.setText)
        self.worker.line.connect(self.append_meta)
        self.worker.transcript.connect(self.append_transcript)
        self.worker.failed.connect(lambda m: QMessageBox.critical(self, "出错", m))
        self.worker.finished.connect(self.on_finished)
        self.worker.start()
        self.btn.setText("停止")

    def _format_entry(self, ts: str | None, text: str) -> str:
        if ts is not None and self.ui_ts.isChecked():
            return f"[{ts}] {text}"
        return text

    def append_meta(self, s: str):
        self._entries.append((None, s))
        self.view.append(s)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())

    def append_transcript(self, ts: str, text: str):
        self._entries.append((ts, text))
        self.view.append(self._format_entry(ts, text))
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())

    def rerender_view(self):
        lines = [self._format_entry(ts, text) for ts, text in self._entries]
        self.view.setPlainText("\n".join(lines))
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())

    def on_txt_ts_toggled(self, on: bool):
        if self.worker is not None:
            self.worker.set_txt_timestamp(on)

    def on_finished(self):
        self.btn.setText("开始转写")
        self.btn.setEnabled(True)

    def closeEvent(self, e):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(5000)
        e.accept()

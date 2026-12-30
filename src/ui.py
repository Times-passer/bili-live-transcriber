"""小窗界面。"""
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontDatabase, QTextBlockFormat, QTextCursor
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QAbstractSpinBox, QCheckBox, QColorDialog, QComboBox, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSlider, QSpinBox,
                               QTextEdit, QVBoxLayout, QWidget)

from app_audio import list_audio_apps
from audio_stream import app_dir
from device_audio import find_cable_output_apps, list_input_devices, open_app_volume_settings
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


def get_config_path() -> str:
    return os.path.join(app_dir(), "config.json")


def load_config() -> dict:
    try:
        with open(get_config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(cfg: dict):
    try:
        with open(get_config_path(), "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


COOKIE_HELP_TEXT = (
    "【为什么需要 Cookie？】\n"
    "普通公开直播不需要填写；只有「充电专属 / 付费 / 需登录」的直播间，"
    "B站要求验证账号权限才会下发直播流。\n\n"
    "【快速获取 SESSDATA 的步骤（Chrome / Edge 通用）】\n"
    "1. 在浏览器中打开该 B站直播间，确认已登录且能正常观看。\n"
    "2. 按 F12 打开开发者工具。\n"
    "3. 切换到「应用」（英文界面为 Application）选项卡。\n"
    "4. 左侧展开「Cookie」→ 点击「https://live.bilibili.com」。\n"
    "5. 在列表中找到名称为 SESSDATA 的那一行。\n"
    "6. 双击它的「值（Value）」列，全选并复制。\n"
    "7. 粘贴到本软件的 Cookie 输入框即可（直接粘贴那串值，无需自己加 SESSDATA=）。\n\n"
    "【安全提示】\n"
    "• Cookie 等同于你的临时登录凭据，请勿发给他人或截图外传。\n"
    "• 本软件仅把它保存在同目录的 config.json 中（已被 .gitignore 忽略，不会上传）。\n"
    "• 如果在网页端退出登录或过期，重新按上述步骤复制一份覆盖即可。"
)


VBCABLE_HELP_TEXT = (
    "【为什么用 VB-Cable 分流？】\n"
    "Windows 10（Build 19045）不支持系统级「按应用回环抓取」，"
    "通过 VB-Cable 虚拟声卡可以把浏览器声音单独送到虚拟线路，做到不混入游戏声音。\n\n"
    "【快速设置步骤（只需设置一次）】\n"
    "1. 安装免费版 VB-Cable（右键 VBCABLE_Setup_x64.exe → 以管理员身份运行，装完重启电脑）：\n"
    "   https://vb-audio.com/Cable/\n"
    "2. 播放直播时，右键任务栏喇叭 →「打开声音设置(E)」→「高级声音选项」→「应用音量和设备首选项」"
    "→ 将浏览器（如 360极速浏览器X / Chrome / Edge）的「输出」改为「CABLE Input (VB-Audio Virtual Cable)」。\n"
    "3. 如需自己同时听到声音：右键任务栏喇叭 →「声音(S)」（或 Win+R 输入 mmsys.cpl）→「录制」"
    "→ 双击「CABLE Output」→「侦听」→ 勾选「侦听此设备」→ 选择你的扬声器/耳机 → 点「确定」保存。\n"
    "4. 打开本软件，默认即为「按音频设备抓取」模式，点「刷新设备」选中带 🔌 的「CABLE Output」，"
    "点「开始转写」即可（游戏声音不会被混入）。\n\n"
    "【常见易错点】\n"
    "• 浏览器「输出」必须选「CABLE Input」，不要选「CABLE In 16ch」（选错会导致自己听不到且软件抓不到声音）。\n"
    "• 浏览器「输入」保持「默认」，不要选「CABLE Output」（防止网页调用麦克风时产生回声）。\n"
    "• 系统顶部全局「输入」保持平时的麦克风，不要改成「CABLE Output」（避免游戏/聊天开麦变成直播声）。\n"
    "• 设置好后可在「声音(S)」→「录制」中确认播放直播时「CABLE Output」右侧绿色音量条在跳动。"
)


DARK_PALETTE = {
    "bg": "#1e1f22",
    "fg": "#e6e6e6",
    "input_bg": "#2b2d30",
    "border": "#45484d",
    "sel_bg": "#3f434a",
    "btn_bg": "#33363b",
    "btn_border": "#4a4d52",
    "btn_hover": "#40444b",
    "btn_pressed": "#2a2d31",
    "disabled_fg": "#7a7d82",
    "disabled_bg": "#26282c",
    "scroll_handle": "#4f5359",
    "scroll_hover": "#646970",
}

LIGHT_PALETTE = {
    "bg": "#f3f4f6",
    "fg": "#1e1f22",
    "input_bg": "#ffffff",
    "border": "#c5c8ce",
    "sel_bg": "#dce6f5",
    "btn_bg": "#ffffff",
    "btn_border": "#bfc3ca",
    "btn_hover": "#e9ecf0",
    "btn_pressed": "#dde1e7",
    "disabled_fg": "#9aa0a6",
    "disabled_bg": "#ebedf0",
    "scroll_handle": "#c2c6cc",
    "scroll_hover": "#a8adb5",
}


def build_theme_style(p: dict) -> str:
    """深浅色共用同一套盒模型尺寸，避免切换主题时控件高度/宽度抖动。"""
    return f"""
QWidget {{ background-color: {p['bg']}; color: {p['fg']}; }}
QLineEdit, QComboBox, QSpinBox, QTextEdit {{
    background-color: {p['input_bg']}; color: {p['fg']};
    border: 1px solid {p['border']}; border-radius: 3px; padding: 2px 4px;
}}
QComboBox QAbstractItemView {{
    background-color: {p['input_bg']}; color: {p['fg']};
    selection-background-color: {p['sel_bg']};
}}
QPushButton {{
    background-color: {p['btn_bg']}; color: {p['fg']};
    border: 1px solid {p['btn_border']}; border-radius: 3px; padding: 3px 8px;
}}
QPushButton:hover {{ background-color: {p['btn_hover']}; }}
QPushButton:pressed {{ background-color: {p['btn_pressed']}; }}
QPushButton:disabled {{ color: {p['disabled_fg']}; background-color: {p['disabled_bg']}; }}
QCheckBox:disabled {{ color: {p['disabled_fg']}; }}
QScrollBar:vertical {{ background: {p['bg']}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['scroll_handle']}; border-radius: 4px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {p['scroll_hover']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("B站直播实时转写")
        self.resize(560, 560)
        self.worker: TranscribeWorker | None = None
        self.out_dir = os.path.join(app_dir(), "transcripts")
        self._cfg = load_config()
        self._loading_cfg = True
        # 记录已显示条目，支持随时切换界面时间戳显示
        self._entries: list[tuple[str | None, str]] = []

        self.room = QLineEdit()
        self.room.setPlaceholderText("粘贴直播间链接或房间号，如 https://live.bilibili.com/12345")
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("按音频设备抓取（VB-Cable 分流 / Win10 可用）", "device")
        self.mode_combo.addItem("按应用抓取声音（充电/加密/任意网页，仅 Win11）", "app")
        self.mode_combo.addItem("B站直播流（不混入游戏声音）", "bili")
        self.mode_combo.currentIndexChanged.connect(self.on_mode_changed)
        self.device_combo = QComboBox()
        self.device_refresh_btn = QPushButton("刷新设备")
        self.device_refresh_btn.clicked.connect(self.refresh_devices)
        self.check_route_btn = QPushButton("检查输出")
        self.check_route_btn.setToolTip("检查当前是否有软件输出到 VB-Cable，若没有则打开「应用音量和设备首选项」")
        self.check_route_btn.clicked.connect(self.check_cable_routing)
        vbcable_help_btn = QPushButton("VB-Cable 教程?")
        vbcable_help_btn.clicked.connect(self.show_vbcable_help)
        self.app_combo = QComboBox()
        self.app_refresh_btn = QPushButton("刷新应用")
        self.app_refresh_btn.clicked.connect(self.refresh_apps)
        self.cookie_input = QLineEdit(self._cfg.get("cookie", ""))
        self.cookie_input.setEchoMode(QLineEdit.Password)
        self.cookie_input.setPlaceholderText("仅充电/付费直播需要：粘贴 SESSDATA（仅存本地）")
        self.cookie_input.editingFinished.connect(self.save_cookie)
        self.cookie_toggle_btn = QPushButton("显示")
        self.cookie_toggle_btn.setCheckable(True)
        self.cookie_toggle_btn.setFixedWidth(52)
        self.cookie_toggle_btn.toggled.connect(self.toggle_cookie_echo)
        cookie_help_btn = QPushButton("如何获取?")
        cookie_help_btn.clicked.connect(self.show_cookie_help)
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
        self.dark_mode = QCheckBox("深色模式")
        self.dark_mode.setChecked(bool(self._cfg.get("dark_mode", True)))
        self.dark_mode.toggled.connect(self.on_dark_mode_toggled)
        self.ui_ts = QCheckBox("界面显示时间戳")
        self.ui_ts.setChecked(True)
        self.ui_ts.toggled.connect(self.rerender_view)
        self.txt_ts = QCheckBox("TXT保存时间戳")
        self.txt_ts.setChecked(True)
        self.txt_ts.toggled.connect(self.on_txt_ts_toggled)
        saved_color = self._cfg.get("text_color")
        self._has_custom_color = bool(saved_color) and QColor(str(saved_color)).isValid()
        self._text_color = QColor(str(saved_color)) if self._has_custom_color else QColor("#111111")
        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(28, 22)
        self.color_btn.setToolTip("选择实时转写文字颜色")
        self.color_btn.clicked.connect(self.choose_text_color)
        saved_opacity = max(30, min(100, int(self._cfg.get("opacity", 100))))
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(30, 100)
        self.opacity_slider.setValue(saved_opacity)
        self.opacity_slider.setFixedWidth(120)
        self.opacity_slider.valueChanged.connect(self.apply_opacity)
        self.opacity_label = QLabel(f"{saved_opacity}%")
        self.font_family = QComboBox()
        self.font_family.setMaximumWidth(150)
        preferred_fonts = ["Microsoft YaHei", "SimSun", "SimHei", "KaiTi", "FangSong", "DengXian", "NSimSun", "Segoe UI", "Consolas"]
        available = set(QFontDatabase.families())
        ordered_fonts = [f for f in preferred_fonts if f in available]
        for f in sorted(available):
            if f not in ordered_fonts and not f.startswith("@"):
                ordered_fonts.append(f)
        if not ordered_fonts:
            ordered_fonts = ["Microsoft YaHei"]
        self.font_family.addItems(ordered_fonts)
        saved_family = str(self._cfg.get("font_family", "Microsoft YaHei"))
        if saved_family in ordered_fonts:
            self.font_family.setCurrentText(saved_family)
        self.font_family.currentTextChanged.connect(self.apply_font)
        saved_size = max(10, min(40, int(self._cfg.get("font_size", 14))))
        self.font_size = QSpinBox()
        self.font_size.setRange(10, 40)
        self.font_size.setValue(saved_size)
        self.font_size.setAlignment(Qt.AlignCenter)
        self.font_size.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.font_size.setFixedWidth(40)
        self.font_size.valueChanged.connect(self.apply_font)
        self.font_dec_btn = QPushButton("−")
        self.font_dec_btn.setFixedSize(28, 24)
        self.font_dec_btn.setToolTip("减小字号")
        self.font_dec_btn.clicked.connect(self.font_size.stepDown)
        self.font_inc_btn = QPushButton("+")
        self.font_inc_btn.setFixedSize(28, 24)
        self.font_inc_btn.setToolTip("增大字号")
        self.font_inc_btn.clicked.connect(self.font_size.stepUp)
        saved_lh = max(100, min(250, int(self._cfg.get("line_height", 120))))
        self.line_height = QSpinBox()
        self.line_height.setRange(100, 250)
        self.line_height.setSingleStep(10)
        self.line_height.setSuffix("%")
        self.line_height.setValue(saved_lh)
        self.line_height.setFixedWidth(68)
        self.line_height.setToolTip("调节字幕行距（百分比）")
        self.line_height.valueChanged.connect(self.apply_line_height)
        self.font_bold = QCheckBox("加粗")
        self.font_bold.setChecked(bool(self._cfg.get("font_bold", False)))
        self.font_bold.toggled.connect(self.apply_font)
        self.font_italic = QCheckBox("斜体")
        self.font_italic.setChecked(bool(self._cfg.get("font_italic", False)))
        self.font_italic.toggled.connect(self.apply_font)
        model_dir_btn = QPushButton("打开模型目录")
        model_dir_btn.clicked.connect(self.open_model_dir)
        open_btn = QPushButton("打开文稿目录")
        open_btn.clicked.connect(self.open_dir)
        self.status = QLabel("就绪")
        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.apply_font()
        self.apply_text_color()

        row_mode = QHBoxLayout()
        row_mode.addWidget(QLabel("采集模式"))
        row_mode.addWidget(self.mode_combo, 1)
        row_mode.addWidget(self.btn)

        self.bili_panel = QWidget()
        bili_lay = QVBoxLayout(self.bili_panel)
        bili_lay.setContentsMargins(0, 0, 0, 0)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("直播间"))
        row1.addWidget(self.room, 1)
        row_cookie = QHBoxLayout()
        row_cookie.addWidget(QLabel("Cookie"))
        row_cookie.addWidget(self.cookie_input, 1)
        row_cookie.addWidget(self.cookie_toggle_btn)
        row_cookie.addWidget(cookie_help_btn)
        bili_lay.addLayout(row1)
        bili_lay.addLayout(row_cookie)

        self.device_panel = QWidget()
        dev_lay = QHBoxLayout(self.device_panel)
        dev_lay.setContentsMargins(0, 0, 0, 0)
        dev_lay.addWidget(QLabel("输入设备"))
        dev_lay.addWidget(self.device_combo, 1)
        dev_lay.addWidget(self.device_refresh_btn)
        dev_lay.addWidget(self.check_route_btn)
        dev_lay.addWidget(vbcable_help_btn)

        self.app_panel = QWidget()
        app_lay = QHBoxLayout(self.app_panel)
        app_lay.setContentsMargins(0, 0, 0, 0)
        app_lay.addWidget(QLabel("目标应用"))
        app_lay.addWidget(self.app_combo, 1)
        app_lay.addWidget(self.app_refresh_btn)

        row2 = QHBoxLayout()
        for w in (QLabel("模型"), self.model, QLabel("语言"), self.lang):
            row2.addWidget(w)
        row2.addStretch(1)
        row2.addWidget(model_dir_btn)
        row2.addWidget(open_btn)
        row3 = QHBoxLayout()
        for w in (self.follow, self.mirror, self.top, self.dark_mode):
            row3.addWidget(w)
        row3.addStretch(1)
        row4 = QHBoxLayout()
        for w in (self.ui_ts, self.txt_ts):
            row4.addWidget(w)
        row4.addStretch(1)
        row5 = QHBoxLayout()
        row5.addWidget(QLabel("字体"))
        row5.addWidget(self.font_family)
        row5.addSpacing(8)
        row5.addWidget(QLabel("字号"))
        row5.addWidget(self.font_dec_btn)
        row5.addWidget(self.font_size)
        row5.addWidget(self.font_inc_btn)
        row5.addSpacing(8)
        row5.addWidget(QLabel("行距"))
        row5.addWidget(self.line_height)
        row5.addStretch(1)
        row6 = QHBoxLayout()
        row6.addWidget(self.font_bold)
        row6.addWidget(self.font_italic)
        row6.addSpacing(12)
        row6.addWidget(QLabel("字体颜色"))
        row6.addWidget(self.color_btn)
        row6.addSpacing(12)
        row6.addWidget(QLabel("窗口透明度"))
        row6.addWidget(self.opacity_slider)
        row6.addWidget(self.opacity_label)
        row6.addStretch(1)

        lay = QVBoxLayout(self)
        lay.addLayout(row_mode)
        lay.addWidget(self.device_panel)
        lay.addWidget(self.bili_panel)
        lay.addWidget(self.app_panel)
        lay.addLayout(row2)
        lay.addLayout(row3)
        lay.addLayout(row4)
        lay.addLayout(row5)
        lay.addLayout(row6)
        lay.addWidget(self.view, 1)
        lay.addWidget(self.status)
        self.on_mode_changed()
        self.apply_theme(self.dark_mode.isChecked(), adjust_text=not self._has_custom_color)
        self.apply_opacity(saved_opacity)
        self.apply_line_height(saved_lh)
        self._loading_cfg = False

    def _save_pref(self, key: str, value):
        if getattr(self, "_loading_cfg", False):
            return
        self._cfg[key] = value
        save_config(self._cfg)

    def apply_font(self):
        family = self.font_family.currentText() or "Microsoft YaHei"
        size = self.font_size.value()
        bold = self.font_bold.isChecked()
        italic = self.font_italic.isChecked()
        font = QFont(family, size)
        font.setBold(bold)
        font.setItalic(italic)
        self.view.setFont(font)
        self._save_pref("font_family", family)
        self._save_pref("font_size", size)
        self._save_pref("font_bold", bold)
        self._save_pref("font_italic", italic)

    def apply_line_height(self, value: int):
        bar = self.view.verticalScrollBar()
        old_pos = bar.value()
        fmt = QTextBlockFormat()
        fmt.setLineHeight(float(value), QTextBlockFormat.ProportionalHeight.value)
        cursor = QTextCursor(self.view.document())
        cursor.select(QTextCursor.Document)
        cursor.mergeBlockFormat(fmt)
        bar.setValue(min(old_pos, bar.maximum()))
        self._save_pref("line_height", int(value))

    def apply_text_color(self):
        hex_color = self._text_color.name()
        p = DARK_PALETTE if self.dark_mode.isChecked() else LIGHT_PALETTE
        self.view.setStyleSheet(
            f"QTextEdit {{ background-color: {p['input_bg']}; color: {hex_color}; "
            f"border: 1px solid {p['border']}; border-radius: 3px; padding: 2px 4px; }}"
        )
        self.color_btn.setStyleSheet(
            f"background-color: {hex_color}; border: 1px solid #888; border-radius: 3px;"
        )

    def apply_theme(self, dark: bool, adjust_text: bool = False):
        p = DARK_PALETTE if dark else LIGHT_PALETTE
        self.setStyleSheet(build_theme_style(p))
        if adjust_text:
            cur = self._text_color.name().lower()
            if dark and cur == "#111111":
                self._text_color = QColor("#f0f0f0")
            elif not dark and cur == "#f0f0f0":
                self._text_color = QColor("#111111")
        self.apply_text_color()

    def on_dark_mode_toggled(self, dark: bool):
        self._cfg["dark_mode"] = dark
        save_config(self._cfg)
        self.apply_theme(dark, adjust_text=not self._has_custom_color)

    def choose_text_color(self):
        color = QColorDialog.getColor(self._text_color, self, "选择字体颜色")
        if color.isValid():
            self._text_color = color
            self._has_custom_color = True
            self._save_pref("text_color", color.name())
            self.apply_text_color()

    def apply_opacity(self, value: int):
        self.setWindowOpacity(value / 100.0)
        self.opacity_label.setText(f"{value}%")
        self._save_pref("opacity", int(value))

    def set_top(self, on: bool):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self.show()

    def on_mode_changed(self):
        mode = self.mode_combo.currentData()
        self.bili_panel.setVisible(mode == "bili")
        self.app_panel.setVisible(mode == "app")
        self.device_panel.setVisible(mode == "device")
        self.follow.setEnabled(mode == "bili")
        if mode == "app" and self.app_combo.count() == 0:
            self.refresh_apps()
        elif mode == "device" and self.device_combo.count() == 0:
            self.refresh_devices()

    def refresh_devices(self):
        self.device_combo.clear()
        try:
            devs = list_input_devices()
        except Exception as e:
            self.status.setText(f"读取音频设备失败：{e}")
            return
        if not devs:
            self.status.setText("未检测到可用音频输入设备，请安装 VB-Cable 后点「刷新设备」")
            return
        for item in devs:
            self.device_combo.addItem(item["label"], item)
        if devs[0]["virtual"]:
            self.status.setText(f"已自动选中虚拟声卡：{devs[0]['name']}（共 {len(devs)} 个设备）")
        else:
            self.status.setText(f"已检测到 {len(devs)} 个输入设备（未检测到 VB-Cable，可点「VB-Cable 教程?」）")

    def check_cable_routing(self):
        try:
            info = find_cable_output_apps()
        except Exception as e:
            QMessageBox.warning(self, "检查失败", f"读取音频会话失败：{e}")
            return

        def fmt_apps(items: list[dict]) -> str:
            return "\n".join(
                f"• {a['name']} (PID {a['pid']}){' 🔊 播放中' if a['active'] else '（静音/空闲）'}"
                for a in items
            )

        in_apps = info.get("cable_input", [])
        in16_apps = info.get("cable_in_16ch", [])
        other_apps = info.get("other_cable", [])

        if in_apps or in16_apps or other_apps:
            parts = []
            if in_apps:
                parts.append(f"【CABLE Input (VB-Audio Virtual Cable)】\n{fmt_apps(in_apps)}")
            if in16_apps:
                parts.append(f"【CABLE In 16ch (VB-Audio Virtual Cable)】\n{fmt_apps(in16_apps)}")
            if other_apps:
                parts.append(f"【其他 VB-Cable 端点】\n{fmt_apps(other_apps)}")
            msg = "当前检测到以下软件输出到 VB-Cable：\n\n" + "\n\n".join(parts)
            if in16_apps and not in_apps:
                msg += "\n\n提示：免费版 VB-Cable 中通常只有「CABLE Input」会连通到「CABLE Output」；若转写抓不到声音，请在「应用音量和设备首选项」中改为「CABLE Input」。"
            self.status.setText("已检测到软件输出到 VB-Cable")
            QMessageBox.information(self, "VB-Cable 输出检查", msg)
            return

        self.status.setText("未检测到软件输出到 VB-Cable，已打开「应用音量和设备首选项」")
        try:
            open_app_volume_settings()
        except Exception as e:
            QMessageBox.warning(
                self, "提示",
                f"未检测到有软件输出到 VB-Cable，且自动打开设置页失败：{e}\n"
                "请手动右键任务栏喇叭 →「打开声音设置(E)」→「高级声音选项」→「应用音量和设备首选项」。"
            )
            return
        QMessageBox.information(
            self, "未检测到 VB-Cable 输出",
            "目前没有检测到任何软件将输出设置为 VB-Cable（CABLE Input / CABLE In 16ch）。\n\n"
            "已为你打开「应用音量和设备首选项」，请把浏览器的「输出」设置为\n"
            "「CABLE Input (VB-Audio Virtual Cable)」。\n"
            "（注意：浏览器需先打开过声音或正在播放，才会出现在列表中）"
        )

    def show_vbcable_help(self):
        box = QMessageBox(self)
        box.setWindowTitle("VB-Cable 虚拟声卡分流设置教程（Win10 可用）")
        box.setIcon(QMessageBox.Information)
        box.setText(VBCABLE_HELP_TEXT)
        box.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.exec()

    def refresh_apps(self):
        self.app_combo.clear()
        try:
            apps = list_audio_apps()
        except Exception as e:
            self.status.setText(f"读取应用列表失败：{e}")
            return
        if not apps:
            self.status.setText("未检测到可抓取的应用，请先打开浏览器播放声音后点「刷新应用」")
            return
        for item in apps:
            self.app_combo.addItem(item["label"], item)
        self.status.setText(f"已检测到 {len(apps)} 个可抓取应用（🔊 表示正在发声）")

    def toggle_cookie_echo(self, shown: bool):
        self.cookie_input.setEchoMode(QLineEdit.Normal if shown else QLineEdit.Password)
        self.cookie_toggle_btn.setText("隐藏" if shown else "显示")

    def save_cookie(self):
        self._cfg["cookie"] = self.cookie_input.text().strip()
        save_config(self._cfg)

    def show_cookie_help(self):
        box = QMessageBox(self)
        box.setWindowTitle("如何获取 B站 Cookie（SESSDATA）")
        box.setIcon(QMessageBox.Information)
        box.setText(COOKIE_HELP_TEXT)
        box.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.exec()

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
        mode = self.mode_combo.currentData()
        if mode == "device":
            target_device = self.device_combo.currentData()
            if not target_device:
                QMessageBox.warning(self, "提示", "请先点击「刷新设备」并选择要抓取的音频输入设备（如 CABLE Output）")
                return
            self._entries.clear()
            self.view.clear()
            self.worker = TranscribeWorker("", self.model.currentText(), self.lang.currentData(),
                                           self.out_dir, self.mirror.isChecked(), False,
                                           txt_timestamp=self.txt_ts.isChecked(),
                                           mode="device", target_device=target_device)
        elif mode == "app":
            target_app = self.app_combo.currentData()
            if not target_app:
                QMessageBox.warning(self, "提示", "请先点击「刷新应用」并选择要抓取声音的应用（如 chrome.exe）")
                return
            self._entries.clear()
            self.view.clear()
            self.worker = TranscribeWorker("", self.model.currentText(), self.lang.currentData(),
                                           self.out_dir, self.mirror.isChecked(), False,
                                           txt_timestamp=self.txt_ts.isChecked(),
                                           mode="app", target_app=target_app)
        else:
            text = self.room.text().strip()
            if not text:
                QMessageBox.warning(self, "提示", "请先输入直播间链接或房间号")
                return
            cookie = self.cookie_input.text().strip()
            self.save_cookie()
            self._entries.clear()
            self.view.clear()
            self.worker = TranscribeWorker(text, self.model.currentText(), self.lang.currentData(),
                                           self.out_dir, self.mirror.isChecked(), self.follow.isChecked(),
                                           txt_timestamp=self.txt_ts.isChecked(), cookie=cookie,
                                           mode="bili")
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

    def _is_at_bottom(self) -> bool:
        bar = self.view.verticalScrollBar()
        return bar.value() >= bar.maximum() - 8

    def _append_line_smart(self, line: str):
        bar = self.view.verticalScrollBar()
        stick = self._is_at_bottom()
        old_pos = bar.value()
        doc = self.view.document()
        cursor = QTextCursor(doc)
        cursor.movePosition(QTextCursor.End)
        if not doc.isEmpty():
            cursor.insertBlock()
        fmt = QTextBlockFormat()
        fmt.setLineHeight(float(self.line_height.value()), QTextBlockFormat.ProportionalHeight.value)
        cursor.mergeBlockFormat(fmt)
        cursor.insertText(line)
        if stick:
            bar.setValue(bar.maximum())
        else:
            bar.setValue(old_pos)

    def append_meta(self, s: str):
        self._entries.append((None, s))
        self._append_line_smart(s)

    def append_transcript(self, ts: str, text: str):
        self._entries.append((ts, text))
        self._append_line_smart(self._format_entry(ts, text))

    def rerender_view(self):
        bar = self.view.verticalScrollBar()
        stick = self._is_at_bottom()
        old_pos = bar.value()
        lines = [self._format_entry(ts, text) for ts, text in self._entries]
        self.view.setPlainText("\n".join(lines))
        self.apply_line_height(self.line_height.value())
        if stick:
            bar.setValue(bar.maximum())
        else:
            bar.setValue(min(old_pos, bar.maximum()))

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

"""后台线程：取流 → 断句 → 识别 → 保存/显示。断流后自动检查并等待下一场。"""
import os
import queue
import threading

from PySide6.QtCore import QThread, Signal

import bili_api
from app_audio import AppAudioStream
from asr_engine import ASREngine, Segmenter
from audio_stream import AudioStream
from device_audio import DeviceAudioStream
from session_writer import SessionWriter, fmt_hms

CHUNK_BYTES = 16000  # 0.5 秒音频


class TranscribeWorker(QThread):
    status = Signal(str)
    line = Signal(str)
    transcript = Signal(str, str)  # (时间戳字符串, 识别文本)
    failed = Signal(str)

    def __init__(self, room_input: str, model: str, language: str, out_dir: str,
                 use_mirror: bool, auto_follow: bool, txt_timestamp: bool = True,
                 cookie: str = "", mode: str = "bili", target_app: dict | None = None,
                 target_device: dict | None = None):
        super().__init__()
        self.room_input, self.model, self.language = room_input, model, language
        self.out_dir, self.use_mirror, self.auto_follow = out_dir, use_mirror, auto_follow
        self.txt_timestamp = txt_timestamp
        self.cookie = cookie
        self.mode = mode
        self.target_app = target_app
        self.target_device = target_device
        self._writer: SessionWriter | None = None
        self._stop = threading.Event()
        self._stream = None

    def set_txt_timestamp(self, on: bool):
        self.txt_timestamp = on
        if self._writer is not None:
            self._writer.include_timestamp = on

    def stop(self):
        self._stop.set()
        if self._stream:
            self._stream.stop()

    def run(self):
        try:
            self._run()
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")
        self.status.emit("已停止")

    def _run(self):
        if self.use_mirror:
            os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
            # 镜像站配合 xet 通道实测会卡在 0 字节，改用普通 HTTP 下载
            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        if self.mode == "app":
            if not self.target_app:
                self.failed.emit("请先选择要抓取声音的应用")
                return
            self.status.emit("加载识别模型…")
            engine = ASREngine(self.model, self.language, log=self.status.emit)
            engine.load()
            self.status.emit(f"模型就绪（{engine.device.upper()}）")
            self._app_session(engine, self.target_app)
            return

        if self.mode == "device":
            if not self.target_device:
                self.failed.emit("请先选择要抓取的音频输入设备")
                return
            self.status.emit("加载识别模型…")
            engine = ASREngine(self.model, self.language, log=self.status.emit)
            engine.load()
            self.status.emit(f"模型就绪（{engine.device.upper()}）")
            self._device_session(engine, self.target_device)
            return

        self.status.emit("查询直播间…")
        info = bili_api.get_room_info(self.room_input, cookie=self.cookie)
        self.status.emit("加载识别模型…")
        engine = ASREngine(self.model, self.language, log=self.status.emit)
        engine.load()
        self.status.emit(f"模型就绪（{engine.device.upper()}）")

        while not self._stop.is_set():
            info = bili_api.get_room_info(self.room_input, cookie=self.cookie)
            if not info["live"]:
                if not self.auto_follow:
                    self.failed.emit(f"主播「{info['anchor']}」当前未开播")
                    return
                self.status.emit(f"「{info['anchor']}」未开播，等待中…")
                self._stop.wait(15)
                continue
            self._session(engine, info)
            if not self.auto_follow:
                return
            self._stop.wait(5)

    def _app_session(self, engine: ASREngine, target_app: dict):
        name = target_app["name"]
        pid = target_app["pid"]
        writer = SessionWriter(self.out_dir, f"应用_{name}", pid, f"按应用抓取声音：{name}",
                               include_timestamp=self.txt_timestamp)
        self._writer = writer
        self.line.emit(f"—— 开始抓取应用：{name} (PID {pid}) ——")
        self.line.emit(f"保存到：{writer.txt_path}")
        stream = self._stream = AppAudioStream()
        stream.start(target_app)
        self._consume_stream(engine, stream, writer, name)

    def _device_session(self, engine: ASREngine, target_device: dict):
        name = target_device["name"]
        idx = target_device["index"]
        writer = SessionWriter(self.out_dir, f"设备_{name}", idx, f"按音频设备抓取：{name}",
                               include_timestamp=self.txt_timestamp)
        self._writer = writer
        self.line.emit(f"—— 开始抓取设备：{name} ——")
        self.line.emit(f"保存到：{writer.txt_path}")
        stream = self._stream = DeviceAudioStream()
        stream.start(target_device)
        self._consume_stream(engine, stream, writer, name)

    def _session(self, engine: ASREngine, info: dict):
        url = bili_api.get_stream_url(info["room_id"], cookie=self.cookie)
        writer = SessionWriter(self.out_dir, info["anchor"], info["room_id"], info["title"],
                               include_timestamp=self.txt_timestamp)
        self._writer = writer
        self.line.emit(f"—— 开始转写：{info['anchor']}｜{info['title']} ——")
        self.line.emit(f"保存到：{writer.txt_path}")
        stream = self._stream = AudioStream()
        stream.start(url, cookie=self.cookie)
        self._consume_stream(engine, stream, writer, info["anchor"])

    def _consume_stream(self, engine: ASREngine, stream, writer: SessionWriter, label: str):
        q: queue.Queue = queue.Queue()

        def reader():
            while True:
                d = stream.read(CHUNK_BYTES)
                if not d:
                    break
                q.put(d)
            q.put(None)

        threading.Thread(target=reader, daemon=True).start()
        seg = Segmenter()
        self.status.emit(f"转写中：{label}")

        def handle(item):
            if not item:
                return
            start, end, audio = item
            text = engine.transcribe(audio)
            if text:
                writer.add(start, end, text)
                self.transcript.emit(fmt_hms(start), text)

        try:
            while not self._stop.is_set():
                try:
                    d = q.get(timeout=1)
                except queue.Empty:
                    continue
                if d is None:
                    break
                for item in seg.feed(d):
                    handle(item)
                if q.qsize() > 12:
                    self.status.emit(f"识别落后约 {q.qsize() // 2} 秒（建议换更小的模型）")
            handle(seg.flush())
        finally:
            stream.stop()
            writer.close()
            self._writer = None
            self.line.emit("—— 本场转写结束 ——")

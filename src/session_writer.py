"""按场次保存文字稿：同时写 .txt 与 .srt，逐条追加并立即 flush，崩溃也不丢内容。"""
import os
import re
from datetime import datetime


def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\r\n]+', "_", name).strip() or "未命名"


def fmt_hms(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def fmt_srt(sec: float) -> str:
    ms = int(round(sec * 1000))
    return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}"


class SessionWriter:
    def __init__(self, out_dir: str, anchor: str, room_id: int, title: str,
                 include_timestamp: bool = True):
        start = datetime.now()
        folder = os.path.join(out_dir, _safe(anchor))
        os.makedirs(folder, exist_ok=True)
        base = os.path.join(folder, f"{_safe(anchor)}_{start:%Y%m%d_%H%M%S}")
        self.txt_path, self.srt_path = base + ".txt", base + ".srt"
        self.include_timestamp = include_timestamp
        self._txt = open(self.txt_path, "w", encoding="utf-8")
        self._srt = open(self.srt_path, "w", encoding="utf-8")
        self._idx = 0
        self._txt.write(f"主播：{anchor}\n房间号：{room_id}\n标题：{title}\n"
                        f"开始时间：{start:%Y-%m-%d %H:%M:%S}\n{'-' * 40}\n")
        self._txt.flush()

    def add(self, start: float, end: float, text: str):
        self._idx += 1
        line = f"[{fmt_hms(start)}] {text}\n" if self.include_timestamp else f"{text}\n"
        self._txt.write(line)
        self._srt.write(f"{self._idx}\n{fmt_srt(start)} --> {fmt_srt(end)}\n{text}\n\n")
        self._txt.flush()
        self._srt.flush()

    def close(self):
        for f in (self._txt, self._srt):
            try:
                f.close()
            except Exception:
                pass

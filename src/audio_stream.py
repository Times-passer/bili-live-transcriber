"""通过 ffmpeg 只提取直播流中的音频（16kHz 单声道 s16le），不经过系统声卡。"""
import os
import shutil
import subprocess
import sys

from bili_api import REFERER, UA, normalize_cookie

SAMPLE_RATE = 16000


def app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_ffmpeg() -> str:
    exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    for cand in (os.path.join(app_dir(), exe), os.path.join(app_dir(), "ffmpeg", exe),
                 os.path.join(app_dir(), "ffmpeg", "bin", exe)):
        if os.path.isfile(cand):
            return cand
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise FileNotFoundError(
        "未找到 ffmpeg。请安装 ffmpeg 并加入 PATH，或把 ffmpeg.exe 放到程序同目录。")


class AudioStream:
    def __init__(self):
        self.proc: subprocess.Popen | None = None

    def start(self, url: str, cookie: str = ""):
        headers = f"Referer: {REFERER}\r\n"
        c = normalize_cookie(cookie)
        if c:
            headers += f"Cookie: {c}\r\n"
        cmd = [
            find_ffmpeg(), "-hide_banner", "-loglevel", "error",
            "-user_agent", UA, "-headers", headers,
            "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5",
            "-i", url, "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "pipe:1",
        ]
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     creationflags=flags)

    def read(self, n: int) -> bytes:
        if not self.proc or not self.proc.stdout:
            return b""
        return self.proc.stdout.read(n)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()

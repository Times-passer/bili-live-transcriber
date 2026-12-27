"""本地语音识别：基于 faster-whisper，自动选择 CUDA / CPU；附带简易能量 VAD 断句。"""
import glob
import os
import sys
from collections import deque

import numpy as np

SR = 16000
FRAME = 480  # 30ms

# Whisper 在静音/背景音乐时常见的幻觉短语
HALLUCINATIONS = ("请不吝点赞", "字幕由", "感谢观看", "謝謝觀看", "订阅", "Amara.org", "字幕志愿者")


def setup_cuda_dll_paths():
    """Windows 下 pip 安装的 nvidia-* 包的 DLL 不在默认搜索路径中，需手动加入。"""
    if os.name != "nt":
        return
    for p in list(sys.path):
        nv = os.path.join(p, "nvidia")
        if os.path.isdir(nv):
            for b in glob.glob(os.path.join(nv, "*", "bin")):
                try:
                    os.add_dll_directory(b)
                except OSError:
                    pass
                os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")


def detect_device() -> str:
    setup_cuda_dll_paths()
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda"
    except Exception:
        pass
    return "cpu"


class ASREngine:
    def __init__(self, model_name: str = "auto", language: str = "zh", log=print):
        self.model_name = model_name
        self.language = None if language == "auto" else language
        self.log = log
        self.model = None
        self.device = "cpu"

    def load(self):
        from faster_whisper import WhisperModel
        self.device = detect_device()
        name = self.model_name
        if name == "auto":
            name = "large-v3-turbo" if self.device == "cuda" else "small"
        if self.device == "cuda":
            try:
                self.log(f"加载模型 {name}（GPU / float16），首次运行需下载…")
                self.model = WhisperModel(name, device="cuda", compute_type="float16")
                return
            except Exception as e:  # CUDA 库缺失等，退回 CPU
                self.log(f"GPU 加载失败，改用 CPU：{e}")
                self.device = "cpu"
                if self.model_name == "auto":
                    name = "small"
        self.log(f"加载模型 {name}（CPU / int8），首次运行需下载…")
        self.model = WhisperModel(name, device="cpu", compute_type="int8")

    def transcribe(self, audio: np.ndarray) -> str:
        prompt = "以下是普通话的句子，使用简体中文。" if self.language in (None, "zh") else None
        segments, _ = self.model.transcribe(
            audio, language=self.language, beam_size=5 if self.device == "cuda" else 1,
            vad_filter=True, condition_on_previous_text=False, initial_prompt=prompt,
        )
        parts = []
        for s in segments:
            if s.no_speech_prob > 0.6 or s.avg_logprob < -1.3:
                continue
            parts.append(s.text.strip())
        text = "".join(parts).strip() if self.language in (None, "zh", "ja") else " ".join(parts).strip()
        if any(h in text for h in HALLUCINATIONS) and len(text) < 30:
            return ""
        return text


class Segmenter:
    """基于能量的流式断句：检测到说话开始，静音达到阈值或超过最大时长则输出一段。"""

    def __init__(self, threshold=0.012, end_silence=0.6, min_len=0.8, max_len=12.0, preroll=0.3):
        self.threshold, self.end_silence = threshold, end_silence
        self.min_len, self.max_len = min_len, max_len
        self.preroll = deque(maxlen=max(1, int(preroll * SR / FRAME)))
        self.rem = np.zeros(0, np.float32)
        self.pos = 0
        self.cur: list = []
        self.cur_start = 0
        self.in_speech = False
        self.sil = 0

    def feed(self, pcm: bytes):
        x = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768
        x = np.concatenate([self.rem, x])
        n = len(x) // FRAME
        out = []
        for i in range(n):
            f = x[i * FRAME:(i + 1) * FRAME]
            fs = self.pos
            self.pos += FRAME
            voiced = float(np.sqrt(np.mean(f * f))) > self.threshold
            if self.in_speech:
                self.cur.append(f)
                self.sil = 0 if voiced else self.sil + 1
                length = len(self.cur) * FRAME / SR
                if self.sil * FRAME / SR >= self.end_silence or length >= self.max_len:
                    seg = self._finish()
                    if seg:
                        out.append(seg)
            elif voiced:
                pre = list(self.preroll)
                self.preroll.clear()
                self.in_speech, self.sil = True, 0
                self.cur = pre + [f]
                self.cur_start = fs - len(pre) * FRAME
            else:
                self.preroll.append(f)
        self.rem = x[n * FRAME:]
        return out

    def _finish(self):
        audio = np.concatenate(self.cur)
        start = self.cur_start
        self.cur, self.in_speech, self.sil = [], False, 0
        if len(audio) / SR < self.min_len:
            return None
        return start / SR, (start + len(audio)) / SR, audio

    def flush(self):
        return self._finish() if self.in_speech else None

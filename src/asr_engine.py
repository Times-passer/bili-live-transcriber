"""本地语音识别：基于 faster-whisper，自动选择 CUDA / CPU；附带简易能量 VAD 断句。"""
import gc
import glob
import os
import subprocess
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
    roots = list(sys.path)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.insert(0, meipass)
    if getattr(sys, "frozen", False):
        roots.insert(0, os.path.dirname(sys.executable))
    seen = set()
    for p in roots:
        if not p or p in seen:
            continue
        seen.add(p)
        nv = os.path.join(p, "nvidia")
        if os.path.isdir(nv):
            for b in glob.glob(os.path.join(nv, "*", "bin")):
                try:
                    os.add_dll_directory(b)
                except OSError:
                    pass
                os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")


def get_free_vram_mb() -> int | None:
    """查询首块 NVIDIA 显卡当前可用显存（MiB），失败返回 None。"""
    try:
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            text=True, timeout=3, stderr=subprocess.DEVNULL, creationflags=flags,
        ).strip().splitlines()[0]
        return int(out.strip())
    except Exception:
        return None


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
            if self.device == "cuda":
                free_mb = get_free_vram_mb()
                if free_mb is not None and free_mb < 3500:
                    self.log(f"当前可用显存约 {free_mb} MiB，自动选用 small 以避免显存不足")
                    name = "small"
                else:
                    name = "large-v3-turbo"
            else:
                name = "small"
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

    def _is_cuda_oom(self, err: Exception) -> bool:
        msg = str(err).lower()
        return any(k in msg for k in (
            "out of memory",
            "cublas_status_alloc_failed",
            "cudnn_status_alloc_failed",
            "cuda failed with error out of memory",
            "cudaerror_out_of_memory",
        ))

    def _fallback_to_cpu_small(self):
        from faster_whisper import WhisperModel
        self.log("显存不足，自动切换至 CPU（small / int8）继续转写…")
        self.model = None
        gc.collect()
        self.device = "cpu"
        self.model = WhisperModel("small", device="cpu", compute_type="int8")

    def _transcribe_once(self, audio: np.ndarray) -> str:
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

    def transcribe(self, audio: np.ndarray) -> str:
        try:
            return self._transcribe_once(audio)
        except Exception as e:
            if self.device == "cuda" and self._is_cuda_oom(e):
                self._fallback_to_cpu_small()
                return self._transcribe_once(audio)
            raise


class Segmenter:
    """基于能量的流式断句：检测到说话开始，静音达到阈值或超过最大时长则输出一段。"""

    def __init__(self, threshold=0.012, end_silence=0.5, min_len=0.8, max_len=8.0, preroll=0.3):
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

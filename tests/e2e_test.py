r"""端到端冒烟测试（无界面）：取流 → ffmpeg → 断句 → 识别，运行约 N 秒后退出。
用法：.venv\Scripts\python.exe tests\e2e_test.py <直播间链接> [秒数] [模型]
"""
import os
import queue
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import bili_api
from asr_engine import ASREngine, Segmenter
from audio_stream import AudioStream
from session_writer import fmt_hms

room = sys.argv[1]
secs = int(sys.argv[2]) if len(sys.argv) > 2 else 60
model = sys.argv[3] if len(sys.argv) > 3 else "auto"

info = bili_api.get_room_info(room)
print("房间:", info, flush=True)
eng = ASREngine(model, "zh", log=lambda m: print("[asr]", m, flush=True))
t0 = time.time()
eng.load()
print(f"模型加载耗时 {time.time() - t0:.1f}s, device={eng.device}", flush=True)

st = AudioStream()
st.start(bili_api.get_stream_url(info["room_id"]))
q: queue.Queue = queue.Queue()


def reader():
    while True:
        d = st.read(16000)
        if not d:
            break
        q.put(d)
    q.put(None)


threading.Thread(target=reader, daemon=True).start()
seg = Segmenter()
end = time.time() + secs
n = 0
while time.time() < end:
    try:
        d = q.get(timeout=2)
    except queue.Empty:
        print("2 秒内无音频数据", flush=True)
        continue
    if d is None:
        print("流结束", flush=True)
        break
    for s, e, a in seg.feed(d):
        t1 = time.time()
        text = eng.transcribe(a)
        print(f"[{fmt_hms(s)}] ({e - s:.1f}s音频, 识别{time.time() - t1:.1f}s, 队列{q.qsize()}) {text}", flush=True)
        n += 1
st.stop()
print("完成，共识别片段:", n, flush=True)

"""Windows 按应用抓取声音（WASAPI 进程回环采集），输出 16kHz 单声道 s16le PCM。"""
import threading

SAMPLE_RATE = 16000


def _import_cspa():
    import capture_system_or_process_audio as cspa
    return cspa


def list_audio_apps() -> list[dict]:
    """返回可抓取的应用/进程列表，优先把正在发声的应用排在前面。"""
    cspa = _import_cspa()
    catalog = cspa.discover()
    items: list[dict] = []
    seen_names: set[str] = set()

    for t in list(catalog.applications) + list(catalog.processes):
        name = (getattr(t, "name", "") or "").strip()
        pid = getattr(t, "pid", None)
        if not name or pid is None:
            continue
        key = (name.lower(), int(pid))
        # 同名应用优先保留 applications 里出现的那一项
        if name.lower() in seen_names and t not in catalog.applications:
            continue
        if key in {(i["name"].lower(), i["pid"]) for i in items}:
            continue
        seen_names.add(name.lower())
        active = bool(getattr(t, "active_audio", False))
        items.append({
            "name": name,
            "pid": int(pid),
            "active": active,
            "target": t,
            "label": f"{'🔊 ' if active else ''}{name} (PID {pid})",
        })

    items.sort(key=lambda x: (not x["active"], x["name"].lower(), x["pid"]))
    return items


class AppAudioStream:
    """对齐 AudioStream 的 read/stop 接口，抓取指定应用进程树的声音。"""

    def __init__(self):
        self._ctx = None
        self._stream = None
        self._buf = bytearray()
        self._stop = threading.Event()

    def start(self, target_info: dict):
        cspa = _import_cspa()
        self._stop.clear()
        self._buf.clear()
        target = target_info.get("target")
        if target is None:
            pid = int(target_info["pid"])
            target = cspa.process(pid, scope=cspa.ProcessScope.TREE)
        conv = cspa.OutputConverter(
            rate=SAMPLE_RATE,
            channels=1,
            sample_format=cspa.SampleType.I16,
        )
        self._ctx = cspa.capture(target, output_converter=conv, silence_on_idle=True)
        self._stream = self._ctx.__enter__()

    def read(self, n: int) -> bytes:
        while len(self._buf) < n and not self._stop.is_set():
            if self._stream is None:
                return b""
            out = self._stream.read(timeout_ms=250)
            if out is None or not out.blocks:
                continue
            for blk in out.blocks:
                self._buf.extend(blk.to_bytes())
        if not self._buf:
            return b""
        take = min(n, len(self._buf))
        data = bytes(self._buf[:take])
        del self._buf[:take]
        return data

    def stop(self):
        self._stop.set()
        ctx = self._ctx
        self._ctx = None
        self._stream = None
        if ctx is not None:
            try:
                ctx.__exit__(None, None, None)
            except Exception:
                pass

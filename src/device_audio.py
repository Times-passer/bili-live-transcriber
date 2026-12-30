"""按音频输入设备抓取声音（配合 VB-Cable 等虚拟声卡分流，Win10 可用），输出 16kHz 单声道 s16le PCM。"""
import threading

import numpy as np

SAMPLE_RATE = 16000

_VIRTUAL_KEYWORDS = ("cable", "vb-audio", "voicemeeter", "virtual")
_HOSTAPI_PRIORITY = {
    "windows wasapi": 0,
    "windows directsound": 1,
    "mme": 2,
    "windows wdm-ks": 3,
}


def _import_sd():
    import sounddevice as sd
    return sd


def _is_virtual_device(name: str) -> bool:
    low = name.lower()
    return any(k in low for k in _VIRTUAL_KEYWORDS)


def _norm_name(name: str) -> str:
    return " ".join(name.replace("\r", " ").replace("\n", " ").split()).strip()


def find_cable_output_apps() -> dict[str, list[dict]]:
    """检查当前是否有软件将音频输出到了 VB-Cable 端点（Windows 10/11）。

    返回 {"cable_input": [...], "cable_in_16ch": [...], "other_cable": [...]}
    """
    import comtypes
    import psutil
    from comtypes import CLSCTX_ALL, CoCreateInstance
    from pycaw.constants import CLSID_MMDeviceEnumerator
    from pycaw.pycaw import (
        AudioUtilities,
        EDataFlow,
        IAudioSessionControl2,
        IAudioSessionManager2,
        IMMDeviceEnumerator,
    )

    result: dict[str, list[dict]] = {
        "cable_input": [],
        "cable_in_16ch": [],
        "other_cable": [],
    }
    comtypes.CoInitialize()
    try:
        dev_enum = CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, CLSCTX_ALL)
        col = dev_enum.EnumAudioEndpoints(EDataFlow.eRender.value, 1)  # DEVICE_STATE_ACTIVE
        for i in range(col.GetCount()):
            dev = col.Item(i)
            name = (AudioUtilities.CreateDevice(dev).FriendlyName or "").strip()
            low = name.lower()
            if "cable" not in low:
                continue
            if "16ch" in low:
                bucket = "cable_in_16ch"
            elif "cable input" in low:
                bucket = "cable_input"
            else:
                bucket = "other_cable"
            mgr = dev.Activate(IAudioSessionManager2._iid_, CLSCTX_ALL, None).QueryInterface(
                IAudioSessionManager2
            )
            enum = mgr.GetSessionEnumerator()
            for j in range(enum.GetCount()):
                ctl = enum.GetSession(j).QueryInterface(IAudioSessionControl2)
                pid = int(ctl.GetProcessId() or 0)
                if not pid:
                    continue
                state = int(ctl.GetState())  # 0=Inactive, 1=Active, 2=Expired
                try:
                    pname = psutil.Process(pid).name()
                except Exception:
                    pname = f"PID {pid}"
                result[bucket].append({
                    "name": pname,
                    "pid": pid,
                    "active": state == 1,
                    "endpoint": name,
                })
    finally:
        comtypes.CoUninitialize()
    return result


def open_app_volume_settings():
    """打开 Windows「应用音量和设备首选项」设置页。"""
    import os
    os.startfile("ms-settings:apps-volume")


def list_input_devices() -> list[dict]:
    """返回可用音频输入设备列表，虚拟声卡（如 VB-Cable）优先排在前面。"""
    sd = _import_sd()
    hostapis = {i: h["name"] for i, h in enumerate(sd.query_hostapis())}
    best: dict[str, dict] = {}

    for idx, d in enumerate(sd.query_devices()):
        ch = int(d.get("max_input_channels") or 0)
        if ch <= 0:
            continue
        raw_name = _norm_name(str(d.get("name", "")))
        if not raw_name:
            continue
        api_name = hostapis.get(d.get("hostapi"), "")
        prio = _HOSTAPI_PRIORITY.get(api_name.lower(), 99)
        is_virt = _is_virtual_device(raw_name)
        item = {
            "index": idx,
            "name": raw_name,
            "hostapi": api_name,
            "channels": min(ch, 2),
            "samplerate": int(round(float(d.get("default_samplerate") or SAMPLE_RATE))),
            "virtual": is_virt,
            "prio": prio,
            "label": f"{'🔌 ' if is_virt else ''}{raw_name} [{api_name}]",
        }
        # 同名设备仅保留优先级最高的 Host API（WASAPI > DirectSound > MME > WDM-KS）
        key = raw_name.lower()
        prev = best.get(key)
        if prev is None or prio < prev["prio"]:
            best[key] = item

    items = list(best.values())
    items.sort(key=lambda x: (not x["virtual"], x["prio"], x["name"].lower()))
    return items


class DeviceAudioStream:
    """对齐 AudioStream 的 read/stop 接口，抓取指定音频输入设备的声音。"""

    def __init__(self):
        self._stream = None
        self._buf = bytearray()
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._stop = threading.Event()
        self._in_rate = SAMPLE_RATE

    def _on_audio(self, indata: np.ndarray, frames: int, time_info, status):
        if self._stop.is_set() or frames <= 0:
            return
        mono = indata.mean(axis=1) if indata.ndim == 2 and indata.shape[1] > 1 else indata.reshape(-1)
        mono = mono.astype(np.float32, copy=False)
        if self._in_rate != SAMPLE_RATE and len(mono) > 1:
            out_len = max(1, int(round(len(mono) * SAMPLE_RATE / self._in_rate)))
            x_old = np.linspace(0.0, 1.0, len(mono), endpoint=False)
            x_new = np.linspace(0.0, 1.0, out_len, endpoint=False)
            mono = np.interp(x_new, x_old, mono).astype(np.float32, copy=False)
        pcm = (np.clip(mono, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()
        with self._lock:
            self._buf.extend(pcm)
        self._event.set()

    def start(self, target_info: dict):
        sd = _import_sd()
        self._stop.clear()
        with self._lock:
            self._buf.clear()
        self._event.clear()

        dev_idx = int(target_info["index"])
        native_rate = int(target_info.get("samplerate") or SAMPLE_RATE)
        channels = max(1, min(int(target_info.get("channels") or 1), 2))

        last_err = None
        for rate in (SAMPLE_RATE, native_rate):
            for ch in (1, channels) if channels > 1 else (1,):
                try:
                    self._in_rate = rate
                    stream = sd.InputStream(
                        device=dev_idx,
                        samplerate=rate,
                        channels=ch,
                        dtype="float32",
                        blocksize=int(rate * 0.1),
                        callback=self._on_audio,
                    )
                    stream.start()
                    self._stream = stream
                    return
                except Exception as e:
                    last_err = e
        raise RuntimeError(f"无法打开音频设备「{target_info.get('name', dev_idx)}」：{last_err}")

    def read(self, n: int) -> bytes:
        while not self._stop.is_set():
            with self._lock:
                if len(self._buf) >= n:
                    data = bytes(self._buf[:n])
                    del self._buf[:n]
                    return data
            self._event.wait(timeout=0.25)
            self._event.clear()
        with self._lock:
            if not self._buf:
                return b""
            take = min(n, len(self._buf))
            data = bytes(self._buf[:take])
            del self._buf[:take]
            return data

    def stop(self):
        self._stop.set()
        self._event.set()
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

# 项目笔记（供换电脑后的 AI 助手接手）

## 需求
- 在B站看直播时，实时把主播语音转成文字，并自动保存每场直播文字稿。
- 要求本地运行；不能混入游戏声音 → 采用“直接拉取直播流音频”（方案1），不抓系统声音。
- 形态：带小窗界面的 .exe（PySide6 + PyInstaller）。

## 设备
- 台式机：NVIDIA 3060 Ti 8GB → CUDA，faster-whisper `large-v3-turbo` float16（主力）。
- 笔记本：AMD Radeon 780M → faster-whisper 不支持 AMD GPU，用 CPU `small` int8。

## 架构
B站接口取流(`bili_api`) → ffmpeg 输出 16k 单声道 PCM(`audio_stream`) → 能量断句(`asr_engine.Segmenter`)
→ faster-whisper 识别(`asr_engine.ASREngine`) → `session_writer` 写 txt/srt + UI 显示(`worker`/`ui`)。

## 进度
- [x] 第一阶段代码已写完（2026-12-27）。
- [x] 笔记本（CPU）端到端实测通过：房间 21686237 取流 → ffmpeg → 断句 → `small` int8 识别，中文可读。
  - 前两段识别偏慢（首次预热，约 14~21 秒/12 秒音频），之后约 1.6~2 秒/12 秒音频，可实时。
  - 直播有持续背景声，能量断句几乎只靠最长时长切段，故已把 `max_len` 12s→8s 以降低延迟；复测通过（模型加载 4.2s，每 8s 音频识别约 1.4~1.8s，无积压）。
  - 国内用 hf-mirror 下载模型时 xet 通道会卡在 0 字节，已默认 `HF_HUB_DISABLE_XET=1`。
  - 环境：uv + Python 3.12，项目自带 `.venv`；`ffmpeg.exe`（essentials 版）放项目根目录（已 gitignore）。
  - 冒烟脚本：`.venv\Scripts\python.exe tests\e2e_test.py <直播间链接> [秒数] [模型]`
- [x] 新增「界面显示时间戳」与「TXT保存时间戳」两个独立开关，支持运行中实时切换（`.srt` 始终保留时间轴）。
- [x] 界面离屏创建与时间戳开关单测通过。
- [x] 支持可选填入本地 B站 Cookie（`config.json`，已 gitignore）及内置获取教程（注：实测部分充电直播 `room_shield: 1` 仅靠 `SESSDATA` 仍返回 `playurl: null`）。
- [x] 第二阶段提前完成：**按应用抓取声音**（`src/app_audio.py`，基于 `capture-system-or-process-audio` WASAPI 进程回环采集），可在界面切换「B站直播流」/「按应用抓取声音」，只抓所选应用（如 `chrome.exe`），不混入游戏声音，无需 Cookie。
- [ ] 台式机 CUDA 实测（暂搁置，等用户通知；cuBLAS/cuDNN DLL 路径、速度、显存）。
- [ ] 笔记本 CPU 版 `.exe` 重新打包（需加入 `--collect-all capture_system_or_process_audio`）。
- [ ] PyInstaller 打包实测。

## 第二阶段（未做）
自动监控开播、按应用选择音频（WASAPI 进程回环）、Ollama 翻译、SenseVoice 引擎、silero VAD 替换能量断句。

## 约定
全程简体中文；不硬编码任何密钥；重大改动先出计划再动手。

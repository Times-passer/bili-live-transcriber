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
- [x] 第一阶段代码已写完（2026-12-27），笔记本上仅做了语法检查。
- [ ] 台式机 CUDA 实测（cuBLAS/cuDNN DLL 路径、速度、显存）。
- [ ] 真实直播间端到端测试（取流接口字段是否仍有效）。
- [ ] PyInstaller 打包实测。

## 第二阶段（未做）
自动监控开播、按应用选择音频（WASAPI 进程回环）、Ollama 翻译、SenseVoice 引擎、silero VAD 替换能量断句。

## 约定
全程简体中文；不硬编码任何密钥；重大改动先出计划再动手。

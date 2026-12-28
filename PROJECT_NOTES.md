# 项目交接文档（供台式机 Antigravity 接手）

> 仓库地址（已公开）：https://github.com/Times-passer/bili-live-transcriber  
> 本地目录：`bili-live-transcriber/`  
> 最后更新：2026-12-28

## 一、项目背景与核心需求
- 最初设想为“ViiTor 同款浏览器实时双语字幕插件”，但受限于浏览器扩展无法本地高效跑高精度语音识别（ASR）且用户核心需求是**看 B站直播时实时语音转文字 + 自动保存每场文字稿 + 不混入游戏声音**，最终改为 **Windows 本地桌面小程序（PySide6 + PyInstaller 打包 `.exe`）**。
- 完全本地运行，**无需任何云端 API Key**。

## 二、两台电脑硬件分工
| 设备 | GPU | 推理方式与默认模型 | 备注 |
| :--- | :--- | :--- | :--- |
| **台式机（下一步主力）** | NVIDIA RTX 3060 Ti 8GB | CUDA / `float16` / **`large-v3-turbo`** | 准确率最高、几乎不占 CPU、适合边玩游戏边转写 |
| **笔记本（当前已完成验证）** | AMD Radeon 780M | CPU / `int8` / **`small`** | `CTranslate2` Windows 包不支持 AMD 显卡；CPU 实测约 4~5 倍实时速度 |

## 三、架构与文件清单
```
bili-live-transcriber/
├── src/
│   ├── main.py            # 程序入口
│   ├── ui.py              # PySide6 小窗界面（双模式、深浅色主题、透明度、颜色、智能滚动、Cookie教程）
│   ├── worker.py          # 后台线程：串联音频采集 → 断句 → ASR → 保存/UI信号
│   ├── bili_api.py        # B站直播公开接口（房间号解析、状态查询、取流地址、可选 Cookie）
│   ├── audio_stream.py    # ffmpeg 子进程拉取直播流音频（16kHz 单声道 s16le PCM）
│   ├── app_audio.py       # WASAPI 进程回环采集（基于 capture-system-or-process-audio）
│   ├── asr_engine.py      # faster-whisper 加载、CUDA DLL 路径注入、能量断句 Segmenter
│   └── session_writer.py  # 按场次实时追加写入 .txt（可选时间戳）与 .srt（始终带时间戳）
├── tests/
│   └── e2e_test.py        # 无界面端到端冒烟测试脚本
├── requirements.txt       # 通用/CPU 版依赖
├── requirements-cuda.txt  # 台式机 NVIDIA GPU 额外依赖（nvidia-cublas-cu12、nvidia-cudnn-cu12==9.*）
├── build_exe_cpu.bat      # 笔记本 CPU 版一键打包脚本（含 --collect-all capture_system_or_process_audio）
├── build_exe.bat          # 台式机 CUDA 版打包脚本（待补充 --collect-all capture_system_or_process_audio）
├── PROJECT_NOTES.md       # 本交接文档
├── README.md              # 使用与安装说明
└── .gitignore             # 已忽略 .venv/ build/ dist/ transcripts/ models/ config.json ffmpeg.exe
```

## 四、已实现并验证的功能（截至 2026-12-28）
1. **双音频采集模式**（互不混入游戏声音）：
   - **B站直播流模式**：输入直播间链接/房间号，ffmpeg 直接拉流取纯音频（不经过声卡）；支持下播后自动等待续录。
   - **按应用抓取声音模式**：枚举正在运行/发声的应用（`🔊` 标注活跃音频，如 `chrome.exe`），基于 Windows WASAPI 进程回环采集，**完美解决充电/付费/加密直播（如 `room_shield: 1`）及任意网页/网课/回放**，无需 Cookie。
2. **可选本地 Cookie 与内置教程**：支持粘贴 `SESSDATA` 或完整 Cookie，仅存本地 `config.json`（已 gitignore）；界面内置「如何获取?」分步教程。
3. **实时语音识别与按场次保存**：
   - 自动检测 CUDA / CPU，无 CUDA 或加载失败自动回退 CPU。
   - 国内镜像 `hf-mirror.com` 默认设置 `HF_HUB_DISABLE_XET=1`（修复 xet 通道卡在 0 字节问题）。
   - 能量断句 `max_len=8.0s`（降低有背景声时的显示延迟）。
   - 输出 `transcripts/<主播或应用名>/<名称>_YYYYMMDD_HHMMSS.txt/.srt`，逐条 `flush`。
4. **界面与体验优化**：
   - **界面显示时间戳** / **TXT保存时间戳** 两个独立开关，支持运行中实时切换。
   - **字号调节**：大号 `−` / `+` 按钮（深浅色均清晰），支持滚轮和直接输入。
   - **字体颜色**取色器（默认随深色/浅色自动在 `#f0f0f0` / `#111111` 间联动，手动改色后保持不变）。
   - **窗口透明度**滑块（30%~100%）、**窗口置顶**。
   - **深色模式（初次打开默认开启）**，状态保存在 `config.json`；**深浅色共用同一套盒模型 QSS 尺寸，切换时控件高度零抖动**。
   - **智能滚动**：用户上滑查看历史字幕时不再强制跳回底部，滚回底部自动恢复跟随。
   - **打开模型目录** / **打开文稿目录** 快捷按钮。
5. **笔记本打包验证**：CPU 版 `.exe`（约 470.9 MB，含 `ffmpeg.exe` 与 `capture_system_or_process_audio`）已打包并验证启动正常。

## 五、实测记录与已知踩坑
- **B站充电直播 `1616`（`room_id: 11163068`）**：实测即使 `SESSDATA` 有效（`/x/web-interface/nav` 返回 `isLogin: True`），`getRoomPlayInfo` 对该房间仍返回 `room_shield: 1, playurl: null`。因此优先使用 **「按应用抓取声音」模式** 抓取浏览器即可绕过。
- **模型下载卡 0 字节**：`hf-mirror.com` 配合新版 HF `xet` 通道会卡住，已默认 `HF_HUB_DISABLE_XET=1` 修复。
- **笔记本 CPU 实测（房间 `21686237`，`small` int8）**：缓存后模型加载 `4.2s`，每 `8s` 音频识别 `1.4~1.8s`（约 4~5 倍实时速度，无积压）。
- **按应用抓音实测**：`🔊 chrome.exe` 连续 12s 抓取并实时转写成功。
- **Git 推送**：国内偶发 `Recv failure: Connection was reset`，可使用 `git -c http.version=HTTP/1.1 push`。
- **PyInstaller 覆盖报错**：重新打包前必须先关闭正在运行的 `BiliLiveTranscriber.exe`，否则报 `_umath_linalg.pyd` 拒绝访问。
- **安全提醒**：`config.json` 可能含用户 Cookie，绝对不要提交到 Git 或随打包分享给他人；分享软件时必须压缩整个 `dist/BiliLiveTranscriber/` 文件夹（不要只发单个 `.exe`）。

## 六、台式机（3060 Ti 8GB）下一步待办
1. 克隆仓库：`git clone https://github.com/Times-passer/bili-live-transcriber.git`
2. 准备环境：
   - Python 3.10~3.12（建议用 `uv` 或标准 `venv`）。
   - 安装依赖：`pip install -r requirements-cuda.txt`（包含 `nvidia-cublas-cu12`、`nvidia-cudnn-cu12==9.*` 和 `capture-system-or-process-audio>=1.4.0`）。
   - 将 `ffmpeg.exe`（Gyan release **essentials** 单文件版）放入项目根目录。
3. **CUDA 实测**（重点）：
   - 运行 `.venv\Scripts\python.exe tests\e2e_test.py https://live.bilibili.com/21686237 40 auto`
   - 确认 `device=cuda`、cuBLAS/cuDNN DLL 是否自动加载成功（检查 `src/asr_engine.py` 中 `setup_cuda_dll_paths()`）。
   - 记录 `large-v3-turbo` (`float16`) 的加载耗时、单段识别耗时、显存占用。
4. **更新 `build_exe.bat` 并打包 CUDA 版 `.exe`**：
   - 给 `build_exe.bat` 补上 `--collect-all capture_system_or_process_audio` 及无用 Qt 模块 `--exclude-module`（对齐 `build_exe_cpu.bat`）。
   - 实测打包后的 CUDA 版 `.exe` 在 3060 Ti 上能否正常识别并调用 GPU。
5. **可选后续增强**：
   - 更准的断句（用 `silero-vad` 替代当前基于能量的 `Segmenter`）。
   - 记忆上次输入的房间号、字号、透明度、字体颜色。
   - 如需翻译，可接入本地 Ollama 模型。

## 七、协作约定
- 全程使用**简体中文**沟通与写注释。
- 重大改动前先出简洁计划与文件清单，确认后再动手；局部小改动遵循最小改动原则。
- 严禁硬编码或打印任何 Cookie / Token / 密码等敏感信息。

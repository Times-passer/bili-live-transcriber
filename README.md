# B站直播实时转写

输入B站直播间链接，本地实时把主播的话转成文字，并按场次自动保存 `.txt` / `.srt`。
程序直接读取直播流音频（ffmpeg），**不经过系统声卡，不会混入游戏声音**。完全本地、无需 API Key。

## 环境准备
1. Python 3.10+（建议 3.11）。
2. **ffmpeg**：下载 Windows 版，把 `ffmpeg.exe` 放到项目根目录（或程序同目录），或加入 PATH。
3. 创建虚拟环境并安装依赖：
   ```bat
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt          :: 笔记本 / 无 NVIDIA 显卡
   pip install -r requirements-cuda.txt     :: 台式机 NVIDIA 显卡
   ```
4. 运行：`python src\main.py`

## 模型说明
| 设备 | 默认模型 | 说明 |
| --- | --- | --- |
| NVIDIA GPU（CUDA 可用） | `large-v3-turbo`（float16） | 速度快、中文准，约需 3~5GB 显存 |
| 仅 CPU（含 AMD 780M） | `small`（int8） | 能用，延迟较高；跟不上可选 `base` |

首次运行会自动下载模型。国内网络可勾选“使用国内镜像下载模型”。

## 文稿位置
`transcripts\主播名\主播名_日期_时间.txt/.srt`（exe 版在 exe 同目录下）。

## 打包 exe
`pip install pyinstaller` 后运行 `build_exe.bat`。包含 CUDA 库体积较大；模型不打包，首次运行下载。

## 已知限制
- 断句基于音量，背景音乐很大时会按最长 12 秒切段。
- 未登录接口取流，清晰度对仅取音频无影响；少数房间（付费/加密）无法取流。
- GPU 路径需在装有 NVIDIA 显卡的电脑上实测。

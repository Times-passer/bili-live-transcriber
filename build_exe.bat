@echo off
chcp 65001 >nul
REM 台式机 NVIDIA 显卡环境打包脚本（含 CUDA 12 / cuDNN 9 运行库）
REM 需先在 .venv 中安装 requirements-cuda.txt 与 pyinstaller
set "PYI=pyinstaller"
if exist ".venv\Scripts\pyinstaller.exe" set "PYI=.venv\Scripts\pyinstaller.exe"
"%PYI%" --noconfirm --windowed --name BiliLiveTranscriber ^
  --paths src ^
  --collect-all faster_whisper --collect-all ctranslate2 ^
  --collect-all capture_system_or_process_audio ^
  --collect-all sounddevice --collect-all _sounddevice_data ^
  --hidden-import pycaw --hidden-import comtypes --hidden-import psutil ^
  --collect-binaries nvidia ^
  --exclude-module PySide6.QtWebEngineCore ^
  --exclude-module PySide6.QtWebEngineWidgets ^
  --exclude-module PySide6.QtWebEngineQuick ^
  --exclude-module PySide6.QtPdf ^
  --exclude-module PySide6.QtPdfWidgets ^
  --exclude-module PySide6.Qt3DCore ^
  --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick ^
  src\main.py
if exist ffmpeg.exe (
  copy /Y ffmpeg.exe dist\BiliLiveTranscriber\ffmpeg.exe >nul
)
echo.
echo 打包完成：dist\BiliLiveTranscriber\BiliLiveTranscriber.exe
if not exist dist\BiliLiveTranscriber\ffmpeg.exe (
  echo 请把 ffmpeg.exe 复制到 dist\BiliLiveTranscriber\ 目录下。
)
pause

@echo off
chcp 65001 >nul
REM 在已激活的虚拟环境中运行：先 pip install pyinstaller
pyinstaller --noconfirm --windowed --name BiliLiveTranscriber ^
  --paths src ^
  --collect-all faster_whisper --collect-all ctranslate2 ^
  --collect-binaries nvidia ^
  src\main.py
echo.
echo 打包完成：dist\BiliLiveTranscriber\BiliLiveTranscriber.exe
echo 请把 ffmpeg.exe 复制到该目录，与 exe 放在一起。
pause

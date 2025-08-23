@echo off
echo ====================================
echo   VideoToText - 智能视频转文字工具
echo ====================================
echo.

echo [1/2] 启动后端服务...
cd /d "%~dp0\.."
start "VideoToText Backend" cmd /k "uv run python server_sse.py"

echo [2/2] 等待后端启动...
timeout /t 3 /nobreak >nul

echo [3/3] 启动桌面应用...
cd /d "%~dp0"
start "" "VideoToText.exe"

echo.
echo 应用启动完成！
echo 关闭此窗口不会影响应用运行。
echo.
pause


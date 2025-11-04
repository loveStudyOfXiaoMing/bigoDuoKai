@echo off
chcp 65001 >nul
echo ========================================
echo BIGO直播多开工具 - Windows打包脚本
echo ========================================
echo.

echo [1/3] 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到Python，请先安装Python
    pause
    exit /b 1
)
echo ✅ Python环境正常

echo.
echo [2/3] 安装/更新依赖...
pip install -q pyinstaller
pip install -q -r requirements.txt
if errorlevel 1 (
    echo ❌ 依赖安装失败
    pause
    exit /b 1
)
echo ✅ 依赖安装完成

echo.
echo [3/3] 开始打包...
echo.

pyinstaller --name=BIGO直播多开工具 --windowed --onefile ^
    --add-data="requirements.txt;." ^
    --add-data="stream_extractor.py;." ^
    --add-data="selenium_extractor.py;." ^
    --hidden-import=PyQt5.QtWebEngineWidgets ^
    --hidden-import=PyQt5.QtWebEngineCore ^
    --hidden-import=selenium ^
    --hidden-import=webdriver_manager ^
    --hidden-import=vlc ^
    --hidden-import=requests ^
    --collect-all=PyQt5 ^
    --collect-all=selenium ^
    start_vlc.py

if errorlevel 1 (
    echo.
    echo ❌ 打包失败，请检查错误信息
    pause
    exit /b 1
)

echo.
echo ========================================
echo ✅ 打包成功！
echo ========================================
echo.
echo 📦 可执行文件位置: dist\BIGO直播多开工具.exe
echo.
echo ⚠️  重要提示：
echo 1. Windows系统需要安装VLC播放器应用程序
echo 2. 下载地址: https://www.videolan.org/vlc/
echo 3. 首次运行可能需要一些时间初始化
echo.
pause


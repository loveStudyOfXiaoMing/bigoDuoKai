"""
打包脚本 - 将程序打包成Windows可执行文件
使用PyInstaller
"""
import os
import sys
import shutil
import platform
import subprocess

def build_exe():
    """打包成exe"""
    print("=" * 60)
    print("开始打包程序...")
    print("=" * 60)
    
    # 检查PyInstaller是否安装
    try:
        import PyInstaller
    except ImportError:
        print("❌ PyInstaller未安装，正在安装...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
    
    # 根据平台选择分隔符
    if platform.system() == "Windows":
        sep = ";"  # Windows使用分号
        exe_name = "BIGO直播多开工具.exe"
    else:
        sep = ":"  # macOS/Linux使用冒号
        exe_name = "BIGO直播多开工具"
    
    # PyInstaller参数
    cmd = [
        "pyinstaller",
        f"--name=BIGO直播多开工具",
        "--windowed" if platform.system() == "Windows" else "--noconsole",  # GUI应用
        "--onefile",  # 单文件模式
        f"--add-data=requirements.txt{sep}.",  # 包含requirements.txt
        # 排除QtWebEngine，因为使用VLC播放器，不需要WebEngine
        "--exclude-module=PyQt5.QtWebEngineWidgets",
        "--exclude-module=PyQt5.QtWebEngineCore",
        "--exclude-module=PyQt5.QtWebEngine",
        "--hidden-import=PyQt5.QtWidgets",
        "--hidden-import=PyQt5.QtCore",
        "--hidden-import=PyQt5.QtGui",
        "--hidden-import=selenium",
        "--hidden-import=webdriver_manager",
        "--hidden-import=vlc",
        "--hidden-import=requests",
        "--collect-all=PyQt5",
        "--collect-all=selenium",
    ]
    
    # 收集PyQt5后，需要过滤掉WebEngine相关的文件
    # 但PyInstaller命令行不支持过滤，所以使用spec文件更合适
    
    # 添加stream_extractor和selenium_extractor作为数据文件
    if os.path.exists("stream_extractor.py"):
        cmd.append(f"--add-data=stream_extractor.py{sep}.")
    if os.path.exists("selenium_extractor.py"):
        cmd.append(f"--add-data=selenium_extractor.py{sep}.")
    
    # 检查是否存在spec文件，如果存在则使用spec文件（推荐）
    spec_file = "BIGO直播多开工具.spec"
    if os.path.exists(spec_file):
        print(f"✅ 找到spec文件，使用spec文件打包（推荐）")
        print(f"执行命令: pyinstaller {spec_file}")
        print()
        cmd = ["pyinstaller", spec_file]
    else:
        # 添加主程序文件
        cmd.append("start_vlc.py")
        print(f"平台: {platform.system()}")
        print(f"分隔符: {sep}")
        print(f"执行命令: {' '.join(cmd)}")
        print()
    
    # 使用subprocess执行，避免shell解析问题
    try:
        result = subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print()
        print("=" * 60)
        print("❌ 打包失败，请检查错误信息")
        print("=" * 60)
        sys.exit(1)
    
    if result.returncode == 0:
        print()
        print("=" * 60)
        print("✅ 打包成功！")
        print("=" * 60)
        print(f"可执行文件位置: dist/BIGO直播多开工具{'.exe' if platform.system() == 'Windows' else ''}")
        print()
        print("⚠️  注意事项：")
        print("1. Windows系统需要安装VLC播放器应用程序")
        print("2. 首次运行可能需要一些时间初始化")
        print("3. 如果报错，请检查VLC是否正确安装")
    else:
        print()
        print("=" * 60)
        print("❌ 打包失败，请检查错误信息")
        print("=" * 60)

if __name__ == '__main__':
    build_exe()


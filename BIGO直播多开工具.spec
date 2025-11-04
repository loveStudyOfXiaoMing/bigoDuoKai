# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all
import os
import sys
import glob

datas = [('requirements.txt', '.'), ('stream_extractor.py', '.'), ('selenium_extractor.py', '.')]
binaries = []
hiddenimports = ['PyQt5.QtWidgets', 'PyQt5.QtCore', 'PyQt5.QtGui', 'selenium', 'webdriver_manager', 'vlc', 'requests']

# 检测并添加VLC DLL文件（Windows）
if sys.platform == 'win32':
    vlc_paths = [
        r'C:\Program Files\VideoLAN\VLC',
        r'C:\Program Files (x86)\VideoLAN\VLC',
        os.path.join(os.path.expanduser('~'), 'AppData', 'Local', 'Programs', 'VideoLAN', 'VLC'),
    ]
    
    vlc_found = False
    for vlc_path in vlc_paths:
        libvlc_dll = os.path.join(vlc_path, 'libvlc.dll')
        if os.path.exists(libvlc_dll):
            print(f"[INFO] 找到VLC安装路径: {vlc_path}")
            vlc_found = True
            
            # 添加libvlc.dll和libvlccore.dll（必需的）
            # 这些DLL会被PyInstaller提取到临时目录，exe运行时可以访问
            for dll_file in ['libvlc.dll', 'libvlccore.dll']:
                dll_path = os.path.join(vlc_path, dll_file)
                if os.path.exists(dll_path):
                    # 格式: (源路径, 目标目录)
                    binaries.append((dll_path, '.'))
                    print(f"[INFO] 添加VLC DLL: {dll_file} -> {dll_path}")
            
            # 添加plugins目录（VLC插件）
            # 注意：在onefile模式下，plugins目录会被提取到临时目录
            plugins_dir = os.path.join(vlc_path, 'plugins')
            if os.path.exists(plugins_dir):
                # 添加plugins目录到datas，在运行时会被提取到临时目录的plugins文件夹
                datas.append((plugins_dir, 'plugins'))
                print(f"[INFO] 添加VLC插件目录: {plugins_dir} -> plugins")
            
            # 添加VLC的其他必需DLL（如果需要）
            # 某些VLC功能可能需要额外的DLL
            additional_dlls = ['libgcc_s_dw2-1.dll', 'libstdc++-6.dll', 'libwinpthread-1.dll']
            for dll_file in additional_dlls:
                dll_path = os.path.join(vlc_path, dll_file)
                if os.path.exists(dll_path):
                    binaries.append((dll_path, '.'))
                    print(f"[INFO] 添加VLC依赖DLL: {dll_file}")
            
            break
    
    if not vlc_found:
        print("[WARNING] 未找到VLC安装路径，VLC DLL可能无法正常工作")
        print("[WARNING] 请确保已安装VLC播放器: https://www.videolan.org/vlc/")
        print("[WARNING] 打包后的exe运行时，请将VLC的libvlc.dll和libvlccore.dll放在exe同目录")

# 收集PyQt5，但排除QtWebEngine
tmp_ret = collect_all('PyQt5')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# 过滤掉QtWebEngine相关的模块和文件
hiddenimports = [h for h in hiddenimports if 'QtWebEngine' not in h]
binaries = [b for b in binaries if 'QtWebEngine' not in b[0] and 'QtWebEngine' not in str(b)]
datas = [d for d in datas if 'QtWebEngine' not in d[0] and 'QtWebEngine' not in str(d)]

tmp_ret = collect_all('selenium')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

a = Analysis(
    ['start_vlc.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=['.'],  # 添加当前目录到hook路径，以便使用hook-vlc.py
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PyQt5.QtWebEngineWidgets', 'PyQt5.QtWebEngineCore', 'PyQt5.QtWebEngine'],  # 明确排除WebEngine
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='BIGO直播多开工具',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# macOS专用：创建.app bundle
import sys
if sys.platform == 'darwin':
    app = BUNDLE(
        exe,
        name='BIGO直播多开工具.app',
        icon=None,
        bundle_identifier=None,
    )

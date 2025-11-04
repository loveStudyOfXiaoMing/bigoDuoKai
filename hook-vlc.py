"""
PyInstaller hook for python-vlc
确保VLC DLL在打包后能够正确加载
"""
from PyInstaller.utils.hooks import collect_dynamic_libs

# 收集VLC的动态库
binaries = collect_dynamic_libs('vlc')


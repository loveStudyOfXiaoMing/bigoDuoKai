"""
方案1: VLC播放器集成 - 最可靠的视频播放方案
VLC支持几乎所有视频格式和编解码器
支持自动提取视频流URL
"""
import sys
import os
import platform

# 检测是否是PyInstaller打包后的exe，设置DLL搜索路径
if getattr(sys, 'frozen', False):
    # PyInstaller打包后的exe
    base_path = sys._MEIPASS
    # 将临时目录添加到DLL搜索路径，这样python-vlc可以找到libvlc.dll
    if platform.system() == "Windows":
        os.environ['PATH'] = base_path + os.pathsep + os.environ.get('PATH', '')
        # 使用ctypes添加DLL搜索路径
        try:
            import ctypes
            # AddDllDirectory 是Windows 8+的方法
            if hasattr(ctypes, 'windll') and hasattr(ctypes.windll.kernel32, 'AddDllDirectory'):
                ctypes.windll.kernel32.AddDllDirectory(base_path)
            # 或者使用SetDllDirectory（Windows XP+）
            if hasattr(ctypes, 'windll') and hasattr(ctypes.windll.kernel32, 'SetDllDirectory'):
                ctypes.windll.kernel32.SetDllDirectoryW(base_path)
        except:
            pass

try:
    import vlc
    VLC_AVAILABLE = True
except ImportError:
    VLC_AVAILABLE = False
    print("请安装: pip install python-vlc")
except Exception as e:
    VLC_AVAILABLE = False
    print(f"VLC导入失败: {e}")
    print("请确保已安装VLC播放器应用程序")

# 检测是否是PyInstaller打包后的exe
def get_vlc_plugin_path():
    """获取VLC插件路径（打包后支持）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller打包后的exe
        base_path = sys._MEIPASS
        plugin_path = os.path.join(base_path, 'plugins')
        if os.path.exists(plugin_path):
            return plugin_path
    
    # 非打包模式，尝试从系统VLC安装路径获取
    if platform.system() == "Windows":
        vlc_paths = [
            r'C:\Program Files\VideoLAN\VLC',
            r'C:\Program Files (x86)\VideoLAN\VLC',
            os.path.join(os.path.expanduser('~'), 'AppData', 'Local', 'Programs', 'VideoLAN', 'VLC'),
        ]
        for vlc_path in vlc_paths:
            plugin_path = os.path.join(vlc_path, 'plugins')
            if os.path.exists(plugin_path):
                return plugin_path
    
    return None

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLineEdit, QPushButton, QGridLayout,
                             QMessageBox, QFrame, QLabel, QScrollArea, QPushButton)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt5.QtGui import QImage, QPixmap

# 导入视频流提取器
try:
    # 尝试从当前目录导入
    import importlib.util
    import sys
    
    # 动态导入stream_extractor
    if os.path.exists('stream_extractor.py'):
        spec = importlib.util.spec_from_file_location("stream_extractor", "stream_extractor.py")
        stream_extractor_module = importlib.util.module_from_spec(spec)
        sys.modules["stream_extractor"] = stream_extractor_module
        spec.loader.exec_module(stream_extractor_module)
        from stream_extractor import StreamURLExtractor
        EXTRACTOR_AVAILABLE = True
    else:
        # 尝试直接导入
        from stream_extractor import StreamURLExtractor
        EXTRACTOR_AVAILABLE = True
except ImportError as e:
    EXTRACTOR_AVAILABLE = False
    print(f"警告: stream_extractor未找到: {e}")

# 尝试导入Selenium提取器作为备选
try:
    if os.path.exists('selenium_extractor.py'):
        spec = importlib.util.spec_from_file_location("selenium_extractor", "selenium_extractor.py")
        selenium_extractor_module = importlib.util.module_from_spec(spec)
        sys.modules["selenium_extractor"] = selenium_extractor_module
        spec.loader.exec_module(selenium_extractor_module)
        from selenium_extractor import SeleniumStreamExtractor
        SELENIUM_EXTRACTOR_AVAILABLE = True
    else:
        from selenium_extractor import SeleniumStreamExtractor
        SELENIUM_EXTRACTOR_AVAILABLE = True
except ImportError as e:
    SELENIUM_EXTRACTOR_AVAILABLE = False
    print(f"警告: selenium_extractor未找到: {e}")


class VLCPlayerWidget(QWidget):
    """VLC播放器组件"""
    def __init__(self, url, parent=None):
        super().__init__(parent)
        self.url = url
        self.instance = None
        self.mediaplayer = None
        self.status_label = None
        self._vlc_initialized = False
        self._retry_count = 0
        self._max_retries = 3  # 最大重试次数
        
        if not VLC_AVAILABLE:
            self.show_error("请安装: pip install python-vlc")
            return
        
        # 创建状态标签
        self.status_label = QLabel("初始化中...")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("color: blue; font-size: 12px; padding: 10px;")
        layout = QVBoxLayout()
        layout.addWidget(self.status_label)
        self.setLayout(layout)
        
        # 延迟初始化，等待窗口准备好
        QTimer.singleShot(100, self.init_vlc)
    
    def init_vlc(self):
        """初始化VLC"""
        try:
            print(f"[VLC] 初始化VLC，URL: {self.url}")
            self.status_label.setText("正在初始化VLC...")
            
            # 获取VLC插件路径
            plugin_path = get_vlc_plugin_path()
            
            # 创建VLC实例
            vlc_args = [
                '--quiet',
                '--intf', 'dummy',
                '--no-xlib',  # Linux禁用X11
            ]
            
            # 如果找到插件路径，添加到参数中
            if plugin_path:
                vlc_args.extend(['--plugin-path', plugin_path])
                print(f"[VLC] 设置插件路径: {plugin_path}")
            
            # macOS特殊处理（移除无效参数）
            # macOS不需要特殊的fullscreen参数，VLC会自动处理
            
            print(f"[VLC] 创建VLC实例，参数: {vlc_args}")
            try:
                self.instance = vlc.Instance(vlc_args)
            except Exception as e:
                print(f"[VLC] 创建VLC实例时出错: {e}")
                # 尝试使用默认参数
                print(f"[VLC] 尝试使用默认参数...")
                # 如果设置了插件路径但失败，尝试不带插件路径
                if plugin_path:
                    try:
                        # 尝试设置环境变量
                        os.environ['VLC_PLUGIN_PATH'] = plugin_path
                        print(f"[VLC] 设置环境变量 VLC_PLUGIN_PATH={plugin_path}")
                    except:
                        pass
                self.instance = vlc.Instance()
            
            if not self.instance:
                raise Exception("无法创建VLC实例，请确保已安装VLC播放器应用程序")
            
            print(f"[VLC] VLC实例创建成功")
            
            # 创建媒体播放器
            self.mediaplayer = self.instance.media_player_new()
            
            if not self.mediaplayer:
                raise Exception("无法创建VLC媒体播放器")
            
            # 创建媒体对象
            media = self.instance.media_new(self.url)
            self.mediaplayer.set_media(media)
            
            # 设置输出窗口（必须在窗口显示后）
            self.set_vlc_window()
            
            # 播放
            ret = self.mediaplayer.play()
            print(f"[VLC] 播放命令返回: {ret}")
            
            if ret == -1:
                raise Exception("无法播放，请检查URL是否正确")
            
            # 更新状态
            self.status_label.setText("⏳ 正在加载...")
            
            # 监听播放状态（立即检查一次，然后定期检查）
            QTimer.singleShot(500, self.check_playing_state)
            
            self._vlc_initialized = True
            
            print(f"[VLC] VLC初始化完成，开始播放")
            
        except Exception as e:
            error_msg = f"VLC初始化失败: {str(e)}"
            print(f"[VLC] {error_msg}")
            import traceback
            traceback.print_exc()
            self.show_error(error_msg)
    
    def set_vlc_window(self):
        """设置VLC输出窗口"""
        try:
            win_id = self.winId()
            print(f"[VLC] 窗口ID: {win_id}, 类型: {type(win_id)}")
            
            if platform.system() == "Darwin":
                # macOS使用NSView - 需要特殊处理
                try:
                    # PyQt5在macOS上，winId()返回的是NSView的指针
                    # 直接使用可能不行，需要从Qt获取NSView
                    from PyQt5.QtGui import QWindow
                    from PyQt5.QtCore import QEvent
                    
                    # 方法1: 尝试直接使用winId
                    try:
                        # 在某些版本中，可以直接使用
                        self.mediaplayer.set_nsobject(win_id)
                        print("[VLC] macOS窗口设置成功（方法1）")
                        return
                    except:
                        pass
                    
                    # 方法2: 使用ctypes转换
                    try:
                        import ctypes
                        from ctypes import c_void_p
                        ptr = ctypes.c_void_p(int(win_id))
                        self.mediaplayer.set_nsobject(ptr)
                        print("[VLC] macOS窗口设置成功（方法2）")
                        return
                    except Exception as e:
                        print(f"[VLC] 方法2失败: {e}")
                    
                    # 方法3: 尝试获取窗口的NSView
                    try:
                        # 在某些PyQt5版本中需要这样获取
                        widget = self
                        while widget.parent():
                            widget = widget.parent()
                        window = widget.windowHandle()
                        if window:
                            nsview = window.winId()
                            self.mediaplayer.set_nsobject(int(nsview))
                            print("[VLC] macOS窗口设置成功（方法3）")
                            return
                    except Exception as e:
                        print(f"[VLC] 方法3失败: {e}")
                    
                    # 如果所有方法都失败，警告但不抛出异常
                    print("[VLC] 警告: 无法设置macOS窗口，视频可能无法显示")
                    self.status_label.setText("⚠️ 窗口设置失败，视频可能无法显示\n请检查VLC是否正确安装")
                    
                except Exception as e:
                    print(f"[VLC] macOS窗口设置失败: {e}")
                    import traceback
                    traceback.print_exc()
                    
            elif platform.system() == "Windows":
                # Windows使用HWND
                self.mediaplayer.set_hwnd(int(win_id))
                print("[VLC] Windows窗口设置成功")
            else:
                # Linux使用X11
                self.mediaplayer.set_xwindow(int(win_id))
                print("[VLC] Linux窗口设置成功")
                
        except Exception as e:
            print(f"[VLC] 设置窗口失败: {e}")
            import traceback
            traceback.print_exc()
            # 不抛出异常，让播放继续尝试
    
    def check_playing_state(self):
        """检查播放状态"""
        if not self.mediaplayer:
            return
        
        try:
            state = self.mediaplayer.get_state()
            print(f"[VLC] 播放状态: {state} (0=NothingSpecial, 1=Opening, 2=Buffering, 3=Playing, 4=Paused, 5=Stopped, 6=Ended, 7=Error)")
            
            # VLC状态常量
            # 0: NothingSpecial, 1: Opening, 2: Buffering, 3: Playing, 4: Paused, 5: Stopped, 6: Ended, 7: Error
            
            if state == 3:  # Playing
                self.status_label.setText("✅ 正在播放")
                self.status_label.setStyleSheet("color: green; font-size: 12px; padding: 10px;")
                # 播放成功，停止检查
                return
            elif state == 1:  # Opening
                self.status_label.setText("⏳ 正在打开...")
                self.status_label.setStyleSheet("color: blue; font-size: 12px; padding: 10px;")
                QTimer.singleShot(1000, self.check_playing_state)
            elif state == 2:  # Buffering
                self.status_label.setText("⏳ 缓冲中...")
                self.status_label.setStyleSheet("color: orange; font-size: 12px; padding: 10px;")
                QTimer.singleShot(1000, self.check_playing_state)
            elif state == 7:  # Error
                error_msg = "播放错误"
                # 尝试获取详细错误信息
                try:
                    media = self.mediaplayer.get_media()
                    if media:
                        meta = media.get_meta(0)  # 获取媒体信息
                        if meta:
                            error_msg += f": {meta}"
                except:
                    pass
                self.show_error(f"{error_msg}，请检查URL是否正确或网络连接")
            elif state == 6:  # Ended
                # Ended状态可能是：
                # 1. 视频流很快就结束了（不太可能）
                # 2. 加载失败，VLC认为播放结束了
                # 检查播放位置来判断
                try:
                    position = self.mediaplayer.get_position()
                    length = self.mediaplayer.get_length()
                    print(f"[VLC] 播放位置: {position}, 总长度: {length}ms")
                    
                    # 如果位置是0或长度很小，可能是加载失败
                    if length <= 0 or (length > 0 and position < 0.01):
                        # 检查重试次数
                        if self._retry_count < self._max_retries:
                            self._retry_count += 1
                            print(f"[VLC] 播放似乎未开始，尝试重新播放 ({self._retry_count}/{self._max_retries})...")
                            self.status_label.setText(f"⏳ 重新尝试播放 ({self._retry_count}/{self._max_retries})...")
                            self.status_label.setStyleSheet("color: orange; font-size: 12px; padding: 10px;")
                            
                            # 重新设置媒体并播放
                            media = self.instance.media_new(self.url)
                            self.mediaplayer.set_media(media)
                            self.mediaplayer.play()
                            QTimer.singleShot(2000, self.check_playing_state)
                        else:
                            # 超过最大重试次数
                            print(f"[VLC] 已达到最大重试次数，停止重试")
                            self.show_error(f"视频流加载失败\n\n可能的原因：\n1. 视频流URL已过期（BIGO Live的URL有时效性）\n2. 网络连接问题\n3. 视频流格式不支持\n\n建议：\n- 重新输入URL获取新的视频流地址\n- 检查网络连接")
                    else:
                        # 可能是正常结束（播放了很长时间）
                        self.status_label.setText("✅ 播放完成")
                        self.status_label.setStyleSheet("color: green; font-size: 12px; padding: 10px;")
                except Exception as e:
                    print(f"[VLC] 检查播放位置失败: {e}")
                    import traceback
                    traceback.print_exc()
                    # 如果检查失败，可能是加载失败
                    if self._retry_count < self._max_retries:
                        self._retry_count += 1
                        print(f"[VLC] 检查失败，尝试重新播放 ({self._retry_count}/{self._max_retries})...")
                        self.status_label.setText(f"⏳ 重新尝试播放 ({self._retry_count}/{self._max_retries})...")
                        self.mediaplayer.play()
                        QTimer.singleShot(2000, self.check_playing_state)
                    else:
                        self.show_error("视频流加载失败，可能是URL已过期或网络问题\n请尝试刷新页面重新获取视频流URL")
            elif state == 5:  # Stopped
                # 如果已停止但还在初始化，可能是URL无效
                if self._vlc_initialized:
                    if self._retry_count < self._max_retries:
                        self._retry_count += 1
                        print(f"[VLC] 播放已停止，尝试重新播放 ({self._retry_count}/{self._max_retries})...")
                        self.status_label.setText(f"⏳ 重新尝试播放 ({self._retry_count}/{self._max_retries})...")
                        self.status_label.setStyleSheet("color: orange; font-size: 12px; padding: 10px;")
                        # 尝试重新播放
                        self.mediaplayer.play()
                        QTimer.singleShot(2000, self.check_playing_state)
                    else:
                        self.show_error("播放已停止，请检查URL是否有效或视频流是否已过期")
            elif state == 0:  # NothingSpecial
                # 刚初始化，继续等待
                self.status_label.setText("⏳ 初始化中...")
                self.status_label.setStyleSheet("color: blue; font-size: 12px; padding: 10px;")
                QTimer.singleShot(1000, self.check_playing_state)
            
        except Exception as e:
            print(f"[VLC] 检查状态失败: {e}")
            import traceback
            traceback.print_exc()
    
    def show_error(self, message):
        """显示错误信息"""
        if self.status_label:
            self.status_label.setText(f"❌ {message}")
            self.status_label.setStyleSheet("color: red; font-size: 12px; padding: 20px;")
        else:
            error_label = QLabel(message)
            error_label.setAlignment(Qt.AlignCenter)
            error_label.setWordWrap(True)
            error_label.setStyleSheet("color: red; font-size: 12px; padding: 20px;")
            layout = QVBoxLayout()
            layout.addWidget(error_label)
            self.setLayout(layout)
    
    def showEvent(self, event):
        """窗口显示事件"""
        super().showEvent(event)
        # 窗口显示后再次设置VLC窗口
        if self.mediaplayer and self._vlc_initialized:
            QTimer.singleShot(200, self.set_vlc_window)
    
    def resizeEvent(self, event):
        """窗口大小改变"""
        super().resizeEvent(event)
        # 如果VLC已初始化，重新设置窗口大小
        if self.mediaplayer and self._vlc_initialized:
            QTimer.singleShot(100, self.set_vlc_window)
    
    def play(self):
        """播放"""
        if self.mediaplayer:
            self.mediaplayer.play()
    
    def pause(self):
        """暂停"""
        if self.mediaplayer:
            self.mediaplayer.pause()
    
    def stop(self):
        """停止"""
        if self.mediaplayer:
            self.mediaplayer.stop()
    
    def closeEvent(self, event):
        """关闭时清理"""
        if self.mediaplayer:
            self.mediaplayer.stop()
            self.mediaplayer.release()
        if self.instance:
            self.instance.release()
        event.accept()


class BrowserManagerApp(QMainWindow):
    """浏览器管理器 - VLC方案"""
    def __init__(self):
        super().__init__()
        self.browser_windows = []
        self.max_browsers = 10
        self.columns = 5
        self.rows = 2
        self.initUI()
    
    def initUI(self):
        self.setWindowTitle('VLC直播播放器 - 支持多开')
        self.setGeometry(100, 100, 1400, 700)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout()
        main_layout.setSpacing(5)
        central_widget.setLayout(main_layout)
        
        # 标题
        title_label = QLabel('VLC直播播放器 - 完整编解码器支持')
        title_label.setStyleSheet(
            "font-size: 14px; font-weight: bold; padding: 8px; background-color: #e0e0e0; border-radius: 4px;")
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)
        
        # 说明
        if not VLC_AVAILABLE:
            info_label = QLabel("⚠️ 请安装VLC: pip install python-vlc\n注意：还需要安装VLC播放器应用程序")
            info_label.setStyleSheet("background-color: #fff3cd; color: #856404; padding: 10px; border-radius: 4px;")
            info_label.setAlignment(Qt.AlignCenter)
            main_layout.addWidget(info_label)
        else:
            info_label = QLabel(
                "✅ 使用VLC播放器引擎\n"
                "支持几乎所有视频格式和编解码器\n"
                "💡 可以直接输入网页URL（如BIGO Live、虎牙等），系统会自动提取视频流\n"
                "也支持直接输入视频流URL（.m3u8、.flv等）"
            )
            info_label.setStyleSheet("color: #666; font-size: 11px; padding: 5px;")
            info_label.setAlignment(Qt.AlignCenter)
            main_layout.addWidget(info_label)
        
        # 输入区域
        input_frame = QFrame()
        input_frame.setFrameStyle(QFrame.StyledPanel)
        input_frame.setStyleSheet(
            "background-color: #f8f8f8; padding: 8px; border: 1px solid #ddd; border-radius: 4px;")
        input_layout = QHBoxLayout()
        input_layout.setSpacing(10)
        input_frame.setLayout(input_layout)
        
        self.link_input = QLineEdit()
        self.link_input.setPlaceholderText('请输入网页URL或视频流URL（如: https://www.bigo.tv/cn/992057695）')
        self.link_input.setStyleSheet("padding: 8px; font-size: 14px; border: 1px solid #ccc; border-radius: 4px;")
        self.link_input.returnPressed.connect(self.add_browser)
        input_layout.addWidget(self.link_input)
        
        add_button = QPushButton('创建播放窗口')
        add_button.setStyleSheet("""
            QPushButton {
                padding: 8px 16px; 
                font-size: 14px; 
                background-color: #4CAF50; 
                color: white; 
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        add_button.clicked.connect(self.add_browser)
        input_layout.addWidget(add_button)
        
        main_layout.addWidget(input_frame)
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("QScrollArea { border: 1px solid #ddd; border-radius: 4px; }")
        
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(5)
        self.grid_layout.setContentsMargins(5, 5, 5, 5)
        self.grid_container.setLayout(self.grid_layout)
        
        scroll_area.setWidget(self.grid_container)
        main_layout.addWidget(scroll_area, 1)
        
        self.statusBar().showMessage('就绪 - VLC播放器')
        self.update_add_button_state()
    
    def update_add_button_state(self):
        for child in self.findChildren(QPushButton):
            if child.text() == '创建播放窗口':
                child.setEnabled(len(self.browser_windows) < self.max_browsers and VLC_AVAILABLE)
                break
    
    def add_browser(self):
        if not VLC_AVAILABLE:
            QMessageBox.warning(self, '错误', 
                              '请先安装:\n'
                              '1. VLC播放器应用程序（从官网下载）\n'
                              '2. pip install python-vlc')
            return
        
        if len(self.browser_windows) >= self.max_browsers:
            QMessageBox.warning(self, '达到上限', f'最多只能创建{self.max_browsers}个窗口')
            return
        
        url = self.link_input.text().strip()
        if not url:
            QMessageBox.warning(self, '输入错误', '请输入有效的URL')
            return
        
        # 添加http/https前缀
        if not url.startswith(('http://', 'https://', 'rtsp://', 'rtmp://')):
            url = 'https://' + url
        
        # 检查是否是视频流URL
        is_stream_url = any(ext in url.lower() for ext in ['.m3u8', '.flv', '.ts', '.mp4', 'rtsp://', 'rtmp://'])
        
        if not is_stream_url and EXTRACTOR_AVAILABLE:
            # 需要提取视频流URL
            self.extract_and_play(url)
        else:
            # 直接使用URL（可能是视频流URL或不需要提取）
            self.create_player(url)
    
    def extract_and_play(self, page_url):
        """提取视频流URL并播放"""
        # 显示提取进度
        extracting_label = QLabel("正在提取视频流URL...")
        extracting_label.setAlignment(Qt.AlignCenter)
        extracting_label.setStyleSheet("color: blue; font-size: 12px; padding: 20px;")
        
        # 创建临时窗口显示提取状态
        temp_frame = QFrame()
        temp_frame.setStyleSheet("QFrame { border: 2px solid #ddd; border-radius: 4px; background-color: white; }")
        temp_layout = QVBoxLayout()
        temp_layout.addWidget(extracting_label)
        temp_frame.setLayout(temp_layout)
        
        index = len(self.browser_windows)
        row = index // self.columns
        col = index % self.columns
        self.grid_layout.addWidget(temp_frame, row, col)
        
        # 在后台线程中提取
        class ExtractThread(QThread):
            finished = pyqtSignal(str, str)  # stream_url, error
            
            def run(self):
                # 先尝试HTTP方法
                extractor = StreamURLExtractor()
                stream_url, error = extractor.extract_stream_url(page_url)
                
                # 如果HTTP方法失败，尝试Selenium
                if not stream_url and SELENIUM_EXTRACTOR_AVAILABLE:
                    print("[EXTRACT] HTTP方法失败，尝试使用Selenium...")
                    selenium_extractor = SeleniumStreamExtractor()
                    stream_url, error = selenium_extractor.extract_stream_url(page_url)
                
                self.finished.emit(stream_url or "", error or "")
        
        self.extract_thread = ExtractThread()
        self.extract_thread.finished.connect(lambda stream_url, error: self.on_extract_finished(stream_url, error, temp_frame, page_url))
        self.extract_thread.start()
    
    def on_extract_finished(self, stream_url, error, temp_frame, original_url):
        """提取完成回调"""
        # 移除临时窗口
        self.grid_layout.removeWidget(temp_frame)
        temp_frame.deleteLater()
        
        if stream_url:
            self.statusBar().showMessage(f'成功提取视频流URL，开始播放')
            self.create_player(stream_url, original_url)
        else:
            QMessageBox.warning(self, '提取失败', 
                              f'无法从网页中提取视频流URL\n\n'
                              f'错误: {error}\n\n'
                              f'请尝试:\n'
                              f'1. 检查网络连接\n'
                              f'2. 确认URL是否正确\n'
                              f'3. 或手动提取视频流URL')
    
    def create_player(self, url, display_url=None):
        """创建播放器"""
        # 计算网格位置
        index = len(self.browser_windows)
        row = index // self.columns
        col = index % self.columns
        
        # 创建框架
        browser_frame = QFrame()
        browser_frame.setFrameStyle(QFrame.StyledPanel)
        browser_frame.setLineWidth(1)
        browser_frame.setStyleSheet("QFrame { border: 2px solid #ddd; border-radius: 4px; background-color: black; }")
        frame_layout = QVBoxLayout()
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)
        browser_frame.setLayout(frame_layout)
        
        # 标题栏
        title_bar = QWidget()
        title_bar.setStyleSheet(
            "background-color: #e0e0e0; padding: 4px; border-bottom: 1px solid #ccc;")
        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(4, 2, 4, 2)
        title_layout.setSpacing(4)
        title_bar.setLayout(title_layout)
        
        # 显示原始URL或视频流URL
        display_text = display_url if display_url else url
        title_label = QLabel(display_text[:30] + '...' if len(display_text) > 30 else display_text)
        title_label.setStyleSheet("font-weight: bold; font-size: 11px;")
        title_label.setWordWrap(True)
        
        close_button = QPushButton('×')
        close_button.setFixedSize(20, 20)
        close_button.setStyleSheet("""
            QPushButton { 
                font-weight: bold; 
                border: none; 
                font-size: 14px;
            } 
            QPushButton:hover { 
                background-color: #ff4444; 
                color: white;
                border-radius: 2px;
            }
        """)
        
        title_layout.addWidget(title_label, 1)
        title_layout.addWidget(close_button)
        
        # 创建VLC播放器
        try:
            player = VLCPlayerWidget(url)
            player.setMinimumSize(200, 150)
            
            frame_layout.addWidget(title_bar, 0)
            frame_layout.addWidget(player, 1)
            
            browser_info = {
                'frame': browser_frame,
                'player': player,
                'title_label': title_label,
                'url': url,
                'display_url': display_url or url,
                'row': row,
                'col': col
            }
            self.browser_windows.append(browser_info)
            
            close_button.clicked.connect(lambda: self.remove_browser(browser_frame))
            
            self.grid_layout.addWidget(browser_frame, row, col)
            
            for i in range(self.columns):
                self.grid_layout.setColumnStretch(i, 1)
            for i in range(self.rows):
                self.grid_layout.setRowStretch(i, 1)
            
            self.link_input.clear()
            self.statusBar().showMessage(f'正在播放: {url} ({len(self.browser_windows)}/{self.max_browsers})')
            
        except Exception as e:
            QMessageBox.critical(self, '错误', f'创建播放器时出错: {str(e)}')
            browser_frame.deleteLater()
        
        self.update_add_button_state()
    
    def remove_browser(self, browser_frame):
        for i, info in enumerate(self.browser_windows):
            if info['frame'] == browser_frame:
                info['player'].close()
                self.grid_layout.removeWidget(browser_frame)
                browser_frame.deleteLater()
                self.browser_windows.pop(i)
                break
        
        self.rearrange_browsers()
        self.statusBar().showMessage(f'窗口已移除 ({len(self.browser_windows)}/{self.max_browsers})')
        self.update_add_button_state()
    
    def rearrange_browsers(self):
        for i in reversed(range(self.grid_layout.count())):
            widget = self.grid_layout.itemAt(i).widget()
            if widget:
                self.grid_layout.removeWidget(widget)
        
        for i, info in enumerate(self.browser_windows):
            row = i // self.columns
            col = i % self.columns
            info['row'] = row
            info['col'] = col
            self.grid_layout.addWidget(info['frame'], row, col)
        
        for i in range(self.columns):
            self.grid_layout.setColumnStretch(i, 1)
        for i in range(self.rows):
            self.grid_layout.setRowStretch(i, 1)
    
    def closeEvent(self, event):
        for info in self.browser_windows:
            try:
                info['player'].close()
            except:
                pass
        event.accept()


if __name__ == '__main__':
    if not VLC_AVAILABLE:
        print("=" * 60)
        print("错误: python-vlc未安装")
        print("=" * 60)
        print("请运行:")
        print("  1. 安装VLC播放器应用程序:")
        print("     macOS: brew install vlc")
        print("     Windows: 从 https://www.videolan.org/ 下载")
        print("  2. pip install python-vlc")
        print("=" * 60)
        sys.exit(1)
    
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = BrowserManagerApp()
    window.show()
    
    sys.exit(app.exec_())


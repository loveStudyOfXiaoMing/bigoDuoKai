"""
使用Selenium提取视频流URL - 支持JavaScript动态加载的页面
"""
import re
import json
import time
from urllib.parse import urlparse

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    print("警告: selenium未安装。请运行: pip install selenium webdriver-manager")


class SeleniumStreamExtractor:
    """使用Selenium提取视频流URL"""
    
    def __init__(self):
        self.driver = None
    
    def extract_stream_url(self, page_url):
        """从网页URL提取视频流URL"""
        if not SELENIUM_AVAILABLE:
            return None, "selenium未安装，请运行: pip install selenium webdriver-manager"
        
        try:
            print(f"[SELENIUM] 正在提取视频流URL: {page_url}")
            
            # 创建无头浏览器
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_argument('--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            
            # 启用性能日志
            chrome_options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
            
            try:
                from webdriver_manager.chrome import ChromeDriverManager
                service = Service(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
            except:
                self.driver = webdriver.Chrome(options=chrome_options)
            
            # 访问页面
            print(f"[SELENIUM] 加载页面...")
            self.driver.get(page_url)
            
            # 等待页面加载和JavaScript执行
            print("[SELENIUM] 等待页面加载...")
            time.sleep(3)
            
            # 等待DOM加载完成
            try:
                WebDriverWait(self.driver, 10).until(
                    lambda d: d.execute_script('return document.readyState') == 'complete'
                )
            except:
                pass
            
            # 额外等待JavaScript执行（BIGO Live需要时间加载视频流）
            time.sleep(5)
            
            # 方法1: 从网络请求中提取（最可靠）
            print("[SELENIUM] 检查网络请求...")
            stream_url = self._extract_from_network_logs()
            
            if stream_url:
                print(f"[SELENIUM] ✅ 从网络请求找到视频流URL: {stream_url}")
                self.driver.quit()
                return stream_url, None
            
            # 方法2: 从页面JavaScript变量中提取
            print("[SELENIUM] 检查JavaScript变量...")
            stream_url = self._extract_from_javascript()
            
            if stream_url:
                print(f"[SELENIUM] ✅ 从JavaScript找到URL: {stream_url}")
                self.driver.quit()
                return stream_url, None
            
            # 方法3: 从页面源码中提取
            print("[SELENIUM] 检查页面源码...")
            html = self.driver.page_source
            stream_url = self._extract_from_html(html)
            
            self.driver.quit()
            
            if stream_url:
                print(f"[SELENIUM] ✅ 从HTML找到URL: {stream_url}")
                return stream_url, None
            
            return None, "无法提取视频流URL"
            
        except Exception as e:
            if self.driver:
                self.driver.quit()
            print(f"[SELENIUM] 提取失败: {e}")
            import traceback
            traceback.print_exc()
            return None, f"提取失败: {str(e)}"
    
    def _extract_from_network_logs(self):
        """从网络日志中提取"""
        try:
            # 获取性能日志
            logs = self.driver.get_log('performance')
            m3u8_urls = []
            other_stream_urls = []
            
            # 需要过滤掉的URL模式（不是视频流）
            exclude_patterns = [
                'front-perf.like-video.com',
                'facebook.com',
                'google-analytics.com',
                'googletagmanager.com',
                'static-act.da7akni.net',
                'support-json.like.video',
                '.css',
                '.js',
                '.png',
                '.jpg',
                '.gif',
                'api/call',
                'json?uri=',
            ]
            
            def is_valid_stream_url(url):
                """检查URL是否是有效的视频流URL"""
                if not url:
                    return False
                
                # 排除非视频流URL
                for pattern in exclude_patterns:
                    if pattern in url.lower():
                        return False
                
                # 必须包含视频流标识
                if '.m3u8' in url or '.flv' in url or '.ts' in url:
                    return True
                
                return False
            
            for log in logs:
                try:
                    message = json.loads(log['message'])
                    method = message['message'].get('method', '')
                    params = message['message'].get('params', {})
                    
                    if method == 'Network.responseReceived':
                        response = params.get('response', {})
                        url = response.get('url', '')
                        if is_valid_stream_url(url):
                            if '.m3u8' in url:
                                m3u8_urls.append(url)
                            elif '.flv' in url or '.ts' in url:
                                other_stream_urls.append(url)
                    
                    elif method == 'Network.requestWillBeSent':
                        # 这个很重要！BIGO Live的.m3u8 URL通常在这里
                        request = params.get('request', {})
                        url = request.get('url', '')
                        if is_valid_stream_url(url):
                            if '.m3u8' in url:
                                m3u8_urls.append(url)
                            elif '.flv' in url or '.ts' in url:
                                other_stream_urls.append(url)
                except:
                    continue
            
            # 优先返回.m3u8 URL（去重）
            if m3u8_urls:
                # 去重并返回第一个
                unique_urls = list(dict.fromkeys(m3u8_urls))
                print(f"[SELENIUM] 找到 {len(unique_urls)} 个M3U8 URL")
                return unique_urls[0]
            
            # 如果没有.m3u8，返回其他格式
            if other_stream_urls:
                unique_urls = list(dict.fromkeys(other_stream_urls))
                print(f"[SELENIUM] 找到 {len(unique_urls)} 个其他格式视频流URL")
                return unique_urls[0]
                
        except Exception as e:
            print(f"[SELENIUM] 网络日志提取错误: {e}")
            import traceback
            traceback.print_exc()
        return None
    
    def _extract_from_javascript(self):
        """从JavaScript变量中提取"""
        try:
            # 尝试执行JavaScript获取视频流URL
            scripts = [
                "return window.__PLAYER_CONFIG__?.streamUrl",
                "return window.__STREAM_URL__",
                "return window.streamUrl",
                "return window.hlsUrl",
                "return document.querySelector('video')?.src",
                """
                var videos = document.querySelectorAll('video');
                if (videos.length > 0) {
                    return videos[0].src || videos[0].currentSrc;
                }
                return null;
                """,
            ]
            
            for script in scripts:
                try:
                    result = self.driver.execute_script(script)
                    if result and isinstance(result, str) and ('m3u8' in result or 'flv' in result):
                        return result
                except:
                    continue
        except:
            pass
        return None
    
    def _extract_from_html(self, html):
        """从HTML中提取"""
        patterns = [
            r'"hls_url":\s*"([^"]+)"',
            r'"hlsUrl":\s*"([^"]+)"',
            r'"playUrl":\s*"([^"]+)"',
            r'"streamUrl":\s*"([^"]+)"',
            r'(https?://[^"\s<>]+\.m3u8[^"\s<>]*)',
            r'(https?://[^"\s<>]+\.flv[^"\s<>]*)',
        ]
        
        found_urls = []
        for pattern in patterns:
            matches = re.findall(pattern, html)
            for match in matches:
                if match not in found_urls and ('m3u8' in match or 'flv' in match):
                    found_urls.append(match)
        
        if found_urls:
            for url in found_urls:
                if '.m3u8' in url:
                    return url
            return found_urls[0]
        
        return None


# 更新stream_extractor.py以使用Selenium作为备选
def create_hybrid_extractor():
    """创建混合提取器"""
    from stream_extractor import StreamURLExtractor
    
    class HybridExtractor:
        def __init__(self):
            self.http_extractor = StreamURLExtractor()
            self.selenium_extractor = SeleniumStreamExtractor() if SELENIUM_AVAILABLE else None
        
        def extract_stream_url(self, page_url):
            """提取视频流URL，先尝试HTTP方法，失败则使用Selenium"""
            # 先尝试HTTP方法
            stream_url, error = self.http_extractor.extract_stream_url(page_url)
            if stream_url:
                return stream_url, None
            
            # 如果HTTP方法失败，尝试Selenium
            if self.selenium_extractor:
                print("[EXTRACT] HTTP方法失败，尝试使用Selenium...")
                return self.selenium_extractor.extract_stream_url(page_url)
            
            return None, error or "所有提取方法都失败"
    
    return HybridExtractor()


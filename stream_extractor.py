"""
视频流URL提取器 - 从直播平台网页中提取视频流URL
支持BIGO Live、虎牙、斗鱼等平台
"""
import re
import json
import requests
from urllib.parse import urlparse, parse_qs


class StreamURLExtractor:
    """视频流URL提取器"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
    
    def extract_stream_url(self, page_url):
        """从网页URL提取视频流URL"""
        print(f"[EXTRACT] 正在提取视频流URL: {page_url}")
        
        # 判断平台类型
        if 'bigo.tv' in page_url:
            return self.extract_bigo_stream(page_url)
        elif 'huya.com' in page_url:
            return self.extract_huya_stream(page_url)
        elif 'douyu.com' in page_url:
            return self.extract_douyu_stream(page_url)
        elif 'bilibili.com' in page_url:
            return self.extract_bilibili_stream(page_url)
        else:
            # 尝试通用方法
            return self.extract_generic_stream(page_url)
    
    def extract_bigo_stream(self, page_url):
        """提取BIGO Live视频流"""
        try:
            print("[EXTRACT] BIGO Live平台")
            
            # 从URL中提取房间ID
            room_id_match = re.search(r'/(\d+)$', page_url)
            if not room_id_match:
                return None, "无法从URL中提取房间ID"
            
            room_id = room_id_match.group(1)
            print(f"[EXTRACT] 房间ID: {room_id}")
            
            # 方法1: 尝试BIGO Live的API
            api_urls = [
                f"https://www.bigo.tv/OInterface/getVideoParam?bigoId={room_id}",
                f"https://www.bigo.tv/OInterface/getVideoParam?roomId={room_id}",
                f"https://www.bigo.tv/api/viewer/v3/room/info?roomId={room_id}",
            ]
            
            # 更新headers以绕过反爬虫
            headers = {
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Referer': page_url,
                'Origin': 'https://www.bigo.tv',
            }
            
            for api_url in api_urls:
                try:
                    print(f"[EXTRACT] 尝试API: {api_url}")
                    response = self.session.get(api_url, headers=headers, timeout=10)
                    print(f"[EXTRACT] API响应状态: {response.status_code}")
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            print(f"[EXTRACT] API响应数据: {json.dumps(data, indent=2, ensure_ascii=False)[:1000]}")
                            
                            # 递归查找视频流URL
                            stream_url = self._find_stream_url_in_data(data)
                            
                            if stream_url:
                                print(f"[EXTRACT] 找到视频流URL: {stream_url}")
                                return stream_url, None
                        except json.JSONDecodeError:
                            # 如果不是JSON，尝试从文本中提取
                            text = response.text
                            print(f"[EXTRACT] 响应文本（前500字符）: {text[:500]}")
                            stream_url = self._extract_url_from_text(text)
                            if stream_url:
                                return stream_url, None
                            
                except requests.exceptions.RequestException as e:
                    print(f"[EXTRACT] API请求失败: {e}")
                    continue
            
            # 方法2: 从页面HTML中提取
            print("[EXTRACT] 尝试从页面HTML提取")
            try:
                response = self.session.get(page_url, headers=headers, timeout=10)
                html = response.text
                print(f"[EXTRACT] HTML长度: {len(html)}")
                
                # 查找可能的视频流URL
                patterns = [
                    r'"hls_url":\s*"([^"]+)"',
                    r'"hlsUrl":\s*"([^"]+)"',
                    r'"playUrl":\s*"([^"]+)"',
                    r'"streamUrl":\s*"([^"]+)"',
                    r'"stream_url":\s*"([^"]+)"',
                    r'"video_url":\s*"([^"]+)"',
                    r'"videoUrl":\s*"([^"]+)"',
                    r'(https?://[^"\s<>]+\.m3u8[^"\s<>]*)',
                    r'(https?://[^"\s<>]+\.flv[^"\s<>]*)',
                    r'(https?://[^"\s<>]*bigo[^"\s<>]*\.m3u8[^"\s<>]*)',
                    r'(https?://[^"\s<>]*bigo[^"\s<>]*\.flv[^"\s<>]*)',
                    r'(https?://[^"\s<>]*cdn[^"\s<>]*\.m3u8[^"\s<>]*)',
                    r'(https?://[^"\s<>]*cdn[^"\s<>]*\.flv[^"\s<>]*)',
                ]
                
                found_urls = []
                for pattern in patterns:
                    matches = re.findall(pattern, html)
                    for match in matches:
                        if match not in found_urls and ('m3u8' in match or 'flv' in match):
                            found_urls.append(match)
                            print(f"[EXTRACT] 从HTML找到URL: {match}")
                
                if found_urls:
                    # 优先返回m3u8
                    for url in found_urls:
                        if '.m3u8' in url:
                            return url, None
                    return found_urls[0], None
                            
            except Exception as e:
                print(f"[EXTRACT] HTML提取失败: {e}")
                import traceback
                traceback.print_exc()
            
            return None, "无法从API或页面中提取视频流URL，可能需要登录或使用其他方法"
                
        except Exception as e:
            print(f"[EXTRACT] 提取失败: {e}")
            import traceback
            traceback.print_exc()
            return None, f"提取失败: {str(e)}"
    
    def _find_stream_url_in_data(self, data, depth=0):
        """递归查找数据中的视频流URL"""
        if depth > 5:  # 防止无限递归
            return None
            
        if isinstance(data, dict):
            # 检查常见的关键字段
            for key in ['hls_url', 'hlsUrl', 'stream_url', 'streamUrl', 'playUrl', 
                        'play_url', 'video_url', 'videoUrl', 'url', 'stream', 'play']:
                if key in data:
                    value = data[key]
                    if isinstance(value, str) and ('m3u8' in value or 'flv' in value):
                        return value
                    elif isinstance(value, (dict, list)):
                        result = self._find_stream_url_in_data(value, depth + 1)
                        if result:
                            return result
            
            # 递归搜索所有值
            for value in data.values():
                result = self._find_stream_url_in_data(value, depth + 1)
                if result:
                    return result
                    
        elif isinstance(data, list):
            for item in data:
                result = self._find_stream_url_in_data(item, depth + 1)
                if result:
                    return result
                    
        elif isinstance(data, str):
            if ('m3u8' in data or 'flv' in data) and data.startswith('http'):
                return data
                
        return None
    
    def _extract_url_from_text(self, text):
        """从文本中提取URL"""
        patterns = [
            r'(https?://[^\s<>"]+\.m3u8[^\s<>"]*)',
            r'(https?://[^\s<>"]+\.flv[^\s<>"]*)',
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches:
                return matches[0]
        return None
    
    def extract_huya_stream(self, page_url):
        """提取虎牙视频流"""
        try:
            print("[EXTRACT] 虎牙平台")
            
            # 获取页面内容
            response = self.session.get(page_url, timeout=10)
            if response.status_code != 200:
                return None, f"无法访问页面: {response.status_code}"
            
            html = response.text
            
            # 查找视频流URL（通常在JavaScript变量中）
            patterns = [
                r'"stream":\s*"([^"]+)"',
                r'"playUrl":\s*"([^"]+)"',
                r'"m3u8":\s*"([^"]+)"',
                r'(https?://[^"\s]+\.m3u8[^"\s]*)',
                r'(https?://[^"\s]+\.flv[^"\s]*)',
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, html)
                for match in matches:
                    if 'm3u8' in match or 'flv' in match:
                        print(f"[EXTRACT] 找到视频流URL: {match}")
                        return match, None
            
            return None, "页面中未找到视频流URL"
            
        except Exception as e:
            return None, f"提取失败: {str(e)}"
    
    def extract_douyu_stream(self, page_url):
        """提取斗鱼视频流"""
        try:
            print("[EXTRACT] 斗鱼平台")
            # 类似虎牙的方法
            response = self.session.get(page_url, timeout=10)
            html = response.text
            
            patterns = [
                r'"stream":\s*"([^"]+)"',
                r'(https?://[^"\s]+\.m3u8[^"\s]*)',
                r'(https?://[^"\s]+\.flv[^"\s]*)',
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, html)
                for match in matches:
                    if 'm3u8' in match or 'flv' in match:
                        return match, None
            
            return None, "页面中未找到视频流URL"
        except Exception as e:
            return None, f"提取失败: {str(e)}"
    
    def extract_bilibili_stream(self, page_url):
        """提取B站视频流"""
        try:
            print("[EXTRACT] B站平台")
            # B站通常需要更复杂的处理
            return None, "B站需要特殊处理，暂不支持"
        except Exception as e:
            return None, f"提取失败: {str(e)}"
    
    def extract_generic_stream(self, page_url):
        """通用提取方法"""
        try:
            print("[EXTRACT] 使用通用方法")
            
            # 获取页面内容
            response = self.session.get(page_url, timeout=10)
            if response.status_code != 200:
                return None, f"无法访问页面: {response.status_code}"
            
            html = response.text
            
            # 查找所有可能的视频流URL
            patterns = [
                r'(https?://[^"\s<>]+\.m3u8[^"\s<>]*)',
                r'(https?://[^"\s<>]+\.flv[^"\s<>]*)',
                r'(https?://[^"\s<>]+\.ts[^"\s<>]*)',
                r'"(https?://[^"]*stream[^"]*)"',
                r'"(https?://[^"]*play[^"]*)"',
            ]
            
            found_urls = []
            for pattern in patterns:
                matches = re.findall(pattern, html)
                for match in matches:
                    if match not in found_urls:
                        found_urls.append(match)
            
            if found_urls:
                # 优先返回m3u8，然后是flv
                for url in found_urls:
                    if '.m3u8' in url:
                        print(f"[EXTRACT] 找到视频流URL: {url}")
                        return url, None
                
                print(f"[EXTRACT] 找到视频流URL: {found_urls[0]}")
                return found_urls[0], None
            
            return None, "页面中未找到视频流URL"
            
        except Exception as e:
            return None, f"提取失败: {str(e)}"


def test_extractor():
    """测试提取器"""
    extractor = StreamURLExtractor()
    
    # 测试BIGO Live
    test_url = "https://www.bigo.tv/cn/992057695"
    stream_url, error = extractor.extract_stream_url(test_url)
    
    if stream_url:
        print(f"✅ 成功提取: {stream_url}")
    else:
        print(f"❌ 提取失败: {error}")


if __name__ == '__main__':
    test_extractor()


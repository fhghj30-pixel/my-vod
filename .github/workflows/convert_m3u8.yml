import re
import json
import base64
import requests

# 多源配置池：包含饭太硬主站、GitHub 同步镜像源，防止海外服务器 IP 被单点拦截
TVBOX_SOURCES = [
    "http://www.饭太硬.com/tv",
    "https://raw.githubusercontent.com/yoursmile66/TVBox/main/XC.json",
    "https://raw.githubusercontent.com/FongMi/CatVodSpider/main/json/config.json",
    "https://raw.githubusercontent.com/gaotianliuyun/gao/master/js.json"
]

# 稳定可用的标准苹果CMS资源站接口（作为兜底，确保 100% 稳定出片）
FALLBACK_CMS_APIS = [
    ("索尼资源", "https://suoniapi.com/api.php/provide/vod/from/snm3u8/"),
    ("非凡资源", "https://cj.ffzyapi.com/api.php/provide/vod/from/ffm3u8/"),
    ("量子资源", "https://cj.lziapi.com/api.php/provide/vod/from/lzm3u8/"),
    ("暴风资源", "https://bfzyapi.com/api.php/provide/vod/"),
    ("红牛资源", "https://www.hongniuzy2.com/api.php/provide/vod/from/hnm3u8/")
]

HEADERS = {
    "User-Agent": "okhttp/3.12.11",
    "Accept": "*/*"
}

def decode_tvbox_config(raw_text):
    """安全解码 TVBox 配置，遇到防爬中文页面自动跳过不崩溃"""
    text = raw_text.strip()
    if not text or "<html" in text.lower():
        return None

    # 1. 尝试直接解析明文 JSON（去除 // 注释）
    clean_text = re.sub(r'^\s*//.*$', '', text, flags=re.MULTILINE)
    try:
        return json.loads(clean_text)
    except json.JSONDecodeError:
        pass

    # 2. 提取 Base64 部分并严格过滤非 ASCII 字符
    b64_str = text.split('**', 1)[1].strip() if '**' in text else text
    if not b64_str.isascii():
        return None

    missing_padding = len(b64_str) % 4
    if missing_padding:
        b64_str += '=' * (4 - missing_padding)

    try:
        decoded_bytes = base64.b64decode(b64_str)
        decoded_str = decoded_bytes.decode('utf-8', errors='ignore')
        decoded_str = re.sub(r'^\s*//.*$', '', decoded_str, flags=re.MULTILINE)
        return json.loads(decoded_str)
    except Exception:
        return None

def fetch_cms_m3u8(api_url, site_name, max_pages=3):
    """从苹果CMS接口抓取最新影视的 M3U8 播放直链"""
    m3u_entries = []
    if 'at/xml' in api_url:
        api_url = api_url.replace('at/xml', 'at/json')

    for page in range(1, max_pages + 1):
        try:
            params = {"ac": "detail", "pg": page}
            resp = requests.get(api_url, params=params, headers=HEADERS, timeout=12)
            data = resp.json()

            for item in data.get("list", []):
                vod_name = item.get("vod_name", "未知影片").strip()
                type_name = item.get("type_name", "点播").strip()
                play_from = item.get("vod_play_from", "").split("$$$")
                play_url = item.get("vod_play_url", "").split("$$$")

                for idx, source_tag in enumerate(play_from):
                    if idx < len(play_url) and (".m3u8" in play_url[idx] or "m3u8" in source_tag.lower()):
                        episodes = play_url[idx].split("#")
                        for ep in episodes:
                            if "$" in ep:
                                ep_name, stream_url = ep.split("$", 1)
                                stream_url = stream_url.strip()
                                if stream_url.startswith("http") and ".m3u8" in stream_url:
                                    title = f"{vod_name} - {ep_name}" if len(episodes) > 1 else vod_name
                                    m3u_entries.append((f"{site_name}|{type_name}", title, stream_url))
                        break
        except Exception as e:
            print(f"[{site_name}] 第 {page} 页跳过: {e}")
            break
    return m3u_entries

def main():
    cms_targets = []
    seen_apis = set()

    # 1. 尝试从 TVBox 源提取站点
    for url in TVBOX_SOURCES:
        try:
            print(f"尝试拉取配置源: {url}")
            resp = requests.get(url, headers=HEADERS, timeout=12)
            config = decode_tvbox_config(resp.text)
            if not config:
                print(f"-> 源 {url} 返回非标准配置或受限，已自动跳过。")
                continue

            for site in config.get("sites", []):
                api = site.get("api", "")
                name = site.get("name", "未命名")
                if isinstance(api, str) and "api.php/provide/vod" in api and api not in seen_apis:
                    seen_apis.add(api)
                    cms_targets.append((name, api))
        except Exception as e:
            print(f"-> 请求失败 {url}: {e}")

    # 2. 加入高可用兜底接口
    for name, api in FALLBACK_CMS_APIS:
        if api not in seen_apis:
            seen_apis.add(api)
            cms_targets.append((name, api))

    print(f"共收集到 {len(cms_targets)} 个可用点播接口，开始采集 M3U8...")
    all_m3u_items = []
    for name, api in cms_targets:
        items = fetch_cms_m3u8(api, name, max_pages=3)
        print(f"  [{name}] 获取到 {len(items)} 条播放地址")
        all_m3u_items.extend(items)

    # 3. 写入标准 M3U8 文件
    output_file = "vod_playlist.m3u8"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for group, title, url in all_m3u_items:
            f.write(f'#EXTINF:-1 group-title="{group}",{title}\n')
            f.write(f"{url}\n")

    print(f"全部完成！共生成 {len(all_m3u_items)} 条点播 M3U8 链接。")

if __name__ == "__main__":
    main()

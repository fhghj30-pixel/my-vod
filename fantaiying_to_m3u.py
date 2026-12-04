import re
import json
import base64
import requests

# 多源配置池：包含饭太硬主站、GitHub 同步镜像源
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

# 分组排序优先级
CATEGORY_ORDER = ["电影", "电视剧", "动漫", "综艺", "短剧", "其他点播"]

def normalize_category(raw_type, vod_name="", episode_count=1):
    """将各资源站杂乱的子分类统一归并到标准大分组（电影/电视剧/动漫/综艺/短剧）"""
    text = f"{raw_type} {vod_name}"
    
    # 1. 短剧优先识别
    if any(k in text for k in ["短剧", "爽剧", "反转", "微剧", "都市脑洞"]):
        return "短剧"
    # 2. 动漫识别
    if any(k in text for k in ["动漫", "动画", "番剧", "日漫", "国漫", "欧美漫", "少儿", "里番"]):
        return "动漫"
    # 3. 综艺识别
    if any(k in text for k in ["综艺", "真人秀", "脱口秀", "晚会", "演唱会", "访谈"]):
        return "综艺"
    # 4. 电视剧识别（包含常见剧集关键词或存在多集）
    if any(k in raw_type for k in ["剧", "国产", "港剧", "台剧", "韩剧", "日剧", "美剧", "泰剧", "欧美", "海外", "连续"]):
        return "电视剧"
    # 5. 电影识别
    if any(k in raw_type for k in ["片", "电影", "影", "记录", "纪录", "伦理", "福利", "4K"]):
        return "电影"
    
    # 6. 兜底规则：多集默认归为电视剧，单集默认归为电影
    return "电视剧" if episode_count > 1 else "电影"

def decode_tvbox_config(raw_text):
    """安全解码 TVBox 配置，遇到防爬中文页面自动跳过不崩溃"""
    text = raw_text.strip()
    if not text or "<html" in text.lower():
        return None

    clean_text = re.sub(r'^\s*//.*$', '', text, flags=re.MULTILINE)
    try:
        return json.loads(clean_text)
    except json.JSONDecodeError:
        pass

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
    """从苹果CMS接口抓取最新影视的 M3U8 播放直链并归类"""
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
                type_name = item.get("type_name", "").strip()
                play_from = item.get("vod_play_from", "").split("$$$")
                play_url = item.get("vod_play_url", "").split("$$$")

                for idx, source_tag in enumerate(play_from):
                    if idx < len(play_url) and (".m3u8" in play_url[idx] or "m3u8" in source_tag.lower()):
                        episodes = [e for e in play_url[idx].split("#") if "$" in e]
                        category = normalize_category(type_name, vod_name, len(episodes))
                        
                        for ep in episodes:
                            ep_name, stream_url = ep.split("$", 1)
                            stream_url = stream_url.strip()
                            if stream_url.startswith("http") and ".m3u8" in stream_url:
                                # 标题格式：[站点] 影片名 - 集数
                                base_title = f"[{site_name}] {vod_name}"
                                title = f"{base_title} - {ep_name}" if len(episodes) > 1 else base_title
                                m3u_entries.append((category, title, stream_url))
                        break
        except Exception as e:
            print(f"[{site_name}] 第 {page} 页跳过: {e}")
            break
    return m3u_entries

def main():
    cms_targets = []
    seen_apis = set()

    for url in TVBOX_SOURCES:
        try:
            print(f"尝试拉取配置源: {url}")
            resp = requests.get(url, headers=HEADERS, timeout=12)
            config = decode_tvbox_config(resp.text)
            if not config:
                continue

            for site in config.get("sites", []):
                api = site.get("api", "")
                name = site.get("name", "未命名")
                if isinstance(api, str) and "api.php/provide/vod" in api and api not in seen_apis:
                    seen_apis.add(api)
                    cms_targets.append((name, api))
        except Exception as e:
            print(f"-> 请求失败 {url}: {e}")

    for name, api in FALLBACK_CMS_APIS:
        if api not in seen_apis:
            seen_apis.add(api)
            cms_targets.append((name, api))

    print(f"共收集到 {len(cms_targets)} 个可用点播接口，开始采集并按分类归并...")
    all_m3u_items = []
    seen_urls = set()

    for name, api in cms_targets:
        items = fetch_cms_m3u8(api, name, max_pages=3)
        for cat, title, url in items:
            if url not in seen_urls:
                seen_urls.add(url)
                all_m3u_items.append((cat, title, url))

    # 按 电影 -> 电视剧 -> 动漫 -> 综艺 -> 短剧 顺序排列
    all_m3u_items.sort(key=lambda x: CATEGORY_ORDER.index(x[0]) if x[0] in CATEGORY_ORDER else 99)

    output_file = "vod_playlist.m3u8"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for group, title, url in all_m3u_items:
            f.write(f'#EXTINF:-1 group-title="{group}",{title}\n')
            f.write(f"{url}\n")

    print(f"全部完成！共生成 {len(all_m3u_items)} 条去重后的分类 M3U8 链接。")

if __name__ == "__main__":
    main()

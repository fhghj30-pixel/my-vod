import re
import json
import base64
import requests

# 饭太硬官方主接口（也可替换为其他 TVBox 接口）
SOURCE_URL = "http://www.饭太硬.com/tv"

HEADERS = {
    "User-Agent": "okhttp/3.12.11",  # 模拟 TVBox 客户端 UA，防止被拦截
    "Accept": "*/*"
}

def decode_tvbox_config(raw_text):
    """解码 TVBox 加密/混淆的 JSON 配置"""
    text = raw_text.strip()
    
    # 1. 尝试直接解析明文（去除 // 注释）
    clean_text = re.sub(r'^\s*//.*$', '', text, flags=re.MULTILINE)
    try:
        return json.loads(clean_text)
    except json.JSONDecodeError:
        pass

    # 2. 处理常见 Base64 混淆（通常在 '**' 之后，或整段为 Base64）
    if '**' in text:
        b64_str = text.split('**', 1)[1].strip()
    else:
        b64_str = text

    # 补齐 Base64 等号并解码
    missing_padding = len(b64_str) % 4
    if missing_padding:
        b64_str += '=' * (4 - missing_padding)

    try:
        decoded_bytes = base64.b64decode(b64_str)
        decoded_str = decoded_bytes.decode('utf-8', errors='ignore')
        decoded_str = re.sub(r'^\s*//.*$', '', decoded_str, flags=re.MULTILINE)
        return json.loads(decoded_str)
    except Exception as e:
        raise ValueError(f"配置解密失败，可能接口已启用动态 AES 加密: {e}")

def fetch_cms_m3u8(api_url, site_name, max_pages=2):
    """从苹果CMS接口抓取最新影视的 M3U8 播放直链"""
    m3u_entries = []
    if 'at/xml' in api_url:
        api_url = api_url.replace('at/xml', 'at/json')
    
    for page in range(1, max_pages + 1):
        try:
            params = {"ac": "detail", "pg": page}
            resp = requests.get(api_url, params=params, headers=HEADERS, timeout=10)
            data = resp.json()
            
            for item in data.get("list", []):
                vod_name = item.get("vod_name", "未知影片").strip()
                type_name = item.get("type_name", "点播").strip()
                play_from = item.get("vod_play_from", "").split("$$$")
                play_url = item.get("vod_play_url", "").split("$$$")
                
                for idx, source_tag in enumerate(play_from):
                    if "m3u8" in source_tag.lower() and idx < len(play_url):
                        episodes = play_url[idx].split("#")
                        for ep in episodes:
                            if "$" in ep:
                                ep_name, stream_url = ep.split("$", 1)
                                if stream_url.startswith("http") and ".m3u8" in stream_url:
                                    title = f"{vod_name} - {ep_name}" if len(episodes) > 1 else vod_name
                                    m3u_entries.append((f"{site_name}|{type_name}", title, stream_url.strip()))
                        break
        except Exception as e:
            print(f"[{site_name}] 第 {page} 页抓取跳过: {e}")
            break
    return m3u_entries

def main():
    print("正在拉取饭太硬接口...")
    resp = requests.get(SOURCE_URL, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    
    config = decode_tvbox_config(resp.text)
    sites = config.get("sites", [])
    print(f"成功解析配置，共发现 {len(sites)} 个站点。")

    all_m3u_items = []
    
    for site in sites:
        api = site.get("api", "")
        name = site.get("name", "未命名")
        if isinstance(api, str) and "api.php/provide/vod" in api:
            print(f"正在从直链站点采集: {name} -> {api}")
            items = fetch_cms_m3u8(api, name, max_pages=2)
            all_m3u_items.extend(items)

    output_file = "vod_playlist.m3u8"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for group, title, url in all_m3u_items:
            f.write(f'#EXTINF:-1 group-title="{group}",{title}\n')
            f.write(f"{url}\n")

    print(f"转换完成！共生成 {len(all_m3u_items)} 条点播 M3U8 链接，已保存至 {output_file}")

if __name__ == "__main__":
    main()

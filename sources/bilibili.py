# 文件名: bilibili.py
SOURCE_NAME = "哔哩哔哩"
import requests
from urllib.parse import quote

def crawl(top):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Referer": "https://www.bilibili.com/"
    }
    
    items = []
    seen = set()
    
    # 1. 先尝试获取热搜词 (B站该接口固定最多返回 10 个)
    try:
        url_hot = "https://s.search.bilibili.com/main/hotword"
        resp = requests.get(url_hot, headers=headers, timeout=10)
        data = resp.json()
        for it in data.get("list", []):
            keyword = it.get("keyword", "")
            if not keyword or keyword in seen: continue
            seen.add(keyword)
            items.append({
                "source": SOURCE_NAME,
                "rank": len(items) + 1,
                "title": f"[热搜] {keyword}",
                "url": f"https://search.bilibili.com/all?keyword={quote(keyword)}",
                "hot": str(it.get("heat_score", ""))
            })
            if len(items) >= top: return items
    except Exception:
        pass
        
    # 2. 如果热搜不够 15 条（或接口失败），用“全站排行榜”补足
    if len(items) < top:
        try:
            url_rank = "https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all"
            resp = requests.get(url_rank, headers=headers, timeout=10)
            data = resp.json()
            if data.get("code") == 0:
                for it in data.get("data", {}).get("list", []):
                    title = it.get("title", "")
                    if not title or title in seen: continue
                    seen.add(title)
                    
                    bvid = it.get("bvid", "")
                    url = f"https://www.bilibili.com/video/{bvid}" if bvid else ""
                    view = it.get("stat", {}).get("view", "")
                    
                    items.append({
                        "source": SOURCE_NAME,
                        "rank": len(items) + 1,
                        "title": f"[热榜] {title}",
                        "url": url,
                        "hot": str(view)
                    })
                    if len(items) >= top: break
        except Exception:
            pass

    if not items:
        raise ValueError("B站数据获取失败")
        
    return items[:top]
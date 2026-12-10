# -*- coding: utf-8 -*-
"""数据层：配置读写、各平台抓取、DeepSeek 分析、报告渲染。
本模块不依赖任何界面代码，可单独在命令行或别的 GUI 里调用。

全网热点聚合与 AI 智能分析系统（HotspotAI）
Copyright (c) 2026 墨上烟雨. All rights reserved.
Licensed under the MIT License.
"""

__author__ = "墨上烟雨"
__version__ = "1.0.0"

APP_NAME = "全网热点聚合与 AI 智能分析系统"
APP_SHORT = "HotspotAI"
APP_AUTHOR = "墨上烟雨"
APP_VERSION = "1.0.0"
APP_YEAR = "2026"
APP_COPYRIGHT = "© 2026 墨上烟雨 · MIT License"
APP_DESC = ("把微博、百度、头条、抖音、澎湃、网易、央视、B 站等平台的公开热榜聚合到一起，"
            "交给 DeepSeek 按统一的类目与口径写成一份带证据链的分析报告。")
APP_DISCLAIMER = ("本工具仅抓取各平台公开热榜的标题与链接，不登录、不写入、不做任何互动；"
                  "报告由 AI 生成，事实、数字与观点请以原始报道为准。")

import os
import sys
import time
import json
import csv
import glob
import random
import re
import difflib
import tempfile
import threading
import importlib.util
import webbrowser
import ctypes
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from urllib.parse import quote

import requests
import markdown
from PySide6.QtCore import QThread, Signal

# ================= 基础路径配置 =================
BASE_DIR = (os.path.dirname(os.path.abspath(sys.executable))
            if getattr(sys, "frozen", False)
            else os.path.dirname(os.path.abspath(__file__)))

CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
SOURCES_DIR = os.path.join(BASE_DIR, "sources")
ICON_FILE = os.path.join(BASE_DIR, "app.ico")

def ensure_dir(path):
    """创建目录并返回是否可用。

    目录已存在返回 True；万一该路径已被误建成同名文件、或被安全软件占用，
    只返回 False 而不抛异常——不能因为一个插件目录有问题就让整个程序打不开。
    """
    try:
        if os.path.isdir(path):
            return True
        os.makedirs(path, exist_ok=True)
        return True
    except FileExistsError:
        return False
    except OSError:
        return False


ensure_dir(SOURCES_DIR)


# ================= 配置管理 =================
def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {}


def save_config(data):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"保存配置失败: {e}")


# ================= 内置核心抓取逻辑 =================
TIMEOUT = 12
RETRY = 2
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}
_local = threading.local()


def _get_session():
    """每个线程各自持有一个 Session，避免连接池被多线程共用"""
    sess = getattr(_local, "session", None)
    if sess is None:
        sess = requests.Session()
        sess.headers.update(HEADERS)
        _local.session = sess
    return sess


def request_json(url, **kwargs):
    for attempt in range(RETRY + 1):
        try:
            resp = _get_session().request("GET", url, timeout=TIMEOUT, **kwargs)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            if attempt == RETRY:
                raise e
            time.sleep(1)


def crawl_weibo(top):
    data = request_json("https://weibo.com/ajax/side/hotSearch", headers={"Referer": "https://weibo.com/"})
    items = []
    for i, it in enumerate(data["data"]["realtime"][:top], 1):
        word = it.get("word") or it.get("note") or ""
        if not word: continue
        url = f"https://s.weibo.com/weibo?q={quote('#' + word + '#')}&t=31&band_rank=1&Refer=top"
        items.append({"source": "微博热搜", "rank": i, "title": word, "url": url, "hot": str(it.get("num", ""))})
    return items


def crawl_baidu(top):
    headers = {"Referer": "https://top.baidu.com/board?tab=realtime",
               "Cookie": "BAIDUID=" + "".join(random.choices("0123456789ABCDEF", k=32)) + ":FG=1"}
    items, seen = [], set()
    try:
        data = request_json("https://top.baidu.com/api/board?platform=pc&tab=realtime", headers=headers)
        for card in data.get("data", {}).get("cards", []):
            for it in card.get("content", []):
                word = it.get("word") or it.get("query") or ""
                if not word or word in seen: continue
                seen.add(word)
                items.append({"source": "百度热搜", "rank": len(items) + 1, "title": word,
                              "url": it.get("url") or it.get("rawUrl", ""), "hot": str(it.get("hotScore", ""))})
                if len(items) >= top: return items
    except Exception:
        pass
    if not items: raise ValueError("百度热搜获取失败")
    return items


def crawl_toutiao(top):
    data = request_json("https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc",
                        headers={"Referer": "https://www.toutiao.com/"})
    return [{"source": "今日头条", "rank": i, "title": it.get("Title", ""), "url": it.get("Url", ""),
             "hot": str(it.get("HotValue", ""))} for i, it in enumerate(data.get("data", [])[:top], 1)]


def crawl_thepaper(top):
    data = request_json("https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar",
                        headers={"Referer": "https://www.thepaper.cn/"})
    return [{"source": "澎湃新闻", "rank": i, "title": it.get("name", ""),
             "url": f"https://www.thepaper.cn/newsDetail_forward_{it.get('contId', '')}",
             "hot": it.get("pubTimeLong", "")} for i, it in enumerate(data["data"]["hotNews"][:top], 1)]


def crawl_netease(top):
    data = request_json("https://m.163.com/fe/api/hot/news/flow", params={"size": top},
                        headers={"Referer": "https://m.163.com/"})
    return [{"source": "网易新闻", "rank": i, "title": it.get("title", ""),
             "url": f"https://3g.163.com/news/article/{it.get('docid', '')}.html", "hot": it.get("source", "")} for
            i, it in enumerate(data.get("data", {}).get("list", [])[:top], 1)]


def crawl_douyin(top):
    try:
        data = request_json("https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/",
                            headers={"Referer": "https://www.douyin.com/"})
        word_list = data.get("word_list", [])
        if word_list:
            items = []
            for i, it in enumerate(word_list[:top], 1):
                word = it.get("word", "")
                sid = it.get("sentence_id", "")
                url = f"https://www.douyin.com/hot/{sid}" if sid else f"https://www.douyin.com/search/{quote(word)}"
                items.append(
                    {"source": "抖音热搜", "rank": i, "title": word, "url": url, "hot": str(it.get("hot_value", ""))})
            return items
    except Exception:
        pass
    data = request_json("https://api.vvhan.com/api/hotlist/douyinHot")
    return [{"source": "抖音热搜", "rank": i, "title": it.get("title", ""), "url": it.get("url", ""),
             "hot": it.get("hot", "")} for i, it in enumerate(data.get("data", [])[:top], 1)]


def crawl_cctv(top):
    resp = _get_session().get("https://news.cctv.com/2019/07/gaiban/cmsdatainterface/page/news_1.jsonp",
                              params={"cb": "news"}, timeout=TIMEOUT)
    resp.encoding = 'utf-8'
    text = resp.text.strip()
    start, end = text.find("("), text.rfind(")")
    data = json.loads(text[start + 1:end])
    return [{"source": "央视新闻", "rank": i, "title": it.get("title", ""), "url": it.get("url", ""),
             "hot": it.get("focus_date", "")} for i, it in enumerate(data.get("data", {}).get("list", [])[:top], 1)]


INTERNAL_SOURCES = {
    "微博热搜": crawl_weibo,
    "百度热搜": crawl_baidu,
    "今日头条": crawl_toutiao,
    "澎湃新闻": crawl_thepaper,
    "网易新闻": crawl_netease,
    "抖音热搜": crawl_douyin,
    "央视新闻": crawl_cctv,
}

SOURCE_REGISTRY = INTERNAL_SOURCES.copy()


def load_external_sources():
    SOURCE_REGISTRY.clear()
    SOURCE_REGISTRY.update(INTERNAL_SOURCES)
    for filepath in glob.glob(os.path.join(SOURCES_DIR, "*.py")):
        module_name = os.path.basename(filepath)[:-3]
        if module_name.startswith("_"): continue
        try:
            spec = importlib.util.spec_from_file_location(module_name, filepath)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, 'crawl') and callable(mod.crawl):
                source_name = getattr(mod, 'SOURCE_NAME', module_name)
                SOURCE_REGISTRY[source_name] = mod.crawl
        except Exception as e:
            print(f"加载插件 {module_name} 失败: {e}")


load_external_sources()


# ================= 线程：爬虫任务 =================
class CrawlWorker(QThread):
    log_signal = Signal(str, str)
    data_signal = Signal(list)
    finished_signal = Signal(bool)

    # 同时并发的新闻源数量；每个源本身只发 1~2 个请求，不会把站点压垮
    MAX_WORKERS = 8

    def __init__(self, selected_sources, top_n):
        super().__init__()
        self.selected_sources = list(selected_sources)
        self.top_n = top_n
        self._is_running = True

    def stop(self):
        self._is_running = False

    def _fetch_one(self, name, func):
        if not self._is_running:
            return []
        return func(self.top_n)

    def run(self):
        tasks = []
        for name in self.selected_sources:
            func = SOURCE_REGISTRY.get(name)
            if func:
                tasks.append((name, func))

        if not tasks:
            self.log_signal.emit("没有可用的新闻源。", "warn")
            self.data_signal.emit([])
            self.finished_signal.emit(False)
            return

        workers = min(self.MAX_WORKERS, len(tasks))
        self.log_signal.emit(f"开始并发抓取 {len(tasks)} 个新闻源（{workers} 线程）...", "info")

        results = {}
        ok_count = 0
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="crawl") as pool:
            futures = {}
            for name, func in tasks:
                futures[pool.submit(self._fetch_one, name, func)] = name

            for fut in as_completed(futures):
                name = futures[fut]
                if not self._is_running:
                    continue
                try:
                    items = fut.result() or []
                    results[name] = items
                    ok_count += 1
                    self.log_signal.emit(f"{name} 抓取完成，获取 {len(items)} 条", "success")
                except Exception as e:
                    self.log_signal.emit(f"{name} 抓取失败: {e}", "error")

        # 按用户勾选的源顺序合并，结果顺序稳定
        all_items = []
        for name in self.selected_sources:
            all_items.extend(results.get(name, []))

        self.log_signal.emit(f"抓取结束！共获取 {len(all_items)} 条数据。", "success")
        self.data_signal.emit(all_items)
        self.finished_signal.emit(ok_count > 0)


# ================= 线程：DeepSeek AI 分析任务 =================
class AnalyzeWorker(QThread):
    log_signal = Signal(str, str)
    finished_signal = Signal(bool, str)
    cost_signal = Signal(float)

    # DeepSeek 官方计价（deepseek-flash 档，单位：元 / 百万 tokens）
    RATE = {
        "peak": {"hit": 0.04, "miss": 2.0, "out": 8.0},
        "off":  {"hit": 0.02, "miss": 1.0, "out": 4.0},
    }

    def __init__(self, items, api_key):
        super().__init__()
        self.items = items
        self.api_key = api_key

    @staticmethod
    def _is_peak(now=None):
        now = now or datetime.now()
        # 工作日 9:00-12:00、14:00-18:00 为高峰；法定节假日未单独判断
        return now.weekday() < 5 and (9 <= now.hour < 12 or 14 <= now.hour < 18)

    @classmethod
    def estimate_cost(cls, usage, now=None):
        peak = cls._is_peak(now)
        rate = cls.RATE["peak" if peak else "off"]
        hit = int(usage.get("prompt_cache_hit_tokens", 0) or 0)
        miss = int(usage.get("prompt_cache_miss_tokens", 0) or 0)
        prompt = int(usage.get("prompt_tokens", 0) or 0)
        if not hit and not miss:
            miss = prompt
        out = int(usage.get("completion_tokens", 0) or 0)
        cost = (hit * rate["hit"] + miss * rate["miss"] + out * rate["out"]) / 1_000_000
        return cost, peak, hit, miss, out

    @staticmethod
    def _norm_text(t):
        """归一化标题，用于和抓取结果做匹配"""
        return re.sub(r"[\s\u3000#【】\[\]（）()《》“”‘’·,，.。!！?？:：;；\-—_|/]", "", t or "")

    def build_link_map(self):
        """归一化标题 -> (原始链接, 平台)；没有 url 的条目不参与"""
        self.link_map = {}
        for it in self.items:
            key = self._norm_text(it.get("title"))
            url = (it.get("url") or "").strip()
            if key and url.startswith("http"):
                self.link_map.setdefault(key, (url, it.get("source", "")))

    @staticmethod
    def _same_source(hint, src):
        if not hint or not src:
            return False
        return hint in src or src in hint or hint[:2] == src[:2]

    def find_url(self, text, source_hint=""):
        """先精确匹配，再包含关系，最后按字符相似度兜底；平台前缀用于收窄候选"""
        key = self._norm_text(text)
        if not key:
            return ""

        pool = self.link_map
        if source_hint:
            narrow = {k: v for k, v in self.link_map.items() if self._same_source(source_hint, v[1])}
            pool = narrow or self.link_map

        hit = pool.get(key)
        if hit:
            return hit[0]

        best_url, best_score, best_len = "", 0.0, 0
        for t, (u, _src) in pool.items():
            if len(t) < 4:
                continue
            short, longer = (t, key) if len(t) <= len(key) else (key, t)
            if len(short) >= 6 and (longer.startswith(short) or longer.endswith(short)):
                score = 0.95
            elif len(short) >= 8 and (short in longer):
                score = 0.85
            else:
                score = difflib.SequenceMatcher(None, t, key).ratio()
            if score > best_score or (score == best_score and len(t) > best_len):
                best_url, best_score, best_len = u, score, len(t)

        return best_url if best_score >= 0.62 else ""

    def linkify_tables(self, html):
        """把表格第 2 列（相关热搜）里的「平台：标题」包装成超链接"""
        if not getattr(self, "link_map", None):
            return html

        def split_prefix(seg):
            """拆出平台前缀与标题：只认已知平台名，避免被标题内部的冒号带偏"""
            if not getattr(self, "source_names", None):
                self.source_names = sorted({v[1] for v in self.link_map.values() if v[1]},
                                           key=len, reverse=True)
            s = seg.strip()
            # 形如【今日头条】标题（推荐格式）
            m = re.match(r"^【([^】]{1,14})】[：: \u3000]*(.+)$", s)
            if m:
                return m.group(1).strip(), m.group(2).strip()
            # 形如 澎湃：标题（前缀必须能对上已知平台名，否则当作标题本身含冒号）
            m2 = re.match(r"^([^：:]{1,8})[：:](.+)$", s)
            if m2:
                head, tail = m2.group(1).strip(), m2.group(2).strip()
                if tail and any(self._same_source(head, n) for n in self.source_names):
                    return head, tail
            return "", s

        def fix_cell(m):
            cell_html = m.group(0)
            plain = re.sub(r"<[^>]+>", "", cell_html)
            out = []
            for seg in re.split(r"[；;]", plain):
                seg = seg.strip()
                if not seg:
                    continue
                hint, title = split_prefix(seg)
                url = (self.find_url(title, hint)
                       or self.find_url(title)
                       or self.find_url(seg, hint))
                if url:
                    out.append('<a href="{}" target="_blank" rel="noopener">{}</a>'.format(
                        url.replace('"', "%22"), seg))
                else:
                    out.append(seg)
            return "<td>" + "；".join(out) + "</td>" if out else cell_html

        def fix_row(m):
            row = m.group(0)
            cells = re.findall(r"<td[^>]*>.*?</td>", row, flags=re.S)
            if len(cells) < 2:
                return row
            fixed = fix_cell(re.match(r"<td[^>]*>.*?</td>", cells[1], flags=re.S))
            return row.replace(cells[1], fixed, 1)

        return re.sub(r"<tr>.*?</tr>", fix_row, html, flags=re.S)

    @staticmethod
    def usage_text(cost, peak, hit, miss, out):
        return ("本次用量：输入 {} tokens（缓存命中 {}）｜输出 {} tokens → 约 ¥{:.4f}（{}时段）"
                .format(hit + miss, hit, out, cost, "高峰" if peak else "空闲"))

    def run(self):
        self.log_signal.emit("正在将数据提交给 DeepSeek AI 进行聚合分析...", "info")

        raw_text = ""
        for it in self.items:
            raw_text += f"【{it['source']}】{it['title']}\n"

        # ===== 提示词：把“分类+摘要”升级为“带证据的分析” =====
        platform_count = len({it["source"] for it in self.items})

        system_prompt = (
            "你是一位资深新闻编辑兼舆情分析师，为中文读者撰写每日热点分析报告。\n"
            "输入是来自微博、百度、头条、抖音、澎湃、央视、网易、B站等平台的热搜标题，每行格式为【平台】标题。\n\n"
            "【输出结构】\n"
            "全部用 Markdown。不要用代码块包裹，不要开场白和结束语，不要出现“作为AI”“以下是”之类表述。\n"
            "报告直接从二级标题（##）开始，不写一级标题。每个类目只输出一张表格，最后输出趋势总结。\n\n"
            "【分类规则】\n"
            "1. 固定使用以下 9 个类目、顺序不变，没有实质内容的类目直接跳过：\n"
            "## 🏛️ 时政与治理　## 🌍 国际与外交　## 💰 财经与市场　## 🚀 科技与产业　## ⚖️ 社会与法治　## 🎬 文娱与消费　## ⚽ 体育　## 🌨️ 天气与生活　## 🎖️ 军事与国防\n"
            "2. 每条热搜只归入一个类目；跨类目重叠时，放进事实主体最贴近的那一类，同类目内不重复出现。\n"
            "3. 类目标题后标注条数，格式：## 🏛️ 时政与治理（6 条），数字为归入该类目的热搜条数。\n\n"
            "【聚合规则】\n"
            "1. 同一事件、同一人物、同一话题的多条热搜合并为一个“聚合主题”。\n"
            "2. 每个类目最多保留 8 个聚合主题，按重要性降序（重要性由涉及平台数、事件量级、公共影响决定）。\n"
            "3. 纯标题党、明星日常、无事件指向的碎片热搜直接舍弃，不要为凑数硬造主题。\n\n"
            "【表格格式】每个类目一张表，四列、顺序固定：\n"
            "| 聚合主题 | 相关热搜 | 核心事件 | 影响与判断 |\n"
            "| --- | --- | --- | --- |\n"
            "- 聚合主题：8-14 字名词短语，不加句号；\n"
            "- 相关热搜：必须原样复制输入中的“平台：标题”，一个字都不许改、不许缩写、不许补字，最多 6 条，用“；”分隔，超出省略；同一事件的重复标题只留信息量最大的一条；\n"
            "- 核心事件：只写事实，含主体、时间、地点、动作、结果，60-120 字。禁止出现“引发关注”“引发热议”“持续发酵”“折射出”“彰显”“成为焦点”“正能量”等空话；禁止把标题党的断言当作事实陈述；\n"
            "- 影响与判断：1-2 句，必须回答“影响谁、往哪个方向、大致什么时间窗口内可见”，并注明依据（如“据澎湃报道”）；证据不足时写“待核实：……”，不许编造。\n\n"
            "【数据纪律】\n"
            "1. 所有数字、人名、职务、机构名、时间必须来自输入文本，输入里没有的一律不写；\n"
            "2. 细节无法确认时用“（待核实）”标注，宁可留白也不补全；\n"
            "3. 涉及政策、人事、案件进展，只复述输入中已有的说法，不做延伸推断。\n\n"
            "【趋势总结】最后输出：\n"
            "## 今日趋势\n"
            "3-5 条无序列表，每条格式：**判断句** —— 依据（具体条数或平台）+ 观察窗口（几天/几周）。\n"
            "总字数 250-350 字，只写有数据或明确事实支撑的判断，不写“整体舆论场呈现多元共振”这类空泛结论。"
        )

        user_prompt = (
            f"数据时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
            f"共 {len(self.items)} 条热搜，来自 {platform_count} 个平台。\n\n"
            f"以下是各平台热搜【平台】标题：\n{raw_text}"
        )

        self.build_link_map()

        url = "https://api.deepseek.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.4,
            "max_tokens": 6000
        }

        try:
            self.log_signal.emit("等待 AI 生成分析结果（可能需要几十秒）...", "info")
            resp = requests.post(url, headers=headers, json=payload, timeout=120)
            resp.raise_for_status()
            result_data = resp.json()

            analysis_md = result_data["choices"][0]["message"]["content"]

            # 用量与费用：DeepSeek 在 usage 里返回 prompt/completion 及缓存命中数
            usage = result_data.get("usage") or {}
            cost, peak, hit, miss, out = self.estimate_cost(usage)
            self.log_signal.emit(self.usage_text(cost, peak, hit, miss, out), "detail")
            self.cost_signal.emit(cost)

            # 1. Markdown 转 HTML（表格 + 目录）
            md = markdown.Markdown(extensions=["toc", "tables", "fenced_code", "sane_lists"])
            html_content = md.convert(analysis_md)

            # 相关热搜列：能匹配到抓取结果的都变成可点击链接
            before = html_content.count("<a ")
            html_content = self.linkify_tables(html_content)
            linked = html_content.count("<a ") - before
            self.log_signal.emit(f"已为 {linked} 条热搜生成跳转链接", "detail")

            # markdown 的 toc 是带 div 外壳的片段，剥掉外壳再注入侧栏
            toc_inner = md.toc
            if toc_inner.startswith('<div class="toc">'):
                toc_inner = toc_inner[len('<div class="toc">'):]
                toc_inner = toc_inner.rsplit("</div>", 1)[0]

            day_label = datetime.now().strftime("%Y年%m月%d日")
            gen_time = datetime.now().strftime("%Y-%m-%d %H:%M")
            section_count = html_content.count("<h2")

            # 2. 页面骨架（CSS 与结构分开，便于替换占位符）
            HTML_CSS = """
:root{
  --bg:#f5f7fb;--card:#ffffff;--ink:#131923;--ink2:#3b4553;--sub:#6b7688;--line:#e6eaf2;
  --brand:#2f5fe0;--brand-d:#1b3fa8;--soft:#edf2ff;--radius:16px;
  --shadow:0 1px 2px rgba(16,24,40,.04),0 10px 30px -12px rgba(16,24,40,.14);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font-size:15px;line-height:1.75;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","HarmonyOS Sans SC","Microsoft YaHei",Arial,sans-serif;
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.layout{display:grid;grid-template-columns:266px minmax(0,1fr);align-items:start}
.sidebar{position:sticky;top:0;height:100vh;padding:26px 16px 18px;background:#fff;border-right:1px solid var(--line);
  display:flex;flex-direction:column;gap:6px;overflow:auto}
.brand{display:flex;align-items:center;gap:9px;font-weight:700;font-size:15px;letter-spacing:.4px;padding:0 8px}
.brand .dot{width:9px;height:9px;border-radius:50%;background:linear-gradient(135deg,var(--brand),#7aa2ff);
  box-shadow:0 0 0 4px var(--soft)}
.side-sub{padding:2px 8px 14px;font-size:12.5px;color:var(--sub);border-bottom:1px solid var(--line);margin-bottom:8px}
.toc{flex:1;overflow:auto}
.toc ul{list-style:none;margin:0;padding:0}
.toc ul ul{padding-left:10px;margin-top:2px}
.toc li{margin:1px 0}
.toc a{position:relative;display:block;padding:7px 10px;border-radius:9px;color:var(--ink2);text-decoration:none;
  font-size:13.5px;line-height:1.5;transition:background .18s,color .18s}
.toc a:hover{background:#f2f5fb;color:var(--ink)}
.toc a.active{background:var(--soft);color:var(--brand-d);font-weight:600}
.toc a.active::before{content:"";position:absolute;left:0;top:50%;transform:translateY(-50%);width:3px;height:16px;
  border-radius:3px;background:var(--brand)}
.side-foot{font-size:12px;color:#9aa3b2;padding:12px 8px 2px;border-top:1px solid var(--line)}
.main{position:relative;padding:26px 34px 90px;min-width:0}
.progress{position:sticky;top:0;height:3px;margin:-26px -34px 0;z-index:20}
.progress i{display:block;height:3px;width:0;background:linear-gradient(90deg,var(--brand),#7aa2ff);transition:width .1s linear}
.content{max-width:1000px;margin:0 auto}
.hero{position:relative;overflow:hidden;border-radius:20px;padding:36px 38px 30px;color:#fff;
  background:linear-gradient(135deg,#0f1b33 0%,#1d3fa0 55%,#2f5fe0 100%);
  box-shadow:0 24px 50px -26px rgba(29,63,160,.65)}
.hero::after{content:"";position:absolute;right:-60px;top:-80px;width:300px;height:300px;border-radius:50%;
  background:radial-gradient(circle,rgba(122,162,255,.55),transparent 65%)}
.hero::before{content:"";position:absolute;left:-40px;bottom:-120px;width:260px;height:260px;border-radius:50%;
  background:radial-gradient(circle,rgba(255,255,255,.14),transparent 60%)}
.hero-kicker{font-size:12px;letter-spacing:3px;color:rgba(255,255,255,.62);font-weight:600}
.hero h1{margin:10px 0 0;font-size:31px;line-height:1.3;letter-spacing:-.3px;font-weight:700}
.chips{display:flex;flex-wrap:wrap;gap:9px;margin-top:22px}
.chip{font-size:12.5px;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.12);
  border:1px solid rgba(255,255,255,.2);color:rgba(255,255,255,.92)}
.chip b{color:#fff;font-weight:700;margin-right:3px}
.body{margin-top:30px}
.body h2{position:relative;margin:46px 0 16px;padding-left:15px;font-size:21px;line-height:1.4;font-weight:700;
  letter-spacing:.2px;scroll-margin-top:24px}
.body h2::before{content:"";position:absolute;left:0;top:.26em;bottom:.2em;width:4px;border-radius:4px;
  background:linear-gradient(180deg,var(--brand),#7aa2ff)}
.body h2:first-child{margin-top:0}
.body h3{font-size:16px;margin:28px 0 10px;color:var(--ink2)}
.body h1{font-size:24px;margin:0 0 18px}
.body p{margin:0 0 16px;color:var(--ink2)}
.body ul,.body ol{margin:0 0 18px;padding-left:22px;color:var(--ink2)}
.body li{margin:7px 0}
.body li::marker{color:var(--brand)}
.body strong{color:var(--ink);font-weight:700}
.body blockquote{margin:0 0 18px;padding:14px 18px;background:#fff;border-left:4px solid var(--brand);
  border-radius:0 10px 10px 0;color:var(--ink2);box-shadow:var(--shadow)}
.body a{color:var(--brand);text-decoration:none;border-bottom:1px solid rgba(47,95,224,.28)}
tbody a{color:#2f5fe0;text-decoration:none;border-bottom:1px dashed rgba(47,95,224,.4)}
tbody a:hover{color:#1b3fa8;border-bottom-style:solid}
.body hr{border:0;height:1px;background:var(--line);margin:34px 0}
.body code{background:#eef1f7;padding:1px 6px;border-radius:6px;font-size:13px}
.table-wrap{margin:0 0 30px;background:var(--card);border:1px solid var(--line);border-radius:var(--radius);
  box-shadow:var(--shadow);overflow:hidden}
table{width:100%;border-collapse:collapse;font-size:14px}
thead th{background:#f7f9fd;color:var(--sub);font-weight:600;font-size:12.5px;letter-spacing:.6px;text-align:left;
  padding:13px 18px;border-bottom:1px solid var(--line);white-space:nowrap}
tbody td{padding:15px 18px;border-bottom:1px solid #f1f4f9;vertical-align:top;line-height:1.72;color:var(--ink2)}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:#fafbff}
tbody td:first-child{font-weight:700;color:var(--ink);font-size:14.5px}
tbody td:nth-child(2){color:var(--sub);font-size:12.8px}
.table-wrap.cols-4 th:nth-child(1),.table-wrap.cols-4 td:nth-child(1){width:15%}
.table-wrap.cols-4 th:nth-child(2),.table-wrap.cols-4 td:nth-child(2){width:32%}
.table-wrap.cols-4 th:nth-child(3),.table-wrap.cols-4 td:nth-child(3){width:30%}
.table-wrap.cols-4 th:nth-child(4),.table-wrap.cols-4 td:nth-child(4){width:23%;background:#fcfdff;border-left:1px solid #f1f4f9}
.table-wrap.cols-3 th:nth-child(1),.table-wrap.cols-3 td:nth-child(1){width:17%}
.table-wrap.cols-3 th:nth-child(2),.table-wrap.cols-3 td:nth-child(2){width:38%}
.table-wrap.cols-3 th:nth-child(3),.table-wrap.cols-3 td:nth-child(3){width:45%}
.foot{margin-top:44px;padding-top:18px;border-top:1px solid var(--line);text-align:center;color:#9aa3b2;font-size:12.5px;line-height:1.9}
.copyright{color:#b6bdc9;font-size:11.5px}
.to-top{position:fixed;right:26px;bottom:26px;width:42px;height:42px;border-radius:50%;border:1px solid var(--line);
  background:#fff;color:var(--ink2);font-size:17px;cursor:pointer;box-shadow:var(--shadow);opacity:0;
  pointer-events:none;transition:.25s;z-index:30}
.to-top.show{opacity:1;pointer-events:auto}
@media (max-width:1100px){
  .layout{grid-template-columns:1fr}.sidebar{display:none}.main{padding:18px 16px 80px}
  .progress{margin:-18px -16px 0}.hero{padding:26px 22px;border-radius:16px}.hero h1{font-size:24px}
  .content{max-width:none}.body h2{font-size:19px;margin-top:36px}tbody td{padding:12px 13px;font-size:13.5px}
  thead th{padding:10px 13px}
}
@media print{
  .sidebar,.to-top,.progress{display:none}.layout{display:block}
  body{background:#fff}.hero{background:#fff;color:#000;border:1px solid #ddd;box-shadow:none}
  .chip{background:#f5f5f5;color:#333;border-color:#ddd}.table-wrap{box-shadow:none;break-inside:avoid}
}
"""

            HTML_SHELL = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>全网热点分析报告 · %%DAY%%</title>
<style>%%CSS%%</style>
</head>
<body>
<div class="layout">
  <aside class="sidebar">
    <div class="brand"><span class="dot"></span><span>热点日报</span></div>
    <div class="side-sub">%%DAY%% · 共 %%ITEMS%% 条</div>
    <nav class="toc">%%TOC%%</nav>
    <div class="side-foot">DeepSeek 聚合 · 仅供内部参考</div>
  </aside>
  <div class="main">
    <div class="progress"><i id="bar"></i></div>
    <div class="content">
      <header class="hero">
        <div class="hero-kicker">DAILY BRIEFING</div>
        <h1>全网热点 AI 聚合分析报告</h1>
        <div class="chips">
          <span class="chip"><b>%%ITEMS%%</b>条热搜</span>
          <span class="chip"><b>%%PLATFORMS%%</b>个平台</span>
          <span class="chip"><b>%%SECTIONS%%</b>个板块</span>
          <span class="chip">生成于 %%TIME%%</span>
        </div>
      </header>
      <article class="body">
%%CONTENT%%
      </article>
      <footer class="foot">
        由 AI 智能聚合生成 · 具体事实以原始报道为准<br>
        <span class="copyright">Copyright © 2026 墨上烟雨 · 全网热点聚合与 AI 智能分析系统 v%%VERSION%% · MIT License</span>
      </footer>
    </div>
  </div>
</div>
<button id="toTop" class="to-top" title="回到顶部">↑</button>
<script>
(function(){
  document.querySelectorAll('table').forEach(function(t){
    if(t.parentElement && t.parentElement.classList.contains('table-wrap')) return;
    var w=document.createElement('div');w.className='table-wrap';
    var cols=t.rows.length?t.rows[0].cells.length:4;
    w.classList.add('cols-'+cols);
    t.parentNode.insertBefore(w,t);w.appendChild(t);
  });
  var links=[].slice.call(document.querySelectorAll('.toc a'));
  var heads=[].slice.call(document.querySelectorAll('.body h2'));
  function setActive(id){
    links.forEach(function(a){a.classList.toggle('active',a.getAttribute('href')==='#'+id);});
  }
  if('IntersectionObserver' in window){
    var io=new IntersectionObserver(function(es){
      es.forEach(function(e){if(e.isIntersecting&&e.target.id)setActive(e.target.id);});
    },{rootMargin:'-90px 0px -70% 0px',threshold:0});
    heads.forEach(function(h){if(h.id)io.observe(h);});
  }
  links.forEach(function(a){
    a.addEventListener('click',function(e){
      var id=this.getAttribute('href').slice(1);var el=document.getElementById(id);
      if(el){e.preventDefault();el.scrollIntoView({behavior:'smooth',block:'start'});setActive(id);}
    });
  });
  var bar=document.getElementById('bar'),top=document.getElementById('toTop');
  function onScroll(){
    var st=window.scrollY||document.documentElement.scrollTop;
    var h=document.documentElement.scrollHeight-window.innerHeight;
    bar.style.width=(h>0?Math.min(100,st/h*100):0)+'%';
    top.classList.toggle('show',st>400);
  }
  window.addEventListener('scroll',onScroll,{passive:true});onScroll();
  top.addEventListener('click',function(){window.scrollTo({top:0,behavior:'smooth'});});
})();
</script>
</body>
</html>"""

            html_template = (
                HTML_SHELL
                .replace("%%CSS%%", HTML_CSS)
                .replace("%%DAY%%", day_label)
                .replace("%%ITEMS%%", str(len(self.items)))
                .replace("%%PLATFORMS%%", str(platform_count))
                .replace("%%SECTIONS%%", str(section_count))
                .replace("%%TIME%%", gen_time)
                .replace("%%VERSION%%", APP_VERSION)
                .replace("%%TOC%%", toc_inner)
                .replace("%%CONTENT%%", html_content)
            )

            # 3. 保存为 HTML
            report_dir = os.path.join(BASE_DIR, "hotspots")
            if not ensure_dir(report_dir):
                raise RuntimeError(f"报告目录不可用：{report_dir}")
            filename = os.path.join(report_dir, "AI分析_{}.html".format(datetime.now().strftime('%Y%m%d_%H%M%S')))

            with open(filename, "w", encoding="utf-8") as f:
                f.write(html_template)

            self.log_signal.emit(f"AI 分析完成！结果已保存至：{filename}", "success")
            self.finished_signal.emit(True, filename)

        except Exception as e:
            self.log_signal.emit(f"AI 分析失败: {str(e)}", "error")
            if 'resp' in locals():
                self.log_signal.emit(f"API 返回错误: {resp.text}", "error")
            self.finished_signal.emit(False, "")

"""
ETF 換股雷達
-------------------------------------------------
  1. 成分股定期審核公告（事前，有生效日）
     ← 臺灣指數公司新聞稿 API（00919、00927、00713、00900、00940…這類指數）
       每個指數附一份「技術通知」PDF，寫著納入、刪除哪些股票、生效日、過渡期
     ← 同一個 API 也轉貼證交所與富時合編指數的審核結果（0050、006208、0051、0056…）
  2. ETF 每日全部持股（事後，看 ETF 實際買賣了什麼）
     ← MoneyDJ「個別 ETF 全部持股」，每天比對前後兩天的持股股數
       可以抓到 MSCI 指數 ETF（例如 00878）與主動式 ETF 的換股

公告解析結果與持股快照存在 state/，每天累積。
"""

import html as htmlmod
import io
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

TIP_API = "https://backend.taiwanindex.com.tw/api"
TIP_PAGE = "https://taiwanindex.com.tw/news"
MDJ = "https://www.moneydj.com/ETF/X/Basic/Basic0007B.xdjhtm?etfid={}.TW"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"

# 一般股票型 ETF（不含槓桿 L、反向 R、債券 B、期貨 U、平衡 T…；主動式 A 要抓）
ETF_RE = re.compile(r"^00\d{2,4}A?$")

# 證交所與富時合編指數 → 追蹤的 ETF（指數名稱寫在公告內文裡）
INDEX_ETF = {
    "臺灣50指數": ["0050", "006208"],
    "臺灣中型100指數": ["0051"],
    "臺灣資訊科技指數": ["0052"],
    "臺灣高股息指數": ["0056"],
    "臺灣公司治理100指數": ["00692"],
}


def _get(url: str, headers=None, timeout: int = 30, retries: int = 2) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9", **(headers or {})})
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:
            if attempt == retries:
                raise
            time.sleep(3 * attempt)


def _tip_json(path: str):
    return json.loads(_get(TIP_API + path, {"Accept": "application/json", "TI-Language": "zh"}))


def _text(s: str) -> str:
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _iso(y, m, d) -> str:
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"


def _eff_date(t: str) -> str:
    """'…(亦即自2026年12月17日(星期四)起生效)' → '2026-12-17'"""
    m = re.search(r"亦即自\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", t) \
        or re.search(r"自\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日[^。]{0,12}起生效", t)
    return _iso(*m.groups()) if m else ""


def _trans_days(t: str) -> int:
    m = re.search(r"設有\s*(\d+)\s*個交易日", t) or re.search(r"連續\s*([一二三四五六七八九十\d]+)\s*個交易日為指數定期審核過渡期", t)
    if not m:
        return 0
    v = m.group(1)
    zh = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    return int(v) if v.isdigit() else zh.get(v, 0)


# ------------------------------------------------------------
# 1. 審核公告
# ------------------------------------------------------------
def _codes_pdf(section: str, valid: set) -> list:
    # 技術通知的寫法：「2344 華邦電、3661 世芯-KY」（只取台灣掛牌的股票）
    for cut in ("韓國", "日本", "美國", "香港"):
        i = section.find(cut)
        if i > 0:
            section = section[:i]
    out = []
    for c in re.findall(r"(?<![\d.])(\d{4,6}[A-Z]?)\s?(?=[^\d\s年月日、，,)）%.])", section):
        if c in valid and c not in out:
            out.append(c)
    return out


def parse_tip_pdf(text: str, valid: set) -> dict:
    t = re.sub(r"(\d)[ \t]*\n[ \t]*(\d)", r"\1\2", text)   # PDF 換行會把代號切成兩段
    m_add = re.search(r"成分股納入\s*[（(]", t)
    m_del = re.search(r"成分股刪除\s*[（(]", t)
    if not m_add or not m_del:
        raise ValueError("找不到納入 / 刪除段落")
    end = len(t)
    for kw in ("*註", "＊註", "註：", "如欲"):
        j = t.find(kw, m_del.end())
        if j > 0:
            end = min(end, j)
    return {"eff": _eff_date(t), "trans": _trans_days(t),
            "add": _codes_pdf(t[m_add.end():m_del.start()], valid),
            "del": _codes_pdf(t[m_del.end():end], valid)}


def parse_text_notice(desc: str, valid: set) -> list:
    """證交所與富時合編指數：結果直接寫在新聞稿內文，代號在括號裡，例如「台塑(1301)」"""
    cells = [_text(c) for c in re.split(r"<[^>]+>", desc)]
    cells = [c for c in cells if c]
    items, cur, mode = [], None, None
    for c in cells:
        if re.fullmatch(r"[^\s，。：:、]{2,18}指數", c):
            cur = {"index": c, "product": "", "etfs": list(INDEX_ETF.get(c, [])), "add": [], "del": []}
            items.append(cur)
            mode = None
            continue
        if "成分股納入" in c:
            mode = "add"
        elif "成分股刪除" in c:
            mode = "del"
        elif "候補" in c:
            mode = None
        if cur is not None and mode:
            for code in re.findall(r"[(（](\d{4,6}[A-Z]?)[)）]", c):
                if code in valid and code not in cur[mode]:
                    cur[mode].append(code)
    return items


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)


def parse_tip_news(item: dict, valid: set, pause: float = 0.4) -> dict:
    desc = item.get("description") or ""
    pub = (item.get("publish_time") or "")[:10].replace("/", "-")
    eff = _eff_date(_text(desc))
    out = {"id": item["id"], "pub": pub, "title": (item.get("title") or "").strip(), "eff": eff,
           "url": f"{TIP_PAGE}/{item['id']}", "items": []}
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", desc, re.S)
    pdf_rows = [r for r in rows if "downloadFile" in r]
    if pdf_rows:
        for r in pdf_rows:
            cells = [_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            link = re.search(r'href="([^"]*downloadFile[^"]*)"', r).group(1)
            if len(cells) < 3:
                continue
            etfs = [c for c in re.findall(r"(?<![\dA-Z])(\d{4,6}[A-Z]?)(?![\d])", cells[2])]
            res = parse_tip_pdf(_pdf_text(_get(link, {"TI-Language": "zh"})), valid)
            time.sleep(pause)
            out["items"].append({"index": cells[0], "product": cells[1], "etfs": etfs, "pdf": link,
                                 "eff": res["eff"] or eff, "trans": res["trans"], "add": res["add"], "del": res["del"]})
    else:
        trans = _trans_days(_text(desc))
        for it in parse_text_notice(desc, valid):
            it.update({"eff": eff, "trans": trans if "高股息" in it["index"] else 0, "pdf": ""})
            out["items"].append(it)
    return out


def fetch_notices(state_dir: Path, valid: set, days: int = 75) -> list:
    path = state_dir / "etf_notices.json"
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    since = (date.today() - timedelta(days=days)).isoformat()
    try:
        lst = _tip_json("/media_event/news?page=1&per_page=30").get("data") or []
    except Exception as e:
        print(f"  臺灣指數公司公告取得失敗：{e}")
        lst = []
    new = fail = 0
    t0 = time.time()
    for item in lst:
        if time.time() - t0 > 180:   # 第一次要補抓很多 PDF，剩下的下次再補
            break
        pub = (item.get("publish_time") or "")[:10].replace("/", "-")
        if "審核" not in (item.get("title") or "") or pub < since or str(item["id"]) in cache:
            continue
        try:
            full = _tip_json(f"/media_event/news/{item['id']}")
            parsed = parse_tip_news(full, valid)
            if parsed["items"]:
                cache[str(item["id"])] = parsed
                new += 1
        except Exception as e:
            fail += 1
            print(f"  公告 {item.get('id')} 解析失敗：{e}")
    keep_since = (date.today() - timedelta(days=150)).isoformat()
    cache = {k: v for k, v in cache.items() if v.get("pub", "") >= keep_since}
    path.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"  ETF 審核公告：{time.time() - t0:.0f} 秒、新解析 {new} 則、失敗 {fail} 則、累積 {len(cache)} 則")
    return sorted(cache.values(), key=lambda n: (n["pub"], n["id"]), reverse=True)


# ------------------------------------------------------------
# 2. ETF 每日全部持股 → 比對前後兩天
# ------------------------------------------------------------
def parse_holdings(page: str):
    txt = _text(re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S))
    i = txt.find("全部持股")
    m = re.search(r"資料日期[：:]\s*(\d{4})/(\d{1,2})/(\d{1,2})", txt[max(0, i):] if i >= 0 else txt)
    if not m:
        return None, {}
    h = {}
    for code, _, sh in re.findall(r"\((\d{4,6}[A-Z]?)\.(?:TW|TWO)\)\s*([\d.]+)\s+([\d,]+)", txt):
        h[code] = h.get(code, 0) + int(sh.replace(",", ""))
    return _iso(*m.groups()), h


def fetch_holdings(state_dir: Path, etf_codes: list, workers: int = 6, budget: float = 240) -> tuple:
    path, mpath = state_dir / "etf_hold.json", state_dir / "etf_moves.json"
    try:
        st = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    try:
        moves = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception:
        moves = []
    today = date.today().isoformat()
    recheck = (date.today() - timedelta(days=30)).isoformat()
    # 之前確認過「不是台股 ETF」（例如美股、日股 ETF）的，30 天內不再抓
    todo = [c for c in etf_codes if not (st.get(c, {}).get("tw") is False and st[c].get("chk", "") >= recheck)]
    # 時間有限：最久沒抓到的先抓，沒抓完的下次再抓
    todo.sort(key=lambda c: st.get(c, {}).get("t", ""))
    deadline = time.time() + budget

    def one(code):
        if time.time() > deadline:
            return code, (None, None)
        try:
            return code, parse_holdings(_get(MDJ.format(code), timeout=12, retries=1).decode("utf-8", "ignore"))
        except Exception:
            return code, (None, None)

    ok = new_snap = 0
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(one, todo))
    for code, (d, h) in results:
        if h is None:
            continue
        if not h:
            st[code] = {"tw": False, "chk": today}
            continue
        ok += 1
        cur = st.get(code) or {}
        if not cur.get("h") or cur.get("tw") is False:
            st[code] = {"d": d, "h": h, "t": today}
            continue
        if d <= cur.get("d", ""):
            cur["t"] = today
            continue
        prev = cur["h"]
        if len(h) < 0.5 * len(prev):   # 資料不完整（網站暫時異常），這次不更新
            continue
        new_snap += 1
        ratios = sorted(h[c] / prev[c] for c in h if prev.get(c))
        med = ratios[len(ratios) // 2] if ratios else 1.0   # 申購買回造成的「全部一起變多 / 變少」
        for c in set(prev) | set(h):
            a, b = prev.get(c, 0), h.get(c, 0)
            extra = b - a * med                              # 扣掉申購買回之後，真正的加減碼
            kind = "add" if a == 0 else "del" if b == 0 else None
            if not kind and abs(extra) >= max(100_000, 0.25 * a * med):
                kind = "inc" if extra > 0 else "dec"
            if kind:
                moves.append({"d": d, "pd": cur["d"], "etf": code, "c": c, "k": kind, "lots": round(extra / 1000)})
        st[code] = {"d": d, "h": h, "pd": cur["d"], "t": today}
    since = (date.today() - timedelta(days=40)).isoformat()
    moves = [m for m in moves if m["d"] >= since]
    path.write_text(json.dumps(st, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    mpath.write_text(json.dumps(moves, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n_tw = sum(1 for v in st.values() if v.get("h"))
    print(f"  ETF 持股：{time.time() - deadline + budget:.0f} 秒、要抓 {len(todo)} 檔、成功 {ok} 檔、台股 ETF {n_tw} 檔、新快照 {new_snap} 檔、近期異動 {len(moves)} 筆")
    return st, moves


# ------------------------------------------------------------
# 3. 整理給網頁用
# ------------------------------------------------------------
def _wd_add(d: date, n: int) -> date:
    """往後（n>0）或往前（n<0）數 n 個平日（不含國定假日，僅估算）"""
    step = 1 if n >= 0 else -1
    while n:
        d += timedelta(days=step)
        if d.weekday() < 5:
            n -= step
    return d


def trade_window(pub: str, eff: str, trans: int):
    """ETF 實際調整持股的日子：生效日前一個交易日收盤；若公告當天已收盤，就是生效日當天"""
    if not eff:
        return "", ""
    e = date.fromisoformat(eff)
    before = _wd_add(e, -1)
    start = before if pub and before.isoformat() > pub else e
    end = _wd_add(start, max(0, trans - 1)) if trans else start
    return start.isoformat(), end.isoformat()


def build(state_dir: Path, valid: set, names: dict, today: str):
    etf_codes = [c for c in sorted(valid) if ETF_RE.match(c)]
    print("取得 ETF 換股公告與持股…")
    try:
        notices = fetch_notices(state_dir, valid)
    except Exception as e:
        print(f"  ETF 公告失敗：{e}")
        notices = []
    try:
        hold, moves = fetch_holdings(state_dir, etf_codes)
    except Exception as e:
        print(f"  ETF 持股失敗：{e}")
        hold, moves = {}, []

    nm = lambda c: names.get(c) or c
    recent5 = (date.fromisoformat(today) - timedelta(days=5)).isoformat()
    show_since = (date.fromisoformat(today) - timedelta(days=45)).isoformat()
    per_stock, per_etf, site_notices = {}, {}, []
    for n in notices:
        if n["pub"] < show_since:
            continue
        sn = {"id": n["id"], "pub": n["pub"], "title": n["title"], "url": n["url"], "items": []}
        for it in n["items"]:
            t0, t1 = trade_window(n["pub"], it.get("eff") or n.get("eff"), it.get("trans", 0))
            st = "up" if t0 and today < t0 else "now" if t0 and today <= t1 else "done"
            etfs = [[c, nm(c)] for c in it["etfs"] if c in valid] or ([["", it["product"]]] if it.get("product") else [])
            row = {"index": it["index"], "product": it.get("product", ""), "etfs": etfs, "eff": it.get("eff") or n.get("eff"),
                   "trade": t0, "trade_end": t1, "trans": it.get("trans", 0), "st": st, "pdf": it.get("pdf", ""),
                   "add": [[c, nm(c)] for c in it["add"]], "del": [[c, nm(c)] for c in it["del"]]}
            sn["items"].append(row)
            hot = st in ("up", "now") or (t1 and t1 >= recent5)
            for kind in ("add", "del"):
                for c in it[kind]:
                    ps = per_stock.setdefault(c, {"ev": [], "mv": [], "in": 0, "out": 0, "net": 0})
                    ps["ev"].append({"k": kind, "etfs": etfs, "index": it["index"], "pub": n["pub"], "eff": row["eff"],
                                     "trade": t0, "trade_end": t1, "trans": row["trans"], "st": st, "url": n["url"]})
                    if hot:
                        ps["in" if kind == "add" else "out"] += max(1, len(etfs))
            for c, _ in etfs:
                if c:
                    per_etf.setdefault(c, {"ev": [], "mv": []})["ev"].append(
                        {"pub": n["pub"], "eff": row["eff"], "trade": t0, "trade_end": t1, "trans": row["trans"], "st": st,
                         "index": it["index"], "add": row["add"], "del": row["del"], "url": n["url"]})
        if sn["items"]:
            site_notices.append(sn)

    mv_since = (date.fromisoformat(today) - timedelta(days=10)).isoformat()
    site_moves = []
    for m in moves:
        if m["d"] < mv_since or m["c"] not in valid:
            continue
        row = {"d": m["d"], "etf": m["etf"], "en": nm(m["etf"]), "c": m["c"], "n": nm(m["c"]), "k": m["k"], "lots": m["lots"]}
        site_moves.append(row)
        ps = per_stock.setdefault(m["c"], {"ev": [], "mv": [], "in": 0, "out": 0, "net": 0})
        ps["mv"].append(row)
        if m["d"] >= recent5:
            ps["net"] += m["lots"]
        per_etf.setdefault(m["etf"], {"ev": [], "mv": []})["mv"].append(row)
    site_moves.sort(key=lambda r: (r["d"], abs(r["lots"])), reverse=True)
    for v in per_stock.values():
        v["ev"].sort(key=lambda e: e["pub"], reverse=True)
        v["mv"].sort(key=lambda r: r["d"], reverse=True)
    for v in per_etf.values():
        v["mv"].sort(key=lambda r: (r["d"], abs(r["lots"])), reverse=True)
        v["mv"] = v["mv"][:60]

    tracked = sorted(c for c, v in hold.items() if v.get("h"))
    site = {"today": today, "notices": site_notices, "moves": site_moves[:400],
            "tracked": [[c, nm(c), hold[c].get("d", "")] for c in tracked]}
    n_up = sum(1 for n in site_notices for it in n["items"] if it["st"] in ("up", "now"))
    summary = f"ETF 公告 {len(site_notices)} 則（即將 / 正在調整 {n_up} 檔指數）、追蹤 ETF 持股 {len(tracked)} 檔、近 10 日持股異動 {len(site_moves)} 筆"
    return site, per_stock, per_etf, summary

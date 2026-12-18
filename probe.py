import urllib.request, re, json
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
     "Accept-Language": "zh-TW,zh;q=0.9"}


def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30)
        b = r.read()
        try:
            t = b.decode("utf-8")
        except Exception:
            t = b.decode("big5", "ignore")
        print("=====", u, r.status, len(b), r.headers.get("content-type"))
        return t
    except Exception as e:
        print("=====", u, "ERR", e)
        return ""


def show(t, n=2500):
    print(re.sub(r"\s+", " ", t[:n]))


t = get("https://taiwanindex.com.tw/news")
show(t, 3000)
for m in sorted(set(re.findall(r'(?:src|href)="([^"]+)"', t)))[:120]:
    print("  L", m)
for u in ["https://taiwanindex.com.tw/api/news", "https://taiwanindex.com.tw/news/list"]:
    show(get(u), 800)

t = get("https://www.moneydj.com/ETF/X/Basic/Basic0007a.xdjhtm?etfid=00927.TW")
i = t.find("華邦")
print("idx", i)
show(t[max(0, i - 1500):i + 1500] if i > 0 else t, 3000)

for u in ["https://www.twse.com.tw/zh/ETFortune/etfInfo/00927",
          "https://www.twse.com.tw/rwd/zh/ETFortune/etfInfo?stockNo=00927&response=json"]:
    show(get(u), 1500)

t = get("https://openapi.twse.com.tw/v1/opendata/t187ap04_L")
try:
    j = json.loads(t)
    e = [r for r in j if str(r.get("公司代號", "")).startswith("00")]
    print("etf news", len(e))
    print(json.dumps(e[:6], ensure_ascii=False)[:4000])
except Exception as ex:
    print(ex)

t = get("https://news.google.com/rss/search?q=%E6%8C%87%E6%95%B8%20%E5%AE%9A%E6%9C%9F%E5%AF%A9%E6%A0%B8%20%E6%88%90%E5%88%86%E8%82%A1%20when:14d&hl=zh-TW&gl=TW&ceid=TW:zh-Hant")
for it in re.findall(r"<item>(.*?)</item>", t, re.S)[:15]:
    print(" N", re.search(r"<title>(.*?)</title>", it).group(1), re.search(r"<pubDate>(.*?)</pubDate>", it).group(1))
    d = re.search(r"<description>(.*?)</description>", it, re.S)
    print("   D", d.group(1)[:300] if d else "")

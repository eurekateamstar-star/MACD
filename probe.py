import urllib.request, re, json
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
     "Accept-Language": "zh-TW,zh;q=0.9"}


def get(u, hdr=None):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={**H, **(hdr or {})}), timeout=30)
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


def strip(t):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))


t = get("https://taiwanindex.com.tw/news")
print("news hrefs", sorted(set(re.findall(r'href="(/news/[^"]+)"', t)))[:40])
i = t.find("__NUXT__")
print("NUXT at", i)
show(t[i:i + 6000] if i > 0 else "", 6000)
txt = strip(t)
i = txt.find("審核")
show(txt[max(0, i - 2000):i + 3000], 5000)
links = sorted(set(re.findall(r'href="(/news/[^"]+)"', t)))
for l in links[:2]:
    d = get("https://taiwanindex.com.tw" + l)
    print("  pdf/links:", sorted(set(re.findall(r'(?:href|src)="([^"]+\.(?:pdf|xlsx?|csv|zip)[^"]*)"', d)))[:20])
    show(strip(d)[:4000], 4000)
    j = d.find("__NUXT__")
    show(d[j:j + 3000] if j > 0 else "", 3000)

t = get("https://www.moneydj.com/ETF/X/Basic/Basic0007a.xdjhtm?etfid=00927.TW")
txt = strip(t)
i = txt.find("持股")
show(txt[max(0, i - 200):i + 3000], 3200)
t = get("https://www.moneydj.com/ETF/X/Basic/Basic0007B.xdjhtm?etfid=00927.TW")
txt = strip(t)
i = txt.find("個股名稱")
show(txt[max(0, i - 300):i + 4000], 4300)

t = get("https://www.twse.com.tw/zh/ETFortune/etfInfo/00927")
print("scripts", re.findall(r'src="([^"]+\.js[^"]*)"', t))
print("apis", sorted(set(re.findall(r'["\'](/rwd/[^"\']+|/zh/ETFortune/[^"\']+|https?://[^"\']*api[^"\']*)["\']', t)))[:40])
txt = strip(t)
i = txt.find("成分")
show(txt[max(0, i - 500):i + 1500], 2000)

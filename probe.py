import urllib.request, re, json
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
     "Accept-Language": "zh-TW,zh;q=0.9"}


def get(u, hdr=None, data=None):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={**H, **(hdr or {})}, data=data), timeout=30)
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


home = get("https://taiwanindex.com.tw/news")
apis = set()
for js in sorted(set(re.findall(r'(/_nuxt/[0-9a-f]+\.js)', home))):
    s = get("https://taiwanindex.com.tw" + js)
    for m in re.findall(r'["\'`]((?:https?://[^"\'`]*?)?/api[^"\'`]{0,80})["\'`]', s):
        apis.add(m)
    for m in re.findall(r'baseURL\s*:\s*["\'`][^"\'`]+["\'`]', s):
        apis.add(m)
    for m in re.findall(r'.{60}news.{60}', s)[:6]:
        print("   ctx", m)
print("APIS", sorted(apis)[:80])
for u in ["https://taiwanindex.com.tw/api/v1/news", "https://taiwanindex.com.tw/api/news?page=1",
          "https://api.taiwanindex.com.tw/news", "https://taiwanindex.com.tw/api/news/list"]:
    show(get(u, {"Accept": "application/json"}), 600)

t = get("https://www.twse.com.tw/zh/ETFortune/announcementList")
txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)))
i = txt.find("成分")
show(txt[max(0, i - 1500):i + 2500], 4000)

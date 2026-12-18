import urllib.request, re, json
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
     "Accept-Language": "zh-TW,zh;q=0.9", "Accept": "application/json, text/plain, */*"}


def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30)
        b = r.read()
        print("=====", u, r.status, len(b), r.headers.get("content-type"))
        return b.decode("utf-8", "ignore")
    except Exception as e:
        print("=====", u, "ERR", e)
        return ""


def show(t, n=2500):
    print(re.sub(r"\s+", " ", t[:n]))


for js in ["/_nuxt/b892674.js", "/_nuxt/3abb018.js", "/_nuxt/fe72b44.js"]:
    s = get("https://taiwanindex.com.tw" + js)
    for m in re.findall(r'.{100}media_event.{120}', s)[:8]:
        print("   ctx", m)
    for m in re.findall(r'.{80}(?:baseURL|browserBaseURL|fileDownloadHost).{80}', s)[:5]:
        print("   cfg", m)
home = get("https://taiwanindex.com.tw/news")
for m in re.findall(r'.{80}(?:baseURL|browserBaseURL|fileDownloadHost|apiHost).{120}', home)[:6]:
    print("   home cfg", m)

for base in ["https://taiwanindex.com.tw/api", "https://taiwanindex.com.tw"]:
    t = get(base + "/media_event/news?page=1&per_page=20")
    show(t, 4000)
    if t.startswith("{") or t.startswith("["):
        try:
            j = json.loads(t)
            items = j.get("data") if isinstance(j, dict) else j
            print("keys", list(j.keys()) if isinstance(j, dict) else "list")
            for it in (items or [])[:20]:
                print("  ITEM", json.dumps(it, ensure_ascii=False)[:400])
            if items:
                iid = items[0].get("id")
                for u in [f"{base}/media_event/news/{iid}", f"{base}/news/{iid}"]:
                    show(get(u), 5000)
        except Exception as ex:
            print("parse", ex)
        break

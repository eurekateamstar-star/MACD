import urllib.request, re, json
B = "https://backend.taiwanindex.com.tw/api/media_event/news?page=1&per_page=10"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
def get(u, h):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json", **h}), timeout=30)
        return r.read().decode("utf-8", "ignore")
    except Exception as e:
        return "ERR %s" % e
s = urllib.request.urlopen(urllib.request.Request("https://taiwanindex.com.tw/_nuxt/fe72b44.js", headers={"User-Agent": UA})).read().decode("utf-8", "ignore")
for m in re.findall(r'.{120}(?:setHeader|Accept-Language|X-Locale|locale\b|lang\b).{120}', s)[:12]:
    print("ctx", m)
for name, h, q in [("al", {"Accept-Language": "zh-TW"}, ""), ("xl", {"X-Localization": "zh-TW"}, ""), ("loc", {"locale": "zh-TW"}, ""),
                   ("q1", {}, "&locale=zh-TW"), ("q2", {}, "&lang=zh-TW"), ("q3", {}, "&lang=zh"), ("al2", {"Accept-Language": "zh"}, ""),
                   ("cl", {"Content-Language": "zh-TW"}, "")]:
    t = get(B + q, h)
    try:
        j = json.loads(t); titles = [(d["id"], d["title"], d.get("publish_time")) for d in j["data"][:5]]
    except Exception:
        titles = t[:200]
    print(name, titles)

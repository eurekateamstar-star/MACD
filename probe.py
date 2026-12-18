import urllib.request, urllib.parse, re, json, html
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json", "TI-Language": "zh"}), timeout=30)
    return json.loads(r.read().decode("utf-8", "ignore"))
j = get("https://backend.taiwanindex.com.tw/api/media_event/news?page=1&per_page=30")
print(j.get("meta"))
for d in j["data"]:
    print(d["id"], d.get("publish_time"), d["title"])
ids = [d["id"] for d in j["data"] if "審核" in d["title"]][:2]
for i in ids:
    d = get(f"https://backend.taiwanindex.com.tw/api/media_event/news/{i}")
    print("KEYS", list(d.keys()))
    desc = d.get("description", "")
    print("TABLES", desc.count("<table"), "LINKS", re.findall(r'href="([^"]+)"', desc)[:10])
    t = html.unescape(re.sub(r"<[^>]+>", " | ", desc))
    print(re.sub(r"(\s*\|\s*)+", " | ", t)[:5000])
    for k, v in d.items():
        if k not in ("description", "json_ld"):
            print("  ", k, str(v)[:300])

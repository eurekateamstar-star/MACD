import urllib.request, re, io, json, html
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "TI-Language": "zh", "Accept": "application/json"}), timeout=30)
    return r.read(), r.headers.get("content-type")
for nid in [469, 466]:
    b, ct = get(f"https://backend.taiwanindex.com.tw/api/media_event/news/{nid}")
    d = json.loads(b)
    desc = d["description"]
    links = re.findall(r'href="([^"]+)"', desc)
    print("=====", nid, d["title"], d["publish_time"], links[:20])
    t = html.unescape(re.sub(r"<[^>]+>", " | ", desc))
    print(re.sub(r"(\s*\|\s*)+", " | ", t)[:3000])
    for l in links[:1]:
        if "downloadFile" in l:
            b, ct = get(l)
            print(" file", ct, len(b))
            if b[:4] == b"%PDF":
                from pypdf import PdfReader
                print("\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages)[:5000])

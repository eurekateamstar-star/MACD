import urllib.request, re, io
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
for n in [1373, 1371, 1363]:
    u = f"https://backend.taiwanindex.com.tw/api/downloadFile/TechnicalNotices/{n}/tw"
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "TI-Language": "zh"}), timeout=30)
    b = r.read()
    print("=====", n, r.headers.get("content-type"), r.headers.get("content-disposition"), len(b), b[:8])
    if b[:4] == b"%PDF":
        from pypdf import PdfReader
        t = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages)
        print(t[:3500])

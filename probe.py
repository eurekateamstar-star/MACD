import urllib.request, re, json
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=30)
        return r.read().decode("utf-8", "ignore")
    except Exception as e:
        return "ERR %s" % e
for js in ["/_nuxt/b892674.js", "/_nuxt/fe72b44.js", "/_nuxt/1716521.js", "/_nuxt/c9c1c69.js"]:
    s = get("https://taiwanindex.com.tw" + js)
    for m in re.findall(r'.{150}\$axios\.\$get\(.{150}', s)[:30]:
        print(js, "AX", m)
    for m in re.findall(r'.{100}(?:headers\.common|Accept-Language|lang=|locale=).{100}', s)[:6]:
        print(js, "HD", m)

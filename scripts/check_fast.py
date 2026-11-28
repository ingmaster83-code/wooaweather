# -*- coding: utf-8 -*-
"""대형 사이트용 빠른 점검: 전체 title 중복(앞 3KB만), 무작위 표본 1500페이지의 내부 링크·JSON-LD, sitemap 수."""
import os, re, sys, json, random, pathlib, collections, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
files, exist = [], set()
for d, _, fs in os.walk(root):
    if "index.html" in fs:
        files.append(pathlib.Path(d) / "index.html")
        rel = os.path.relpath(d, root).replace(os.sep, "/")
        exist.add("/" if rel == "." else "/" + rel + "/")
titles = collections.Counter(); empty = 0
for f in files:
    with open(f, "rb") as fh:
        h = fh.read(3000).decode("utf-8", "replace")
    m = re.search(r"<title>(.*?)</title>", h)
    if not m: empty += 1; continue
    titles[m.group(1)] += 1
random.seed(1)
broken = collections.Counter(); badld = 0
for f in random.sample(files, min(1500, len(files))):
    t = f.read_text(encoding="utf-8")
    for h in re.findall(r'href="(/[^"#?]*)', t):
        if h.startswith("//") or h.startswith("/assets/"): continue
        hh = urllib.parse.unquote(h)
        if hh.endswith("/") and hh not in exist: broken[h] += 1
    for ld in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
        try: json.loads(ld.replace("<\/", "</"))
        except Exception: badld += 1
sm = len(re.findall(r"<loc>", "".join(p.read_text(encoding="utf-8") for p in root.glob("sitemap*.xml"))))
print("페이지", len(files), "title없음", empty, "중복 title", sum(1 for v in titles.values() if v > 1), [k for k, v in titles.items() if v > 1][:3])
print("표본 깨진 링크", len(broken), list(broken.items())[:6], "JSON-LD 오류", badld, "sitemap URL", sm)

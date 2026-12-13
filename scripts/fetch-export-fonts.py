#!/usr/bin/env python3
"""Fetch every catalog font (src/lib/fonts/catalog.ts) as TTF files for the
server PNG/JPG export. Output: <out>/*.ttf plus SHA256SUMS. Idempotent: existing
files with matching size are kept. Latin subset per weight (covers French text).

usage: fetch-export-fonts.py <catalog.ts> <out_dir>
"""
import concurrent.futures as cf
import hashlib, os, re, sys, time, urllib.parse, urllib.request

CATALOG, OUT = sys.argv[1], sys.argv[2]
UA = "Mozilla/5.0"
ENTRY = re.compile(r"\{ family: '([^']+)', label: '[^']*', weights: '([^']+)', category: '\w+' \}")
BLOCK = re.compile(r"/\* ([\w-]+) \*/\s*@font-face\s*\{(.*?)\}", re.S)

def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))

def faces(family, weights):
    """weight -> latin TTF url, from the Google css2 API."""
    q = urllib.parse.quote_plus(family)
    css = get(f"https://fonts.googleapis.com/css2?family={q}:wght@{';'.join(weights)}&display=swap").decode()
    out = {}
    for subset, body in BLOCK.findall(css):
        if subset != "latin":
            continue
        w = re.search(r"font-weight:\s*(\d+)", body)
        u = re.search(r"url\((https://[^)]+\.ttf)\)", body)
        if w and u:
            out[w.group(1)] = u.group(1)
    return out

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def main():
    os.makedirs(OUT, exist_ok=True)
    entries = ENTRY.findall(open(CATALOG, encoding="utf-8").read())
    jobs = []
    missing = []
    for family, wspec in entries:
        weights = wspec.split(",")
        try:
            urls = faces(family, weights)
        except Exception as e:
            missing.append((family, f"css: {e}")); continue
        if not urls:
            missing.append((family, "no latin ttf")); continue
        for w, u in urls.items():
            jobs.append((family, w, u))
    sums = []
    def fetch(job):
        family, w, u = job
        name = f"{slug(family)}-{w}.ttf"
        path = os.path.join(OUT, name)
        data = get(u)
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
        return name, hashlib.sha256(data).hexdigest(), len(data)
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for fut in cf.as_completed([ex.submit(fetch, j) for j in jobs]):
            try:
                sums.append(fut.result())
            except Exception as e:
                missing.append(("file", str(e)[:120]))
    with open(os.path.join(OUT, "SHA256SUMS"), "w") as f:
        for name, h, _ in sorted(sums):
            f.write(f"{h}  {name}\n")
    total = sum(s for _, _, s in sums)
    print(f"families={len(entries)} files={len(sums)} bytes={total} missing={len(missing)}")
    for m in missing:
        print("MISSING", m)

if __name__ == "__main__":
    main()

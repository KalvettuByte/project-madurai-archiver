import json, time
from pathlib import Path
import requests

root = Path(r"c:\Users\Admin\Documents\KalvettuByte\project-madurai-archiver")
miss = json.loads((root / "missing_urls.json").read_text(encoding="utf-8"))
pdf_dir = root / "raw" / "pdf"
html_dir = root / "raw" / "html"
s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0"})

print(f"Checking {len(miss)} missing URLs (1 worker, 2s cooldown):", flush=True)
still = []
for k in miss:
    wid, fn = k.split("/", 1)
    if not fn:
        print(f"  [SKIP] {k} (empty filename in pmworks.html)", flush=True)
        still.append(k)
        continue
    cands = []
    if fn.lower().endswith(".html"):
        cands = [
            f"https://www.projectmadurai.org/pm_etexts/utf8/pmuni{wid[2:]}.html",
            f"https://www.projectmadurai.org/pm_etexts/utf8/pmuni{wid[2:]}_01.html",
            f"https://www.projectmadurai.org/pm_etexts/utf8/pmuni{wid[2:]}_1.html",
            f"https://www.projectmadurai.org/pm_etexts/utf8/{wid}.html",
        ]
    else:
        cands = [
            f"https://www.projectmadurai.org/pm_etexts/pdf/{wid}.pdf",
            f"https://www.projectmadurai.org/pm_etexts/pdf/{wid}_01.pdf",
            f"https://www.projectmadurai.org/pm_etexts/pdf/{wid}_1.pdf",
            f"https://www.projectmadurai.org/pm_etexts/pdf/{wid}i.pdf",
            f"https://www.projectmadurai.org/pm_etexts/pdf/{wid}a.pdf",
            f"https://www.projectmadurai.org/pm_etexts/pdf/{wid}.PDF",
        ]
    found = None
    for u in cands:
        try:
            r = s.get(u, timeout=15)
            if r.status_code == 200 and len(r.content) > 500:
                name = u.rsplit("/", 1)[-1]
                ddir = html_dir if name.lower().endswith(".html") else pdf_dir
                dest = ddir / name
                if not dest.exists():
                    dest.write_bytes(r.content)
                    found = f"DOWNLOADED {name} ({len(r.content)/1024:.1f} KB)"
                else:
                    found = f"ALREADY HAVE {name}"
                break
        except Exception as e:
            found = f"ERR {e}"
            break
    if found:
        print(f"  [OK] {k} -> {found}", flush=True)
    else:
        print(f"  [404] {k}", flush=True)
        still.append(k)
    time.sleep(2)

print(f"\nStill genuinely missing: {len(still)} -> {still}")
(root / "missing_urls.json").write_text(json.dumps(still, indent=2), encoding="utf-8")

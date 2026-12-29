"""Recover typo'd 404 URLs from Project Madurai and split all files cleanly into:
  - ./raw/pdf/<filename>.pdf
  - ./raw/html/<filename>.html
Zero modifications to any downloaded file bytes.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"c:\Users\Admin\Documents\KalvettuByte\project-madurai-archiver")
RAW = ROOT / "raw"
PDF_DIR = RAW / "pdf"
HTML_DIR = RAW / "html"
STATE_FILE = ROOT / "download_state.json"
BASE = "https://www.projectmadurai.org"

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0"})


def candidate_urls(wid: str, fname: str) -> list[str]:
    cands = []
    # 1. Missing dot before pdf / comma instead of dot
    fixed = fname.replace(",pdf", ".pdf")
    if re.search(r"pdf$", fixed) and not fixed.endswith(".pdf"):
        fixed = fixed[:-3] + ".pdf"
    if fixed != fname:
        cands.append(f"{BASE}/pm_etexts/pdf/{fixed}")
    # 2. Canonical single/part names based on work_id (e.g. pm0738 -> pmuni0738.html, pm0990 -> pm0990.pdf)
    if fname.endswith(".html") or "uni" in fname:
        cands.append(f"{BASE}/pm_etexts/utf8/pmuni{wid[2:]}.html")
        cands.append(f"{BASE}/pm_etexts/utf8/pmuni{wid[2:]}_01.html")
        cands.append(f"{BASE}/pm_etexts/utf8/pmuni{wid[2:]}_02.html")
        cands.append(f"{BASE}/pm_etexts/utf8/{wid}.html")
    else:
        cands.append(f"{BASE}/pm_etexts/pdf/{wid}.pdf")
        cands.append(f"{BASE}/pm_etexts/pdf/{wid}_01.pdf")
        cands.append(f"{BASE}/pm_etexts/pdf/{wid}_02.pdf")
        m_part = re.search(r"_(\d+)\.pdf$", fixed)
        if m_part:
            cands.append(f"{BASE}/pm_etexts/pdf/{wid}_{m_part.group(1)}.pdf")
            cands.append(f"{BASE}/pm_etexts/pdf/{wid}_{int(m_part.group(1))}.pdf")
            cands.append(f"{BASE}/pm_etexts/pdf/{wid}i.pdf")
            cands.append(f"{BASE}/pm_etexts/pdf/{wid}ii.pdf")
            cands.append(f"{BASE}/pm_etexts/pdf/{wid}a.pdf")
            cands.append(f"{BASE}/pm_etexts/pdf/{wid}b.pdf")
        # Also try uppercase PDF/pdf extensions
        cands.append(f"{BASE}/pm_etexts/pdf/{wid}.PDF")
    seen = set()
    return [c for c in cands if not (c in seen or seen.add(c))]


def main() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    failed = [k for k, v in state.items() if v.get("status") != "completed"]
    print(f"Attempting typo recovery on {len(failed)} failed links...", flush=True)

    recovered = 0
    still_missing = []
    for key in sorted(failed):
        wid, fname = key.split("/", 1)
        if not fname:
            still_missing.append(key)
            continue
        hit_url = None
        for u in candidate_urls(wid, fname):
            r = S.get(u, timeout=20)
            if r.status_code == 200 and len(r.content) > 500:
                hit_url = u
                real_name = u.rsplit("/", 1)[-1]
                target_dir = HTML_DIR if real_name.lower().endswith(".html") else PDF_DIR
                dest = target_dir / real_name
                if not dest.exists():
                    dest.write_bytes(r.content)
                state[key] = {"status": "completed", "recovered_as": real_name, "size_bytes": len(r.content)}
                recovered += 1
                print(f"  [RECOVERED {recovered}] {key} -> {real_name} ({len(r.content)/1024:.1f} KB)", flush=True)
                break
        if not hit_url:
            still_missing.append(key)

    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # Move all downloaded files from ./raw/pmXXXX/<file> -> ./raw/pdf/ or ./raw/html/
    moved_pdf = 0
    moved_html = 0
    for d in sorted(RAW.iterdir()):
        if not d.is_dir() or d.name in ("pdf", "html"):
            continue
        for f in sorted(d.iterdir()):
            if not f.is_file():
                continue
            if f.suffix.lower() == ".pdf":
                dest = PDF_DIR / f.name
                shutil.move(str(f), str(dest))
                moved_pdf += 1
            elif f.suffix.lower() in (".html", ".htm"):
                dest = HTML_DIR / f.name
                shutil.move(str(f), str(dest))
                moved_html += 1
            else:
                dest = PDF_DIR / f.name
                shutil.move(str(f), str(dest))
                moved_pdf += 1
        if not any(d.iterdir()):
            d.rmdir()

    pdf_files = list(PDF_DIR.glob("*"))
    html_files = list(HTML_DIR.glob("*"))
    pdf_mb = sum(f.stat().st_size for f in pdf_files if f.is_file()) / (1024 * 1024)
    html_mb = sum(f.stat().st_size for f in html_files if f.is_file()) / (1024 * 1024)
    print(f"\nTYPO RECOVERY: {recovered}/{len(failed)} recovered | Still missing: {len(still_missing)}")
    print(f"SPLIT COMPLETE: raw/pdf/ = {len(pdf_files)} files ({pdf_mb:.1f} MB) | raw/html/ = {len(html_files)} files ({html_mb:.1f} MB)")
    if still_missing:
        (ROOT / "missing_urls.json").write_text(json.dumps(still_missing, indent=2), encoding="utf-8")
        print(f"Saved {len(still_missing)} genuinely missing URLs -> missing_urls.json")


if __name__ == "__main__":
    main()

"""Project Madurai Archiver — Step 1: Catalog & Download all works (PDF + UTF-8 HTML).

Groups rows from https://www.projectmadurai.org/pmworks.html by Work no. (`pm0001`..`pm1090`),
downloads every unique PDF and Unicode HTML file into ./raw/pmXXXX/, and saves rich catalog
metadata in ./catalog_index.json with live Progress, Speed, Elapsed, and ETA.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = "https://www.projectmadurai.org"
ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "raw"
CATALOG_FILE = ROOT / "catalog_index.json"
STATE_FILE = ROOT / "download_state.json"

WORKERS = 8
_tls = threading.local()
_lock = threading.Lock()


def ts() -> str:
    return time.strftime("%H:%M:%S")


def fmt_dur(sec: float) -> str:
    if sec < 0 or sec > 3600 * 99:
        return "--"
    s = int(sec)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m:02d}m {s:02d}s" if h else f"{m}m {s:02d}s"


def get_session() -> requests.Session:
    s = getattr(_tls, "sess", None)
    if s is None:
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0 (compatible; KalvettuByte-PM-Archiver/1.0)"})
        s.mount("https://", HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=0))
        _tls.sess = s
    return s


class TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_tr = False
        self.in_td = False
        self.cur_row: list[dict] = []
        self.cur_text: list[str] = []
        self.cur_links: list[str] = []
        self.rows: list[list[dict]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = dict(attrs)
        if tag == "tr":
            self.in_tr = True
            self.cur_row = []
        elif tag in ("td", "th") and self.in_tr:
            self.in_td = True
            self.cur_text = []
            self.cur_links = []
        elif tag == "a" and self.in_td and ad.get("href"):
            self.cur_links.append(unescape(ad["href"]).strip())

    def handle_data(self, data: str) -> None:
        if self.in_td:
            self.cur_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self.in_td:
            self.cur_row.append({
                "text": " ".join("".join(self.cur_text).split()),
                "links": self.cur_links,
            })
            self.in_td = False
        elif tag == "tr" and self.in_tr:
            if self.cur_row:
                self.rows.append(self.cur_row)
            self.in_tr = False


def build_catalog() -> list[dict]:
    r = get_session().get(f"{BASE_URL}/pmworks.html", timeout=30)
    r.raise_for_status()
    r.encoding = "utf-8"
    tp = TableParser()
    tp.feed(r.text)

    grouped: dict[int, dict] = {}
    for row in tp.rows[1:]:
        if len(row) < 6:
            continue
        m = re.match(r"(\d+)", row[0]["text"])
        if not m:
            continue
        num = int(m.group(1))
        work_id = f"pm{num:04d}"
        entry = grouped.setdefault(num, {
            "work_no": num,
            "work_id": work_id,
            "ia_identifier": f"project-madurai-{work_id}",
            "titles": [],
            "authors": [],
            "genres": [],
            "pdf_links": [],
            "html_links": [],
        })

        t = row[1]["text"].strip()
        a = row[2]["text"].strip()
        g = row[3]["text"].strip()
        if t and t not in entry["titles"]:
            entry["titles"].append(t)
        if a and a not in entry["authors"]:
            entry["authors"].append(a)
        if g and g not in entry["genres"]:
            entry["genres"].append(g)

        for lk in row[4]["links"]:
            lk_n = lk if lk.startswith("/") else "/" + lk
            if lk_n not in entry["pdf_links"]:
                entry["pdf_links"].append(lk_n)
        for lk in row[5]["links"]:
            lk_n = lk if lk.startswith("/") else "/" + lk
            if lk_n not in entry["html_links"]:
                entry["html_links"].append(lk_n)

    works = [grouped[k] for k in sorted(grouped.keys())]
    CATALOG_FILE.write_text(json.dumps(works, ensure_ascii=False, indent=2), encoding="utf-8")
    return works


def download_file(url: str, dest: Path, retries: int = 3) -> tuple[bool, int, str]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(retries):
        try:
            r = get_session().get(url, stream=True, timeout=(15, 60))
            if r.status_code in (403, 404):
                r.close()
                return False, 0, f"HTTP {r.status_code}"
            r.raise_for_status()
            n = 0
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
                        n += len(chunk)
            tmp.replace(dest)
            return True, n, "OK"
        except Exception as e:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            if attempt + 1 == retries:
                return False, 0, str(e)[:120]
            time.sleep(2 * (attempt + 1))
    return False, 0, "exhausted"


def save_state(state: dict) -> None:
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[{ts()}] [INIT] Fetching Project Madurai catalog...", flush=True)
    works = build_catalog()

    # Build deduplicated file download tasks
    tasks = []
    seen_dest = set()
    for w in works:
        wid = w["work_id"]
        for lk in w["pdf_links"] + w["html_links"]:
            fname = lk.rsplit("/", 1)[-1]
            dest = RAW_DIR / wid / fname
            key = f"{wid}/{fname}"
            if key not in seen_dest:
                seen_dest.add(key)
                tasks.append((wid, key, BASE_URL + lk, dest))

    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}
    pending = []
    done_files = 0
    done_bytes = 0
    for t in tasks:
        wid, key, url, dest = t
        rec = state.get(key)
        if isinstance(rec, dict) and rec.get("status") == "completed" and dest.exists() and dest.stat().st_size > 0:
            done_files += 1
            done_bytes += dest.stat().st_size
        else:
            pending.append(t)

    total_files = len(tasks)
    print(
        f"[{ts()}] [PLAN] Works: {len(works)} | Total unique files: {total_files} "
        f"(PDFs + UTF-8 HTML) | Already done: {done_files} | Pending: {len(pending)} | Workers: {WORKERS}",
        flush=True,
    )

    t0 = time.monotonic()
    session_bytes = 0
    fail_count = 0
    since_save = 0

    def run_task(t):
        wid, key, url, dest = t
        ok, nbytes, msg = download_file(url, dest)
        return wid, key, ok, nbytes, msg

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futs = [pool.submit(run_task, t) for t in pending]
        for fut in as_completed(futs):
            wid, key, ok, nbytes, msg = fut.result()
            with _lock:
                if ok:
                    state[key] = {"status": "completed", "size_bytes": nbytes}
                    done_files += 1
                    done_bytes += nbytes
                    session_bytes += nbytes
                else:
                    state[key] = {"status": "failed", "error": msg}
                    fail_count += 1
                    print(f"[{ts()}] [ERR] {key}: {msg}", flush=True)

                since_save += 1
                processed = done_files + fail_count
                if since_save >= 50 or processed == total_files:
                    save_state(state)
                    since_save = 0
                    elapsed = time.monotonic() - t0
                    speed = (session_bytes / (1024 * 1024)) / max(0.001, elapsed)
                    rate = max(0.001, processed / max(0.001, elapsed))
                    eta = (total_files - processed) / rate
                    pct = (processed / total_files) * 100.0
                    print(
                        f"[{ts()}] [PROGRESS] {processed}/{total_files} ({pct:.1f}%) | "
                        f"ok={done_files} fail={fail_count} | "
                        f"Data: {done_bytes/(1024**2):.1f} MB | "
                        f"Speed: {speed:.2f} MB/s | Elapsed: {fmt_dur(elapsed)} | ETA: {fmt_dur(eta)}",
                        flush=True,
                    )

    save_state(state)
    elapsed = time.monotonic() - t0
    print(
        f"\n[{ts()}] [DONE] Works: {len(works)} | Files OK: {done_files}/{total_files} | "
        f"Failed: {fail_count} | Total Size: {done_bytes/(1024**2):.1f} MB | Elapsed: {fmt_dur(elapsed)}",
        flush=True,
    )
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

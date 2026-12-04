"""
심평원 요양기관업무포털(biz.hira.or.kr) 비대면진료 처방금지 의약품 게시판에서
가장 최신 .xlsx 첨부파일을 자동으로 다운로드합니다.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

HIRA_URL = "https://biz.hira.or.kr/indexS.ndo?PROGRAM_ID=MP00001801"
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LATEST_XLSX = DATA_DIR / "latest.xlsx"
META_PATH = DATA_DIR / "source_meta.json"
KST = timezone(timedelta(hours=9))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_latest_xlsx(timeout_ms: int = 60000) -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    prev_meta = {}
    if META_PATH.exists():
        try:
            prev_meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        except Exception:
            prev_meta = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True, locale="ko-KR")
        page = context.new_page()
        page.on("dialog", lambda d: d.accept())

        print(f"[fetch_hira] Loading {HIRA_URL} ...")
        page.goto(HIRA_URL, wait_until="networkidle", timeout=timeout_ms)

        post_loc = page.locator("text=비대면진료 처방금지 의약품 품목리스트").first
        post_loc.wait_for(state="visible", timeout=30000)
        post_title = post_loc.inner_text().strip()
        print(f"[fetch_hira] Latest post: {post_title}")

        post_loc.click()
        # Wait for attachment (.xlsx) and DEXT5UPLOAD to finish adding view files
        page.locator("text=.xlsx").first.wait_for(state="visible", timeout=30000)
        page.wait_for_function(
            """() => {
                if (typeof window.DEXT5UPLOAD === 'undefined' || typeof window.DEXT5UPLOAD.DownloadAllFile !== 'function') {
                    return false;
                }
                const frames = Array.from(document.querySelectorAll('iframe'));
                for (const f of frames) {
                    try {
                        const nm = f.name || f.id || '';
                        if (nm.includes('dext5uploader_frame') && f.contentDocument) {
                            const txt = (f.contentDocument.documentElement && f.contentDocument.documentElement.textContent) || '';
                            if (txt.includes('.xlsx')) {
                                return true;
                            }
                        }
                    } catch (e) {}
                }
                return false;
            }""",
            timeout=30000,
        )
        page.wait_for_timeout(2000)

        print("[fetch_hira] Triggering DEXT5UPLOAD.DownloadAllFile() ...")
        with page.expect_download(timeout=45000) as dl_info:
            page.evaluate("() => window.DEXT5UPLOAD.DownloadAllFile()")

        dl = dl_info.value
        suggested_name = dl.suggested_filename or "latest.xlsx"
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir) / suggested_name
            dl.save_as(str(tmp_path))
            print(f"[fetch_hira] Downloaded: {suggested_name} ({tmp_path.stat().st_size:,} bytes)")

            extracted_name = suggested_name
            if tmp_path.suffix.lower() == ".zip":
                with zipfile.ZipFile(tmp_path, "r") as zf:
                    xlsx_members = [m for m in zf.namelist() if m.lower().endswith(".xlsx")]
                    if not xlsx_members:
                        raise RuntimeError(f"ZIP archive has no .xlsx file: {zf.namelist()}")
                    target = xlsx_members[0]
                    extracted_name = Path(target).name
                    LATEST_XLSX.write_bytes(zf.read(target))
            else:
                LATEST_XLSX.write_bytes(tmp_path.read_bytes())

        browser.close()

    file_hash = sha256_file(LATEST_XLSX)
    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    changed = prev_meta.get("sha256") != file_hash

    meta = {
        "source_url": HIRA_URL,
        "post_title": post_title,
        "original_filename": extracted_name,
        "sha256": file_hash,
        "file_size": LATEST_XLSX.stat().st_size,
        "checked_at": now_kst,
        "updated_at": now_kst if changed else prev_meta.get("updated_at", now_kst),
        "changed": changed,
    }
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[fetch_hira] Done. changed={changed}, sha256={file_hash[:12]}")
    return meta


if __name__ == "__main__":
    try:
        fetch_latest_xlsx()
    except PlaywrightTimeoutError as e:
        print(f"[fetch_hira] Timeout error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"[fetch_hira] Error: {e}", file=sys.stderr)
        sys.exit(1)

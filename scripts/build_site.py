"""
최신 .xlsx 파일(data/latest.xlsx 또는 루트 폴더의 .xlsx)을 읽어
검색기 웹페이지(index.html 및 비대면_처방금지_의약품_검색기.html)와 data/meta.json을 생성합니다.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
TEMPLATE_PATH = ROOT / "templates" / "index.template.html"
LATEST_XLSX = DATA_DIR / "latest.xlsx"
SOURCE_META_PATH = DATA_DIR / "source_meta.json"
OUTPUT_INDEX = ROOT / "index.html"
OUTPUT_LOCAL = ROOT / "비대면_처방금지_의약품_검색기.html"
OUTPUT_META = DATA_DIR / "meta.json"
KST = timezone(timedelta(hours=9))


def find_input_xlsx() -> Path:
    if LATEST_XLSX.exists():
        return LATEST_XLSX
    candidates = sorted(ROOT.glob("*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True)
    if candidates:
        return candidates[0]
    raise FileNotFoundError("No .xlsx file found in data/latest.xlsx or project root.")


def clean_cell(v) -> str:
    if v is None:
        return ""
    return str(v).replace("\r\n", " ").replace("\n", " ").strip()


def parse_xlsx(xlsx_path: Path) -> list[dict]:
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    records: list[dict] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue

        # Detect header row (row containing '약품명' or '약품코드')
        header_idx = 0
        for i, row in enumerate(rows[:10]):
            joined = " ".join(clean_cell(c) for c in row)
            if "약품명" in joined and "약품코드" in joined:
                header_idx = i
                break

        headers = [clean_cell(c).replace(" ", "") for c in rows[header_idx]]

        def col_idx(keywords: list[str], default: int) -> int:
            for idx, h in enumerate(headers):
                if any(k in h for k in keywords):
                    return idx
            return default

        idx_type = col_idx(["약품구분"], 0)
        idx_code = col_idx(["약품코드"], 1)
        idx_name = col_idx(["약품명"], 2)
        idx_maker = col_idx(["업체명", "제조사"], 3)
        idx_gcode = col_idx(["일반명코드"], 4)
        idx_gname = col_idx(["일반명"], 5)
        idx_note = col_idx(["비고"], 6)

        for r in rows[header_idx + 1 :]:
            if not r or not any(v is not None and str(v).strip() != "" for v in r):
                continue

            def get_col(i: int) -> str:
                return clean_cell(r[i]) if i < len(r) else ""

            name = get_col(idx_name)
            code = get_col(idx_code)
            if not name and not code:
                continue

            records.append(
                {
                    "id": len(records) + 1,
                    "b": sheet_name.strip(),
                    "t": get_col(idx_type),
                    "c": code,
                    "n": name,
                    "m": get_col(idx_maker),
                    "gc": get_col(idx_gcode),
                    "g": get_col(idx_gname),
                    "r": get_col(idx_note),
                }
            )

    wb.close()
    return records


def extract_version_label(post_title: str, filename: str) -> str:
    m = re.search(r"(\d{2,4})년\s*(\d{1,2})월", post_title)
    if m:
        yy = m.group(1)[-2:]
        mm = int(m.group(2))
        return f"'{yy}년 {mm}월 적용"
    m2 = re.search(r"(\d{4})\.xlsx$", filename, re.IGNORECASE)
    if m2:
        code = m2.group(1)
        return f"'{code[:2]}년 {int(code[2:])}월 기준"
    return "최신 기준"


def build() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    xlsx_path = find_input_xlsx()
    records = parse_xlsx(xlsx_path)
    if not records:
        raise RuntimeError(f"Parsed 0 drug records from {xlsx_path}")

    source_meta = {}
    if SOURCE_META_PATH.exists():
        try:
            source_meta = json.loads(SOURCE_META_PATH.read_text(encoding="utf-8"))
        except Exception:
            source_meta = {}

    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    orig_filename = source_meta.get("original_filename") or xlsx_path.name
    post_title = source_meta.get("post_title") or f"비대면진료 처방금지 의약품 품목리스트 ({orig_filename})"
    version_label = extract_version_label(post_title, orig_filename)

    meta = {
        "source_url": source_meta.get(
            "source_url", "https://biz.hira.or.kr/indexS.ndo?PROGRAM_ID=MP00001801"
        ),
        "post_title": post_title,
        "original_filename": orig_filename,
        "version_label": version_label,
        "total_count": len(records),
        "covered_count": sum(1 for r in records if r["b"] == "급여"),
        "uncovered_count": sum(1 for r in records if r["b"] == "비급여"),
        "updated_at": source_meta.get("updated_at", now_kst),
        "checked_at": source_meta.get("checked_at", now_kst),
        "built_at": now_kst,
    }

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    data_json = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    meta_json = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    assert "__DRUG_DATA_JSON__" in template, "Missing __DRUG_DATA_JSON__ placeholder"
    assert "__SITE_META_JSON__" in template, "Missing __SITE_META_JSON__ placeholder"

    html = (
        template.replace("__DRUG_DATA_JSON__", data_json, 1)
        .replace("__SITE_META_JSON__", meta_json, 1)
        .replace("__VERSION_LABEL__", version_label)
    )

    OUTPUT_INDEX.write_text(html, encoding="utf-8")
    OUTPUT_LOCAL.write_text(html, encoding="utf-8")
    OUTPUT_META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"[build_site] Built {OUTPUT_INDEX.name} & {OUTPUT_LOCAL.name} "
        f"({len(records)} records | {version_label} | {OUTPUT_INDEX.stat().st_size:,} bytes)"
    )


if __name__ == "__main__":
    try:
        build()
    except Exception as e:
        print(f"[build_site] Error: {e}", file=sys.stderr)
        sys.exit(1)

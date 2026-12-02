"""로컬 폴더의 계약서·검토 문서를 읽어 평가 세트 편입용 목록과 묶음 후보를 만든다(2026-12-02).

    python scripts/eval_inventory.py --src "C:/Users/<me>/Downloads"

- 원본 폴더는 **읽기만** 한다(수정·이동·삭제 없음). .docx .pdf .hwp .hwpx 만 연다.
- 파일명이 계약과 무관해 보이는 파일(특허·인사·개인 서류 등)은 열지 않고 건너뛴다.
- 결과는 저장소 밖 ~/aouribot-private-fixtures/eval/_inventory 에만 쓴다(본문 발췌 포함 — 커밋 금지).
  inventory.jsonl : 파일별 특징(제목·당사자 줄·변경추적/메모 작성자·아우리봇 표지·계약 신호)
  groups.json     : 본문 유사도(bottom-k 스케치 Jaccard)와 아우리봇 산출물의 원본 파일명 표기로 묶은 후보
  texts/<id>.txt  : 추출 본문(앞 20,000자)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXTS = {".docx", ".pdf", ".hwp", ".hwpx"}
#: 열지 않을 파일명·폴더명 — 계약과 무관한 공문·특허·인사·개인 서류·설치 파일.
SKIP_NAME = re.compile(
    r"특허|의견제출|등록결정|보정서|출원|심사|지식재산처|공문|Office|설치|manual|매뉴얼|이력서|자기소개|경력증명|재직증명|졸업|성적|"
    r"급여|연봉|원천징수영수증|소득|여권|주민등록|가족관계|등본|초본|진단서|건강검진|처방|보험금|가입증명|청첩|부고|영수증|명세서|"
    r"invoice|receipt|resume|cv\b|passport|payslip",
    re.I,
)
CONTRACT_SIGNAL = re.compile(r"계\s*약|약\s*정|협\s*약|합의서|각서|확약|양해각서|Agreement|Contract|MOU|Terms|제\s*\d+\s*조|Article\s+\d+", re.I)
AOURI_NAME = re.compile(r"aouri|아우리|brief|tracked_changes|contract_tracked|clean_version|검토의견서|사업팀\s*전달본", re.I)
AOURI_TEXT = re.compile(r"사업팀 전달본|검토 결론|쟁점별 요약|계약 전 확인사항|aouribot|아우리봇|법무 내부 분석본|변경추적본")
FINAL_NAME = re.compile(r"최종|수정|회신|검토|법무|final|rev|redline|clean|v\d+|_\d{6}", re.I)


def _priv() -> Path:
    base = Path(os.environ.get("AOURIBOT_PRIVATE_FIXTURES") or (Path.home() / "aouribot-private-fixtures"))
    return base / "eval" / "_inventory"


def _fid(p: Path) -> str:
    st = p.stat()
    return hashlib.sha1(f"{p}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8")).hexdigest()[:12]


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx_meta(p: Path) -> dict:
    meta: dict = {"ins": 0, "del": 0, "comments": 0, "authors": [], "comment_authors": [], "last_modified_by": "",
                  "creator": "", "images": 0}
    try:
        with zipfile.ZipFile(p) as z:
            names = z.namelist()
            meta["images"] = sum(1 for n in names if n.startswith("word/media/"))
            doc = z.read("word/document.xml").decode("utf-8", "replace")
            meta["ins"] = len(re.findall(r"<w:ins\b", doc))
            meta["del"] = len(re.findall(r"<w:del\b", doc))
            meta["authors"] = sorted(set(re.findall(r'<w:(?:ins|del)\b[^>]*w:author="([^"]*)"', doc)))[:10]
            if "word/comments.xml" in names:
                c = z.read("word/comments.xml").decode("utf-8", "replace")
                meta["comments"] = len(re.findall(r"<w:comment\b", c))
                meta["comment_authors"] = sorted(set(re.findall(r'w:author="([^"]*)"', c)))[:10]
                texts = re.findall(r"<w:t[^>]*>([^<]*)</w:t>", c)
                meta["comment_excerpt"] = " ".join(texts)[:1500]
            if "docProps/core.xml" in names:
                core = z.read("docProps/core.xml").decode("utf-8", "replace")
                m = re.search(r"<cp:lastModifiedBy>([^<]*)<", core)
                meta["last_modified_by"] = m.group(1) if m else ""
                m = re.search(r"<dc:creator>([^<]*)<", core)
                meta["creator"] = m.group(1) if m else ""
    except Exception as exc:  # noqa: BLE001
        meta["error"] = str(exc)[:200]
    return meta


def _text(p: Path) -> str:
    ext = p.suffix.lower()
    try:
        if ext == ".docx":
            from runtime.review.text_extract import extract_text_from_docx

            r = extract_text_from_docx(p)
            return str(r.get("text") if isinstance(r, dict) else r or "")
        if ext == ".pdf":
            import fitz

            with fitz.open(p) as d:
                return "\n".join(d[i].get_text() for i in range(min(len(d), 12)))
        if ext == ".hwp":
            from runtime.review.text_extract import extract_text_from_hwp

            return str(extract_text_from_hwp(p) or "")
        if ext == ".hwpx":
            out = []
            with zipfile.ZipFile(p) as z:
                for n in sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml", n)):
                    out += re.findall(r"<hp:t>([^<]*)</hp:t>", z.read(n).decode("utf-8", "replace"))
            return "\n".join(out)
    except Exception as exc:  # noqa: BLE001
        return f"__EXTRACT_ERROR__ {exc}"
    return ""


def _norm(t: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]+", "", t).lower()


def _sketch(t: str, k: int = 128, n: int = 8) -> list[int]:
    s = _norm(t)[:30000]
    hs = {int.from_bytes(hashlib.blake2b(s[i:i + n].encode(), digest_size=8).digest(), "big") for i in range(0, max(0, len(s) - n))}
    return sorted(hs)[:k]


def _jacc(a: list[int], b: list[int], k: int = 128) -> float:
    if not a or not b:
        return 0.0
    u = sorted(set(a) | set(b))[:k]
    sa, sb = set(a), set(b)
    return sum(1 for x in u if x in sa and x in sb) / len(u)


def _title(t: str) -> str:
    for ln in t.splitlines()[:40]:
        s = ln.strip()
        if 4 <= len(s) <= 80 and re.search(r"계\s*약\s*서|약\s*정\s*서|협\s*약\s*서|합의서|Agreement|Contract|MOU|각서|확약서", s, re.I):
            return s
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--threshold", type=float, default=0.35)
    a = ap.parse_args()
    src = Path(a.src)
    out = _priv()
    (out / "texts").mkdir(parents=True, exist_ok=True)

    files = sorted(p for p in src.rglob("*") if p.is_file() and p.suffix.lower() in EXTS)
    rows, skipped = [], []
    for i, p in enumerate(files, 1):
        rel = str(p.relative_to(src))
        if SKIP_NAME.search(rel) or p.name.startswith("~$"):
            skipped.append(rel)
            continue
        fid = _fid(p)
        t = _text(p)
        (out / "texts" / f"{fid}.txt").write_text(t[:20000], encoding="utf-8")
        head = "\n".join(ln.strip() for ln in t.splitlines()[:60] if ln.strip())[:1500]
        row = {"id": fid, "path": str(p), "rel": rel, "ext": p.suffix.lower(), "size": p.stat().st_size,
               "mtime": int(p.stat().st_mtime), "chars": len(t), "title": _title(t), "head": head,
               "contract_signal": len(CONTRACT_SIGNAL.findall(t[:20000])),
               "aouri_name": bool(AOURI_NAME.search(p.name)), "aouri_text": len(AOURI_TEXT.findall(t[:20000])),
               "final_name": bool(FINAL_NAME.search(p.stem)),
               "source_filename_mentions": re.findall(r"[^\s/\\:]{2,80}\.(?:docx|pdf|hwp|hwpx)", t[:4000])[:5],
               "sketch": _sketch(t)}
        if row["ext"] == ".docx":
            row.update(_docx_meta(p))
        rows.append(row)
        if i % 100 == 0:
            print(f"  {i}/{len(files)}", file=sys.stderr, flush=True)

    # 묶음: 본문 유사도(같은 스케치 원소를 공유하는 쌍만 비교) + 산출물이 적어 둔 원본 파일명
    parent = {r["id"]: r["id"] for r in rows}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        parent[find(x)] = find(y)

    by_id = {r["id"]: r for r in rows}
    bucket: dict[int, list[str]] = defaultdict(list)
    for r in rows:
        for h in r["sketch"][:12]:
            bucket[h].append(r["id"])
    pairs: dict[tuple[str, str], float] = {}
    for ids in bucket.values():
        if len(ids) > 200:
            continue   # 서식 공통 문구 — 너무 흔한 조각
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                key = tuple(sorted((ids[x], ids[y])))
                if key not in pairs:
                    pairs[key] = _jacc(by_id[key[0]]["sketch"], by_id[key[1]]["sketch"])
    for (x, y), j in pairs.items():
        if j >= a.threshold:
            union(x, y)
    name_index = {Path(r["rel"]).name: r["id"] for r in rows}
    for r in rows:
        for fn in r["source_filename_mentions"]:
            fn = re.sub(r"^input_", "", fn)
            if fn in name_index and name_index[fn] != r["id"]:
                union(r["id"], name_index[fn])
    groups: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        groups[find(r["id"])].append(r["id"])
    out_groups = []
    for gid, ids in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        sims = {f"{x}|{y}": round(j, 2) for (x, y), j in pairs.items() if x in ids and y in ids and j >= 0.2}
        out_groups.append({"group": gid, "files": ids, "pair_similarity": sims})

    with (out / "inventory.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            r = {k: v for k, v in r.items() if k != "sketch"}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "groups.json").write_text(json.dumps(out_groups, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "skipped_by_name.txt").write_text("\n".join(skipped), encoding="utf-8")
    multi = sum(1 for g in out_groups if len(g["files"]) > 1)
    print(f"대상 {len(files)}개 · 이름으로 건너뜀 {len(skipped)}개 · 읽음 {len(rows)}개 · 묶음 {len(out_groups)}개(2개 이상 {multi}개)")
    print(f"출력: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

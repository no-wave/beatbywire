"""한국어 원본을 영어로 번역해 en/ 아래 같은 경로에 쓴다.

python tools/translate.py              # 바뀐 원본만 번역하고 링크를 정리한다
python tools/translate.py --links-only # 번역 없이 링크만 정리한다

- 대상: en/_translate.txt 의 glob (한 줄에 하나, 예: books/sim2real/*.qmd)
- 원본 해시가 en/.translations.json 에 기록된 값과 같으면 건너뛴다
- 영어 파일 front matter 에 `translation: manual` 이 있으면 덮어쓰지 않는다
- 노트북은 마크다운 셀만 번역하고 코드와 실행 결과는 그대로 둔다
- 링크 정리: 영어판에 있는 페이지는 영어판으로, 없는 페이지는 한국어 원본으로 잇는다
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parent.parent
EN = ROOT / "en"
CACHE = EN / ".translations.json"
MODEL = "claude-sonnet-5-5"
EXTS = (".qmd", ".md", ".ipynb")
CELL = "\n\n<!--CELL-->\n\n"

PROMPT = """You translate Korean technical writing (Physical AI, robotics, data science) into natural, concise English.
Return only the translated document, nothing else.
Keep exactly as they are: YAML keys, `categories` values, `date`, code blocks and inline code,
LaTeX math, URLs and file paths, HTML tags and attributes, Quarto syntax (::: blocks, {.class}),
table structure, numbers and units, and every <!--CELL--> marker.
Translate YAML values for title, subtitle, description and pagetitle.
Korean sentences end in a plain declarative style; write plain, direct English prose."""


def sources():
    pats = [l.strip() for l in (EN / "_translate.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")]
    return sorted({p for pat in pats for p in ROOT.glob(pat)
                   if p.suffix in EXTS and EN not in p.parents})


def claude(text):
    import anthropic
    # 긴 출력은 스트리밍이어야 SDK 가 받아 준다
    with anthropic.Anthropic().messages.stream(
            model=MODEL, max_tokens=32000, system=PROMPT,
            messages=[{"role": "user", "content": text}]) as stream:
        return stream.get_final_text()


def translate_file(src, dst, tr=claude):
    if src.suffix != ".ipynb":
        dst.write_text(tr(src.read_text()).strip() + "\n")
        return
    nb = nbformat.read(src, as_version=4)
    md = [c for c in nb.cells if c.cell_type == "markdown"]
    for c, t in zip(md, tr(CELL.join(c.source for c in md)).split("<!--CELL-->")):
        c.source = t.strip()
    nbformat.write(nb, dst)


def locked(dst):
    return dst.exists() and "translation: manual" in dst.read_text()[:2000]


# ── 링크 정리 ──
LINK = re.compile(r'(\]\(|href=")([^)"\s#:]+?)(\.qmd|\.md|\.ipynb|\.html)(#[^)"\s]*)?(?=[)"])')


def en_has(rel_stem):
    return any((EN / (rel_stem + e)).exists() for e in EXTS)


def fix_links(path):
    here = path.parent

    def sub(m):
        target = Path(os.path.normpath(here / (m[2] + m[3])))
        base = EN if EN in target.parents else ROOT
        stem = str(target.relative_to(base).with_suffix(""))
        dest = (EN if en_has(stem) else ROOT) / (stem + ".html")
        return m[1] + os.path.relpath(dest, here) + (m[4] or "")

    text = path.read_text()
    path.write_text(LINK.sub(sub, text))


def main(tr=claude):
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    if "--links-only" not in sys.argv:
        for src in sources():
            rel = str(src.relative_to(ROOT))
            dst = EN / rel
            digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
            if cache.get(rel) == digest or locked(dst):
                print(f"skip  {rel}")
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            translate_file(src, dst, tr)
            cache[rel] = digest
            print(f"done  {rel}")
        CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False) + "\n")
    for p in EN.rglob("*"):
        if p.suffix in (".qmd", ".md") and "_site" not in p.parts:
            fix_links(p)


if __name__ == "__main__":
    main()

"""books/_books.yml 로 Book 메뉴(한·영)와 책 목록 페이지(books/index.qmd)를 만든다.

python tools/books.py

- 한국어 메뉴: 시리즈 이름을 소제목으로, 그 아래 웹에 올린 책(slug 있음)을 권 순서로 놓는다
- 영어 메뉴: title_en 이 있고 en/books/<slug>/index.qmd 가 있는 책만 놓는다
- books/index.qmd: 시리즈별 묶음으로 카드를 만든다. 영어판은 번역 워크플로가 만든다
"""
import html
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "books" / "_books.yml"


def load():
    data = yaml.safe_load(CATALOG.read_text()) or {}
    data.setdefault("series", [])
    data.setdefault("books", [])
    return data


def save(data):
    """항목을 고친 뒤 저장한다. 머리 주석은 그대로 둔다."""
    head = "".join(l for l in CATALOG.read_text().splitlines(True) if l.startswith("#"))
    body = yaml.safe_dump({"series": data["series"], "books": data["books"]},
                          allow_unicode=True, sort_keys=False, width=1000)
    CATALOG.write_text(head + "\n" + body)


def groups(data):
    """[(시리즈 dict 또는 None, [책...]), ...] 시리즈 순서대로, 단권은 맨 뒤."""
    out = []
    for s in data["series"]:
        books = sorted((b for b in data["books"] if b.get("series") == s["id"]),
                       key=lambda b: b.get("volume", 999))
        books and out.append((s, books))
    alone = [b for b in data["books"] if not b.get("series")]
    alone and out.append((None, alone))
    return out


def vol_label(s, b, en=False):
    if not s:
        return ""
    if en:
        return f"{s.get('title_en', s['title'])}, Vol. {b['volume']}" if "volume" in b else s.get("title_en", s["title"])
    return f"{s['title']} {b['volume']}권" if "volume" in b else s["title"]


# ── 메뉴 ──
def menu(data, en=False):
    items = [{"href": "books/index.qmd", "text": "All books" if en else "전체 책"}]
    for s, books in groups(data):
        web = [b for b in books if b.get("slug")]
        if en:
            web = [b for b in web if b.get("title_en") and (ROOT / "en" / "books" / b["slug"] / "index.qmd").exists()]
        if not web:
            continue
        items.append({"text": "---"})
        head = (s.get("title_en", s["title"]) if en else s["title"]) if s else ("Books" if en else "단권")
        items.append({"text": head})
        for b in web:
            t = b["title_en"] if en else b["title"]
            if s and "volume" in b:
                t = f"Vol. {b['volume']} · {t}" if en else f"{b['volume']}권 · {t}"
            items.append({"href": f"books/{b['slug']}/index.qmd", "text": t})
    return items


def replace_block(text, start, value):
    """start 번째 줄(`key:`) 아래 블록을 value 의 YAML 로 바꾼다. 나머지 줄은 그대로 둔다.
    블록은 더 깊이 들여쓴 줄과, 같은 깊이의 `- ` 줄(들여쓰지 않은 목록)까지다."""
    lines = text.splitlines(True)
    ind = len(lines[start]) - len(lines[start].lstrip())

    def inside(l):
        d = len(l) - len(l.lstrip())
        return not l.strip() or d > ind or (d == ind and l.lstrip().startswith("- "))

    end = start + 1
    while end < len(lines) and inside(lines[end]):
        end += 1
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    pad = " " * (ind + 2)
    body = yaml.safe_dump(value, allow_unicode=True, sort_keys=False, width=1000)
    return "".join(lines[:start + 1] + [pad + l + "\n" for l in body.splitlines()] + lines[end:])


def set_menu(cfg_path, items):
    """navbar 의 Book 메뉴 블록만 바꾼다."""
    text = cfg_path.read_text()
    lines = text.splitlines(True)
    book = next(i for i, l in enumerate(lines) if re.match(r"\s*- text:\s*[\"']?Book[\"']?\s*$", l))
    start = next(i for i in range(book + 1, len(lines)) if lines[i].strip() == "menu:")
    new = replace_block(text, start, items)
    if new == text:
        return False
    cfg_path.write_text(new)
    return True


# ── 책 목록 페이지 ──
def card(s, b):
    """이미지 없는 책 카드: 권 번호를 크게 쓰고 상태 배지, 제목, 소개, 태그를 놓는다."""
    e = html.escape
    tag, attrs = ("a", f' href="{e(b["slug"])}/index.html"') if b.get("slug") else ("div", "")
    cls = "bk-card" + (" is-live" if b.get("slug") else "") + (" is-soon" if b.get("soon") else "")
    vol = f'<span class="bk-vol">{b["volume"]:02d}</span>' if s and "volume" in b else '<span class="bk-vol"></span>'
    status = f'<span class="bk-status">{e(b["status"])}</span>' if b.get("status") else ""
    lines = [f'    <{tag} class="{cls}"{attrs}>',
             f'      <div class="bk-top">{vol}{status}</div>',
             f'      <div class="bk-title">{e(b["title"])}</div>']
    b.get("desc") and lines.append(f'      <p class="bk-desc">{e(b["desc"])}</p>')
    if b.get("tags"):
        chips = "".join(f"<span>{e(x.strip())}</span>" for x in b["tags"].split("·") if x.strip())
        lines.append(f'      <div class="bk-tags">{chips}</div>')
    b.get("slug") and lines.append('      <div class="bk-cta">웹에서 읽기 →</div>')
    lines.append(f"    </{tag}>")
    return "\n".join(lines)


def index_page(data):
    sections = []
    for s, books in groups(data):
        head = s["title"] if s else "단권"
        cards = "\n".join(card(s, b) for b in books)
        sections.append(f'<section class="home-section narrow">\n'
                        f'  <div class="sec-head"><h2>{html.escape(head)}</h2></div>\n'
                        f'  <div class="bk-grid">\n{cards}\n  </div>\n</section>')
    return ('---\ntitle: ""\npagetitle: "Book"\npage-layout: full\ntoc: false\n'
            'title-block-style: none\nsidebar: false\n---\n\n'
            '<!-- tools/books.py 가 books/_books.yml 로 만든다. 직접 고치지 않는다. -->\n\n'
            '```{=html}\n'
            '<section class="page-head">\n  <div class="h1">Book</div>\n'
            '  <p>장 단위로 공개한다. 실습 노트북은 실행 결과가 저장된 채로 게시된다.</p>\n</section>\n\n'
            + "\n\n".join(sections) + "\n```\n")


def write_if_changed(path, text):
    if path.exists() and path.read_text() == text:
        return False
    path.write_text(text)
    return True


def main():
    data = load()
    changed = [p for p, ok in [
        ("_quarto.yml", set_menu(ROOT / "_quarto.yml", menu(data))),
        ("en/_quarto.yml", set_menu(ROOT / "en" / "_quarto.yml", menu(data, en=True))),
        ("books/index.qmd", write_if_changed(ROOT / "books" / "index.qmd", index_page(data))),
    ] if ok]
    print("갱신: " + ", ".join(changed) if changed else "바뀐 것 없음")


if __name__ == "__main__":
    main()

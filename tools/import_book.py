"""책 원고와 실습 노트북을 사이트로 가져온다.

예)
  # Google Docs(파일 > 다운로드 > .docx) 또는 Word 원고 한 파일
  python tools/import_book.py sim2real --title "Physical AI 핸즈온 Sim2Real" \
      --docx sources/sim2real.docx --chapter-level 2

  # 장별 파일 폴더 (bookforge/redbook 의 장별 .html, .md, .docx)
  python tools/import_book.py vla --title "핸즈온 VLA" --chapters ~/books/vla/docs

  # 노트북: 로컬 폴더 또는 GitHub 레포 (원고와 함께 또는 따로)
  python tools/import_book.py sim2real --notebooks ~/books/sim2real/jupyter
  python tools/import_book.py sim2real --notebooks https://github.com/no-wave/sim2real

결과
  books/<slug>/index.qmd        표지 (원고 첫 장 앞부분 + 목차)
  books/<slug>/chNN.qmd         장 (front matter 에 제목)
  books/<slug>/media/           원고 속 그림
  books/<slug>/nbNN_*.ipynb     노트북 (실행 결과 그대로)
  _quarto.yml                   Book 메뉴와 책 사이드바를 갱신 (장 뒤에 같은 번호의 노트북)

--chapter-level: 장 제목의 제목 수준. 부(Part)가 제목1, 장이 제목2 이면 2.
"""
import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import nbformat
import yaml

ROOT = Path(__file__).resolve().parent.parent
HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*(\{[^}]*\})?\s*$")
FENCE = re.compile(r"^(```|~~~)")


def pandoc(src, cwd):
    out = subprocess.run(
        ["quarto", "pandoc", str(src), "-t",
         "markdown-simple_tables-multiline_tables-grid_tables-raw_attribute",
         "--wrap=none", "--extract-media=.", "-L", str(ROOT / "tools" / "code_default.lua")],
        cwd=cwd, capture_output=True, text=True, check=True)
    return out.stdout


def split(md, level):
    """제목 수준으로 부·장을 나눈다. 장 아래 제목은 ## 부터 시작하게 끌어올린다."""
    pre, chapters, part, fenced = [], [], None, False
    for line in md.splitlines():
        fenced ^= bool(FENCE.match(line))
        m = None if fenced else HEAD.match(line)
        n = len(m[1]) if m else 0
        if m and n == level - 1:
            part = m[2]
            continue
        if m and n == level:
            chapters.append({"title": m[2], "part": part, "body": []})
            continue
        if m and n > level:
            line = "#" * (n - level + 1) + " " + m[2]
        (chapters[-1]["body"] if chapters else pre).append(line)
    return "\n".join(pre).strip(), chapters


def chapter_no(title, i):
    """제목의 '3장' / 'Chapter 3' 을 장 번호로 쓴다. 없으면 순서."""
    m = re.search(r"(\d+)\s*장|[Cc]hapter\s+(\d+)", title)
    return int(m[1] or m[2]) if m else i


def write_chapter(path, title, body):
    fm = yaml.safe_dump({"title": title}, allow_unicode=True).strip()
    path.write_text(f"---\n{fm}\n---\n\n{body.strip()}\n")


def import_docx(book, docx, level):
    pre, chapters = split(pandoc(docx.resolve(), book), level)
    out = []
    for i, ch in enumerate(chapters, 1):
        name = f"ch{chapter_no(ch['title'], i):02d}.qmd"
        write_chapter(book / name, ch["title"], "\n".join(ch["body"]))
        out.append((name, ch["part"]))
    return pre, out


def import_chapter_files(book, folder):
    files = sorted(p for p in folder.iterdir() if p.suffix in (".html", ".md", ".docx"))
    out = []
    for i, f in enumerate(files, 1):
        _, chs = split(pandoc(f.resolve(), book), 1)
        body = "\n".join(l for c in chs[1:] for l in ["# " + c["title"], *c["body"]])
        name = f"ch{chapter_no(chs[0]['title'], i):02d}.qmd"
        write_chapter(book / name, chs[0]["title"], "\n".join(chs[0]["body"]) + "\n" + body)
        out.append((name, None))
    return "", out


def import_notebooks(book, src):
    tmp = None
    if src.startswith(("http://", "https://", "git@")):
        tmp = tempfile.mkdtemp()
        subprocess.run(["git", "clone", "--depth", "1", src, tmp], check=True)
        src = tmp
    nbs = sorted(p for p in Path(src).expanduser().rglob("*.ipynb") if ".ipynb_checkpoints" not in p.parts)
    for nb in nbs:
        shutil.copy2(nb, book / nb.name)
        saved = any(c.get("outputs") for c in nbformat.read(nb, 4).cells if c.cell_type == "code")
        print(f"  {nb.name}" + ("" if saved else "  ← 실행 결과가 저장되지 않았다. 실행 후 저장해야 결과가 보인다"))
    tmp and shutil.rmtree(tmp)
    return [nb.name for nb in nbs]


def num(name):
    m = re.search(r"\d+", name)
    return int(m[0]) if m else 999


def sidebar(slug, title, book):
    """장(chNN.qmd) 뒤에 같은 번호의 노트북을 붙이고, 부 제목이 있으면 섹션으로 묶는다."""
    parts = yaml.safe_load((book / "_parts.yml").read_text()) if (book / "_parts.yml").exists() else {}
    chapters = sorted(book.glob("ch*.qmd"))
    nbs = sorted(book.glob("*.ipynb"))
    contents, sections = [f"books/{slug}/index.qmd"], {}
    for ch in chapters:
        items = [f"books/{slug}/{ch.name}"] + [f"books/{slug}/{nb.name}" for nb in nbs if num(nb.name) == num(ch.name)]
        part = parts.get(ch.name)
        part and sections.setdefault(part, {"section": part, "contents": []})["contents"].extend(items)
        part and sections[part] not in contents and contents.append(sections[part])
        part or contents.extend(items)
    rest = [f"books/{slug}/{nb.name}" for nb in nbs if num(nb.name) not in {num(c.name) for c in chapters}]
    rest and contents.append({"section": "실습 노트북", "contents": rest})
    return {"id": slug, "title": title, "style": "docked", "contents": contents}


def update_config(slug, title, book):
    cfg_path = ROOT / "_quarto.yml"
    cfg = yaml.safe_load(cfg_path.read_text())
    site = cfg["website"]
    site["sidebar"] = [s for s in site.get("sidebar", []) if s["id"] != slug] + [sidebar(slug, title, book)]
    menu = next(i for i in site["navbar"]["left"] if i.get("text") == "Book")["menu"]
    href = f"books/{slug}/index.qmd"
    any(i.get("href") == href for i in menu) or menu.append({"href": href, "text": title})
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=1000))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="책 폴더 이름 (영문 소문자, 예: sim2real)")
    ap.add_argument("--title", help="책 제목 (처음 가져올 때 필요)")
    ap.add_argument("--docx", type=Path, help="원고 한 파일 (.docx)")
    ap.add_argument("--chapter-level", type=int, default=1)
    ap.add_argument("--chapters", type=Path, help="장별 파일 폴더 (.html/.md/.docx)")
    ap.add_argument("--notebooks", help="노트북 폴더 또는 GitHub 레포 주소")
    a = ap.parse_args()

    book = ROOT / "books" / a.slug
    book.mkdir(parents=True, exist_ok=True)
    index = book / "index.qmd"
    title = a.title or yaml.safe_load(index.read_text().split("---")[1])["title"]

    if a.docx or a.chapters:
        for old in book.glob("ch*.qmd"):
            old.unlink()
        pre, chs = import_docx(book, a.docx, a.chapter_level) if a.docx else import_chapter_files(book, a.chapters.expanduser())
        (book / "_parts.yml").write_text(yaml.safe_dump({c: p for c, p in chs if p}, allow_unicode=True))
        toc = "\n".join(f"- [{yaml.safe_load((book / c).read_text().split('---')[1])['title']}]({c})" for c, _ in chs)
        write_chapter(index, title, f"{pre}\n\n## 목차\n\n{toc}")
        print(f"장 {len(chs)}개 → books/{a.slug}/")
    if a.notebooks:
        print("노트북:")
        import_notebooks(book, a.notebooks)
    update_config(a.slug, title, book)
    print("_quarto.yml 의 Book 메뉴와 사이드바를 갱신했다. books/index.qmd 와 홈의 책 카드는 직접 추가한다.")


if __name__ == "__main__":
    main()

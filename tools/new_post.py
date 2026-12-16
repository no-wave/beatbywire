"""Word(.docx)·마크다운(.md)·HTML(.html) 원고를 블로그 글 하나로 가져온다.

예)
  python tools/new_post.py sources/blog/friction-test.docx --categories sim2real,mujoco
  python tools/new_post.py sources/blog/friction-test.md --slug friction-test --date 2026-12-09

  # 글 폴더에 Word 를 직접 넣었으면 그 자리에서 바꾼다 (날짜·slug 는 폴더 이름에서)
  python tools/new_post.py blog/posts/2026-12-09-llmd-routing/원고.docx --masthead

결과
  blog/posts/<날짜>-<slug>/index.md   front matter(title·description·date·categories·image) + 본문
  blog/posts/<날짜>-<slug>/media/     원고 속 그림

- title: --title → 원고 front matter → 원고의 첫 제목(# ...) → 파일 이름. 첫 제목을 제목으로 쓰면 본문에서 뺀다
- date: --date → front matter → 오늘.  slug: --slug → 파일 이름(영문·숫자만 남긴다)
- categories·description·image: 옵션이 front matter 보다 앞선다
- md 원고의 로컬 그림은 media/ 로 복사하고 경로를 고친다. 웹 주소 그림은 그대로 둔다
- 같은 폴더가 이미 있으면 멈춘다. 덮어쓰려면 --force (폴더 안 원고는 index.md·media/ 만 다시 만든다)
- Word 의 한 칸짜리 표 가운데 고정폭 글꼴(Consolas·D2Coding 등)로 쓴 것은 코드블럭으로 바꾼다.
  들여쓰기는 Word 원본에서 그대로 가져온다 (pandoc 은 문단 앞 공백을 지운다)
- --masthead: 뉴스레터 머리말(브랜드 줄·제목·부제·「작성:」 줄)을 title·description 으로 옮기고 본문에서 뺀다
"""
import argparse
import datetime as dt
import html
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "blog" / "posts"
HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*(\{[^}]*\})?\s*$")
FENCE = re.compile(r"^(```|~~~)")
MD_IMG = re.compile(r"(!\[[^\]]*\]\()([^)\s]+)((?:\s+\"[^\"]*\")?\))")
HTML_IMG = re.compile(r"(<img\b[^>]*?\bsrc=\")([^\"]+)(\")")


def split_front(text):
    """('---' front matter dict, 본문)."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    return (yaml.safe_load(m[1]) or {}, text[m.end():]) if m else ({}, text)


def convert(src, post):
    """docx/html → (문서 제목, 마크다운). docx 그림은 post/media/ 로 빠지고,
    html 그림은 원래 상대 경로 그대로 남아 copy_images 가 옮긴다."""
    docx = src.suffix.lower() == ".docx"
    out = subprocess.run(
        ["quarto", "pandoc", str(src.resolve()), "-s", "-t",
         "markdown-simple_tables-multiline_tables-grid_tables-raw_attribute-native_divs-native_spans",
         "--wrap=none", "-L", str(ROOT / "tools" / "code_default.lua")]
        + (["--extract-media=."] if docx else []),
        cwd=post, capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"{src.suffix} 변환 실패:\n{out.stderr}")
    meta, body = split_front(out.stdout)
    # Word 가 붙인 인치 단위 그림 크기는 화면 폭을 넘기므로 뺀다 (CSS 가 폭에 맞춘다)
    body = re.sub(r'\{width="[\d.]+in"(?: height="[\d.]+in")?\}', "", body)
    return meta.get("title"), body


def copy_images(body, src_dir, post):
    """md 본문의 로컬 그림을 media/ 로 복사하고 경로를 media/<이름> 으로 바꾼다."""
    def fix(m):
        url = m[2]
        if re.match(r"^(https?:|data:|/)", url):
            return m[0]
        f = (src_dir / url).resolve()
        # 원고 폴더에 없는 media/ 경로는 이미 글 폴더에 있는 그림으로 본다
        if url.startswith("media/") and (not f.exists() or src_dir.resolve() == post.resolve()):
            return m[0]
        if not f.exists():
            print(f"  그림을 찾지 못했다: {url}")
            return m[0]
        (post / "media").mkdir(exist_ok=True)
        shutil.copy2(f, post / "media" / f.name)
        return m[1] + f"media/{f.name}" + m[3]
    return HTML_IMG.sub(fix, MD_IMG.sub(fix, body))


def take_title(body):
    """본문의 첫 제목을 꺼낸다. 제목 앞에 글이 있으면 꺼내지 않는다."""
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        m = HEAD.match(line)
        if m:
            return re.sub(r"[*_`]", "", m[2]).strip(), "\n".join(lines[:i] + lines[i + 1:])
        return None, body
    return None, body


def lift_headings(body):
    """글 제목이 따로 있으니 본문 제목은 ## 부터 시작하게 한 단계씩 내린다."""
    fenced, levels = False, []
    for line in body.splitlines():
        fenced ^= bool(FENCE.match(line))
        m = None if fenced else HEAD.match(line)
        m and levels.append(len(m[1]))
    if not levels or min(levels) >= 2:
        return body
    shift, out, fenced = 2 - min(levels), [], False
    for line in body.splitlines():
        fenced ^= bool(FENCE.match(line))
        m = None if fenced else HEAD.match(line)
        out.append("#" * min(6, len(m[1]) + shift) + line[len(m[1]):] if m else line)
    return "\n".join(out)


def strip_heading_marks(body):
    """제목 줄의 **굵게** 표시를 걷고, 글자가 없는 제목 줄은 지운다."""
    out, fenced = [], False
    for line in body.splitlines():
        fenced ^= bool(FENCE.match(line))
        m = None if fenced else HEAD.match(line)
        if m:
            text = re.sub(r"\*\*(.*?)\*\*", r"\1", m[2]).strip()
            if not text.strip("* "):
                continue
            line = f"{m[1]} {text}" + (f" {m[3]}" if m[3] else "")
        out.append(line)
    return "\n".join(out)


def plain(md):
    """머리말 한 문단의 마크다운 표시를 걷어 한 줄 글로 만든다."""
    md = re.sub(r"\\\n", ": ", md.strip())          # 줄바꿈(\) 은 「: 」 로 잇는다
    md = re.sub(r"[*_`]", "", md).replace("\\", "")
    return re.sub(r"\s+", " ", md).strip()


def take_masthead(body, limit=100):
    """첫 제목 전의 짧은 문단들(브랜드·제목·부제·작성 줄)을 (title, description, 나머지 본문) 으로 나눈다."""
    paras = re.split(r"\n\s*\n", body.strip())
    head, i = [], 0
    while i < len(paras) and not HEAD.match(paras[i]) and len(plain(paras[i])) <= limit:
        head.append(paras[i])
        i += 1
    short = [plain(p) for p in head if not re.match(r"^\W*작성", plain(p))]
    short = [s for s in short if s]
    if len(short) >= 3:
        short = short[1:]  # 맨 앞은 브랜드 줄
    title = short[0] if short else None
    desc = short[1] if len(short) > 1 else None
    return title, desc, "\n\n".join(paras[i:])


MONO = re.compile(r"coding|consol|courier|mono|menlo|code", re.I)


def docx_code_cells(docx):
    """Word 의 한 칸짜리 표 중 고정폭 글꼴 상자를 [줄, ...] 목록으로 돌려준다 (앞 공백 그대로)."""
    xml = zipfile.ZipFile(docx).read("word/document.xml").decode()
    cells = []
    for tbl in re.findall(r"<w:tbl>.*?</w:tbl>", xml, re.S):
        tcs = re.findall(r"<w:tc>.*?</w:tc>", tbl, re.S)
        if len(tcs) != 1:
            continue
        runs = [r for r in re.findall(r"<w:r[ >].*?</w:r>", tcs[0], re.S) if "<w:t" in r]
        mono = sum(bool(re.search(r'w:rFonts [^>]*w:ascii="[^"]*(?:coding|consol|courier|mono|menlo|code)', r, re.I))
                   for r in runs)
        if not runs or mono / len(runs) < 0.6:
            continue
        lines = []
        for para in re.findall(r"<w:p[ >].*?</w:p>", tcs[0], re.S):
            text = ""
            for tok in re.findall(r"<w:t[^>]*>[^<]*</w:t>|<w:tab/>|<w:br/>", para):
                text += "\t" if tok == "<w:tab/>" else "\n" if tok == "<w:br/>" else html.unescape(re.sub(r"<[^>]+>", "", tok))
            lines.extend(text.split("\n"))
        cells.append(lines)
    return cells


def guess_lang(lines):
    body = [l for l in lines if l.strip() and not l.strip().startswith("#")]
    code = "\n".join(re.sub(r"\s#.*$", "", l) for l in body)
    if body and body[0].lstrip().startswith(("{", "[")):
        return "json"
    if re.search(r"^\s*(from \w[\w.]* import|import \w|def \w|class \w|print\(|return\b|with \w)", code, re.M):
        return "python"
    if re.search(r"[가-힣]", code):
        return "text"
    if body and all(re.match(r"^\s*[\w.-]+:(\s|$)", l) or l.startswith(" ") for l in body):
        return "yaml"
    if re.search(r"^\s*(pip|git|cd|export|mkdir|ln|vllm|hf|claude|kubectl|helm|curl|python|\./|\w+=)", code, re.M):
        return "bash"
    return "text"


def squash(s):
    return re.sub(r"\s+", "", s).replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")


def code_tables(body, cells):
    """마크다운 속 한 칸짜리 HTML 표가 Word 의 코드 상자와 같은 글이면 코드블럭으로 바꾼다."""
    keys = {squash("".join(c)): c for c in cells}

    def fix(m):
        if m[0].count("<col ") != 1:
            return m[0]
        text = "".join(html.unescape(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<p>(.*?)</p>", m[0], re.S))
        lines = keys.get(squash(text))
        if not lines:
            return m[0]
        while lines and not lines[-1].strip():
            lines = lines[:-1]
        return f"```{guess_lang(lines)}\n" + "\n".join(l.rstrip() for l in lines) + "\n```"
    return re.sub(r"<table>.*?</table>", fix, body, flags=re.S)


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path, help="원고 (.docx, .md, .html)")
    ap.add_argument("--title")
    ap.add_argument("--description", help="목록 카드에 나오는 한 줄 요약")
    ap.add_argument("--date", help="YYYY-MM-DD (기본: 오늘)")
    ap.add_argument("--categories", help="쉼표로 구분 (예: sim2real,mujoco)")
    ap.add_argument("--slug", help="폴더 이름의 영문 부분 (기본: 파일 이름)")
    ap.add_argument("--image", type=Path, help="목록 카드 그림 (media/ 로 복사)")
    ap.add_argument("--force", action="store_true", help="같은 폴더가 있으면 덮어쓴다")
    ap.add_argument("--masthead", action="store_true", help="뉴스레터 머리말을 title·description 으로 옮긴다")
    a = ap.parse_args()

    src = a.src.expanduser()
    if not src.exists() or src.suffix.lower() not in (".docx", ".md", ".html", ".htm"):
        sys.exit(f"원고를 찾지 못했거나 .docx/.md/.html 이 아니다: {src}")

    fm, body = split_front(src.read_text()) if src.suffix.lower() == ".md" else ({}, None)
    here = re.match(r"(\d{4}-\d{2}-\d{2})-(.+)$", src.resolve().parent.name)
    if src.resolve().parent.parent == POSTS.resolve() and here:
        # 글 폴더 안의 원고: 그 폴더에 index.md 를 만든다
        post = src.resolve().parent
        date = dt.date.fromisoformat(a.date or here[1])
        if (post / "index.md").exists() and src.name != "index.md":
            if not a.force:
                sys.exit(f"{(post / 'index.md').relative_to(ROOT)} 가 이미 있다. 덮어쓰려면 --force")
            (post / "index.md").unlink()
            shutil.rmtree(post / "media", ignore_errors=True)
    else:
        date = dt.date.fromisoformat(str(a.date or fm.get("date") or dt.date.today()))
        slug = a.slug or slugify(src.stem)
        if not slug:
            sys.exit("파일 이름에서 영문 slug 를 만들 수 없다. --slug 로 준다 (예: --slug friction-test)")
        post = POSTS / f"{date}-{slug}"
        if post.exists():
            if not a.force:
                sys.exit(f"{post.relative_to(ROOT)} 가 이미 있다. 덮어쓰려면 --force")
            shutil.rmtree(post)
        post.mkdir(parents=True)

    if body is None:
        doc_title, body = convert(src, post)
        doc_title and fm.setdefault("title", doc_title)
        if src.suffix.lower() == ".docx":
            body = code_tables(body, docx_code_cells(src))
    if src.suffix.lower() != ".docx":
        body = copy_images(body, src.parent, post)

    if a.masthead:
        m_title, m_desc, body = take_masthead(body)
        m_title and fm.update(title=m_title)
        m_desc and fm.setdefault("description", m_desc)
    body = strip_heading_marks(body)
    title = a.title or fm.get("title")
    first, rest = take_title(body)
    if first and (not title or first == title):
        title, body = title or first, rest
    title = title or src.stem
    body = lift_headings(body).strip()

    meta = {"title": title}
    desc = a.description or fm.get("description")
    desc and meta.update(description=desc)
    meta["date"] = date
    cats = [c.strip() for c in a.categories.split(",") if c.strip()] if a.categories else fm.get("categories")
    cats and meta.update(categories=cats)
    image = fm.get("image")
    if a.image:
        (post / "media").mkdir(exist_ok=True)
        shutil.copy2(a.image.expanduser(), post / "media" / a.image.name)
        image = f"media/{a.image.name}"
    image and meta.update(image=image)
    # 원고 front matter 의 다른 키(예: draft)는 그대로 이어받는다
    meta |= {k: v for k, v in fm.items() if k not in meta}

    head = "".join(
        f"{k}: [{', '.join(map(str, v))}]\n" if isinstance(v, list)
        else yaml.safe_dump({k: v}, allow_unicode=True, width=1000) for k, v in meta.items())
    (post / "index.md").write_text(f"---\n{head}---\n\n{body}\n")

    print(f"글을 만들었다: {(post / 'index.md').relative_to(ROOT)}")
    print(f"  제목: {title}")
    media = sorted((post / "media").rglob("*.*")) if (post / "media").exists() else []
    media and print(f"  그림 {len(media)}개 → media/")
    desc or print("  description 이 없다. 목록 카드의 요약 문구가 비게 되니 front matter 에 채워 두자")
    cats or print("  categories 가 없다. --categories 로 주거나 front matter 에 채워 두자")


if __name__ == "__main__":
    main()

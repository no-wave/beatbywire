"""Word(.docx)·마크다운(.md)·HTML(.html) 원고를 블로그 글 하나로 가져온다.

예)
  python tools/new_post.py sources/blog/friction-test.docx --categories sim2real,mujoco
  python tools/new_post.py sources/blog/friction-test.md --slug friction-test --date 2026-12-09

결과
  blog/posts/<날짜>-<slug>/index.md   front matter(title·description·date·categories·image) + 본문
  blog/posts/<날짜>-<slug>/media/     원고 속 그림

- title: --title → 원고 front matter → 원고의 첫 제목(# ...) → 파일 이름. 첫 제목을 제목으로 쓰면 본문에서 뺀다
- date: --date → front matter → 오늘.  slug: --slug → 파일 이름(영문·숫자만 남긴다)
- categories·description·image: 옵션이 front matter 보다 앞선다
- md 원고의 로컬 그림은 media/ 로 복사하고 경로를 고친다. 웹 주소 그림은 그대로 둔다
- 같은 폴더가 이미 있으면 멈춘다. 덮어쓰려면 --force
"""
import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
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
        if re.match(r"^(https?:|data:|/)", url) or url.startswith("media/"):
            return m[0]
        f = (src_dir / url).resolve()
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
    a = ap.parse_args()

    src = a.src.expanduser()
    if not src.exists() or src.suffix.lower() not in (".docx", ".md", ".html", ".htm"):
        sys.exit(f"원고를 찾지 못했거나 .docx/.md/.html 이 아니다: {src}")

    fm, body = split_front(src.read_text()) if src.suffix.lower() == ".md" else ({}, None)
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
    if src.suffix.lower() != ".docx":
        body = copy_images(body, src.parent, post)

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

    head = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=1000, default_flow_style=None)
    (post / "index.md").write_text(f"---\n{head}---\n\n{body}\n")

    print(f"글을 만들었다: {(post / 'index.md').relative_to(ROOT)}")
    print(f"  제목: {title}")
    media = sorted((post / "media").rglob("*.*")) if (post / "media").exists() else []
    media and print(f"  그림 {len(media)}개 → media/")
    desc or print("  description 이 없다. 목록 카드의 요약 문구가 비게 되니 front matter 에 채워 두자")
    cats or print("  categories 가 없다. --categories 로 주거나 front matter 에 채워 두자")


if __name__ == "__main__":
    main()

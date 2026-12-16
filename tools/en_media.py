"""영어판 빌드 뒤에 한국어 원본의 그림 폴더(media/)를 _site/en/ 아래 같은 자리로 복사한다.

영어판은 번역한 본문(index.md·*.qmd)만 en/ 에 두고 그림은 두지 않는다.
본문은 media/... 상대 경로를 그대로 쓰므로, 빌드 결과에 그림을 채워 넣어야 깨지지 않는다.

en/_quarto.yml 의 post-render 로 실행된다 (작업 폴더는 en/).
직접 실행해도 된다: python tools/en_media.py
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EN = ROOT / "en"
OUT = ROOT / "_site" / "en"


def main():
    n = 0
    # 영어판에 있는 글·책 폴더마다 한국어 원본의 media/ 를 찾는다
    dirs = {p.parent.relative_to(EN) for p in EN.rglob("*")
            if p.suffix in (".md", ".qmd", ".ipynb") and not p.name.startswith("_")}
    for rel in sorted(dirs):
        src = ROOT / rel / "media"
        if not src.is_dir():
            continue
        dst = OUT / rel / "media"
        if not dst.parent.is_dir():
            continue  # 이번 빌드에 없는 페이지
        shutil.copytree(src, dst, dirs_exist_ok=True)
        n += 1
    print(f"en_media: 그림 폴더 {n}개를 _site/en 으로 복사했다")


if __name__ == "__main__":
    main()

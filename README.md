# beat by wire 사이트 (Quarto)

상단 메뉴(소개 · Book · 블로그), 책별 챕터 사이드바, 블로그 목록으로 구성한 Quarto website 프로젝트다.

## 구조

```
_quarto.yml               상단 메뉴, 책별 사이드바, 테마
index.qmd                 홈
about.qmd                 소개
books/index.qmd           책 목록
books/<책>/               장별 .qmd/.md 와 실습 .ipynb
blog/index.qmd            글 목록 (날짜순, 카테고리 필터, RSS)
blog/posts/<날짜-제목>/   글 하나 = 폴더 하나
assets/*.scss             색(light·dark)과 레이아웃(common)
.github/workflows/        push 하면 빌드해서 gh-pages 로 배포
```

## 로컬 미리보기

```bash
pip install quarto-cli      # 또는 quarto.org 에서 설치
quarto preview
```

## 처음 배포할 때 (한 번만)

`CLAUDE.md` 의 "처음 한 번" 순서를 따른다. Claude Code Desktop 에서 이 폴더를 열고 "CLAUDE.md 대로 첫 배포해줘" 라고 하면 함께 진행한다.
이후로는 main 에 push 할 때마다 Actions 가 자동으로 다시 배포한다.

## 책 추가 (Google Docs / Word + 노트북)

```bash
# 원고: Google Docs 는 파일 > 다운로드 > .docx 로 받아 sources/ 아래 책 폴더에 둔다
python tools/import_book.py sim2real --title "Physical AI 핸즈온 Sim2Real" \
    --docx sources/physical-ai/03-sim2real/sim2real.docx --chapter-level 2 \
    --notebooks https://github.com/no-wave/<노트북 레포>    # 또는 로컬 폴더
```

원고 폴더는 책마다 하나씩 만든다.

```
sources/physical-ai/03-sim2real/   시리즈 책: <시리즈 id>/<권 번호>-<slug>
sources/robot-notes/               단권 책: <slug>
```

- 시리즈 경로에서 시리즈와 권 번호를 읽어 `books/_books.yml` 에 적는다. 경로와 다르게 주려면 `--series`, `--volume` 을 쓴다.
- 사이트에는 시리즈와 상관없이 `books/<slug>/` 로 들어간다. 시리즈를 바꿔도 책 주소는 그대로다.
- Book 메뉴는 시리즈 이름을 소제목으로 묶고 권 순서로 놓는다. 책 목록 페이지(`books/index.qmd`)도 시리즈별 카드로 다시 만든다.
- 웹에 올리지 않은 책(출간 완료·준비 중)도 `books/_books.yml` 에 넣으면 링크 없는 카드로 보인다. 같은 시리즈·권 번호의 책을 가져오면 그 카드를 이어받는다.
- 카드 문구(`status`, `desc`, `tags`)와 영어 제목(`title_en`)은 `books/_books.yml` 에서 고치고 `python tools/books.py` 를 실행한다.

- 제목1(또는 `--chapter-level` 수준) 마다 장 하나(`chNN.qmd`)로 나눈다. 장 제목의 "N장"을 파일 번호로 쓴다.
- 부(장보다 한 단계 위 제목)는 사이드바 섹션이 된다. 그림은 `media/` 로, 수식은 LaTeX 로 바뀐다.
- 노트북은 실행 결과 그대로 복사하고, 같은 번호의 장 바로 뒤에 붙인다 (`nb03_*.ipynb` → 3장 뒤).
- 책 사이드바, Book 메뉴(한·영), 책 목록 카드는 자동으로 갱신된다. 홈의 시리즈 카드만 직접 고친다.
- 장별 파일 폴더(.html/.md/.docx)는 `--chapters <폴더>` 로 가져온다.
- Claude Code 에서는 `/import-book` 명령으로 이 과정을 한 번에 진행한다.

## 블로그 글 추가

글 하나 = 폴더 하나(`blog/posts/YYYY-MM-DD-slug/index.md` + `media/`)다. 원고는 `sources/blog/` 에 두고 가져온다.

```bash
python tools/new_post.py sources/blog/friction-test.docx --categories sim2real,mujoco \
    --description "마찰 한계의 20% 힘만 줘도 물체가 기어간다"
```

- 원고: Word(.docx), 마크다운(.md), HTML(.html). 권장 순서는 md → docx → html 이다 (html 은 인라인 스타일이 따라온다).
- 제목은 `--title` → 원고 front matter → Word 「제목」 스타일·HTML `<title>` → 원고 첫 제목 → 파일 이름 순으로 정한다. 첫 제목을 쓰면 본문에서 빼고, 본문 제목은 `##` 부터 시작하게 맞춘다.
- 날짜는 `--date`(기본 오늘), 폴더 이름은 `--slug`(기본 파일 이름의 영문·숫자)로 바꾼다. 한글 파일 이름이면 `--slug` 를 준다.
- 그림은 `media/` 로 옮긴다. 목록 카드 그림은 `--image` 로 준다.
- front matter: `title`, `description`(목록 카드 요약), `date`, `categories`(첫 값이 카드 배지·주제 필터), `image`(선택).

## 노트북 규칙

노트북은 **실행 결과를 저장한 채로 커밋**한다. 사이트 빌드에서는 다시 실행하지 않는다.

## 디자인 파일

- `assets/light.scss`, `assets/dark.scss` : 모드별 색 (테마 색 `$theme` 은 두 파일에서 같게 둔다)
- `assets/common.scss` : 두 모드가 함께 쓰는 상단 바, 사이드바, 카드 레이아웃
- 라이트/다크: 첫 방문은 OS 설정을 따르고, 상단 토글로 바꾸면 그 선택을 기억한다
- `blog/post-feed.ejs` : 블로그 목록 (왼쪽 전체 게시글·최신·주제, 가운데 큰 배너 목록)
- `blog/post-mini.ejs` : 홈의 최근 글 카드
- 글에 `image:` 를 넣으면 배너 자리에 그 그림이 나오고, 없으면 테마 색 그라데이션이 자동으로 들어간다.

## 영어판 (AI 번역)

한국어로만 쓰면 영어판은 push 할 때 자동으로 만들어진다.

```
en/_quarto.yml          영어 메뉴·사이드바 (사람이 관리)
en/blog/*.ejs           영어 목록 템플릿 (사람이 관리)
en/_translate.txt       번역할 원본 목록 (glob)
en/.translations.json   원본 해시 기록 — 바뀐 파일만 다시 번역
tools/translate.py      번역 + 링크 정리 스크립트
assets/lang.html        상단 EN/한국어 버튼, AI 번역 안내, 첫 방문 언어 안내
```

- **처음 설정**: 저장소 Settings → Secrets and variables → Actions 에 `ANTHROPIC_API_KEY` 를 등록한다. 키가 없으면 번역 단계만 건너뛰고 배포는 그대로 된다.
- **번역 범위 넓히기**: `en/_translate.txt` 에 줄을 추가한다 (예: `books/sim2real/*.qmd`). 새 장을 영어 사이드바에 보이게 하려면 `en/_quarto.yml` 의 sidebar 에도 넣는다.
- **사람이 고친 번역 지키기**: 영어 파일 front matter 에 `translation: manual` 을 넣으면 다시 덮어쓰지 않는다.
- **링크**: 영어판에 없는 장으로 가는 링크는 한국어 원본으로 자동 연결되고, 나중에 번역되면 영어판으로 바뀐다.
- **로컬에서 번역**: `pip install anthropic nbformat` 후 `ANTHROPIC_API_KEY=... python tools/translate.py`
- **로컬 미리보기**: `quarto render && quarto render en` 후 `_site` 를 웹서버로 연다.

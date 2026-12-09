# beat by wire — 책·블로그 사이트

Quarto 로 만든 정적 사이트다. main 에 push 하면 GitHub Actions 가 영어 번역 → 빌드 → gh-pages 배포까지 한다.

- 사이트: https://beatbywire.com (한국어) · https://beatbywire.com/en/ (영어, AI 번역)
- 저장소: https://github.com/no-wave/beatbywire (공개 저장소여야 무료 Pages 가 된다)
- 배포: `.github/workflows/publish.yml` 이 `_site` 를 gh-pages 로 올리고 CNAME(`beatbywire.com`)을 함께 쓴다

## 구조

```
_quarto.yml            한국어판 메뉴·사이드바·테마
index.qmd about.qmd    홈, 소개
books/_books.yml       책 목록의 원본: 시리즈·권 번호·제목·카드 문구
books/index.qmd        책 목록 (tools/books.py 가 만든다. 직접 고치지 않는다)
books/<slug>/          책 한 권: index.qmd, chNN.qmd, media/, nbNN_*.ipynb, _parts.yml
blog/posts/<날짜-제목>/  블로그 글 하나 = 폴더 하나 (index.md 또는 index.ipynb)
blog/*.ejs             블로그 목록 템플릿
assets/                light.scss · dark.scss(색), common.scss(레이아웃), lang.html(언어 전환)
en/                    영어판 (en/_quarto.yml 과 en/blog/*.ejs 만 사람이 관리, 나머지는 번역 결과)
tools/import_book.py   원고(docx/장별 html·md)와 노트북을 books/<slug>/ 로 가져온다
tools/books.py         books/_books.yml 로 Book 메뉴(한·영)와 books/index.qmd 를 만든다
tools/new_post.py      Word·md·html 원고를 blog/posts/<날짜>-<slug>/ 글로 가져온다 (원고는 sources/blog/)
tools/translate.py     en/_translate.txt 의 원본 중 바뀐 것만 영어로 번역
sources/               원고 원본(docx 등). 시리즈는 sources/<시리즈>/<NN>-<slug>/, 단권은 sources/<slug>/. git 에 올리지 않는다
```

## 규칙

- 노트북은 **실행 결과가 저장된 채로** 넣는다. 빌드에서는 다시 실행하지 않는다.
- 책 본문과 블로그는 한국어로 쓰고, 문장은 `~다` 로 끝낸다.
- 테마 색은 `#19C690`. 색을 바꿀 때는 `assets/light.scss` 와 `assets/dark.scss` 의 `$theme` 를 함께 바꾼다.
- `en/` 아래 번역 파일을 손으로 고쳤으면 front matter 에 `translation: manual` 을 넣는다.
- 원고 원본(docx), API 키, `.env` 는 커밋하지 않는다.
- 사이트의 책 폴더는 시리즈와 상관없이 `books/<slug>/` 로 평평하게 둔다. 시리즈·권 번호는 `books/_books.yml` 에만 적는다 (주소가 바뀌지 않게).
- Book 메뉴와 `books/index.qmd` 는 손으로 고치지 않는다. `books/_books.yml` 을 고치고 `python tools/books.py` 를 실행한다. 홈의 시리즈 카드는 직접 고친다.
- push 전에 `quarto render && quarto render en` 이 경고 없이 끝나는지 확인한다.

## 자주 하는 일

| 하려는 일 | 명령 |
|---|---|
| 책 가져오기 (Google Docs/Word + 노트북) | `/import-book` |
| 블로그 글 올리기 | `/new-post` |
| 미리보기 | `quarto preview` (영어판까지 보려면 `quarto render && quarto render en` 후 `_site` 를 `python -m http.server` 로 연다) |
| 배포 | `/publish` |

## 처음 한 번 (첫 배포)

1. 필요한 것: git, GitHub CLI(`gh auth login`), Quarto(https://quarto.org 또는 `pip install quarto-cli`), Python 패키지 `pip install pyyaml nbformat anthropic`
2. `gh repo create no-wave/beatbywire --public --source . --push` (첫 push 에서 Actions 가 gh-pages 브랜치를 만든다)
3. `gh api repos/no-wave/beatbywire/pages -X POST -f "source[branch]=gh-pages" -f "source[path]=/"`
4. 저장소 Settings → Pages → Source: `Deploy from a branch`, 브랜치 `gh-pages` / `(root)`
5. 저장소 Settings → Secrets and variables → Actions → `ANTHROPIC_API_KEY` 등록 (영어 자동 번역용. 없으면 번역만 건너뛴다)

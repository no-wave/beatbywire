---
title: "책을 웹으로 배포하는 파이프라인"
description: "Google Docs 원고와 Jupyter 노트북을 push 한 번으로 사이트에 올리는 구조"
date: 2026-12-07
categories: [publishing, quarto, github-actions]
---

원고는 Google Docs에, 실습 코드는 GitHub에 두는 방식을 그대로 살리면서 웹에 책을 공개하는 구조를 정리한다.

## 구조

```
Google Docs ─(docx → pandoc)─┐
GitHub 노트북 ────────────────┼→ Quarto 저장소 → git push → Actions → GitHub Pages
Claude Code에서 새로 쓴 원고 ──┘
```

## 핵심 결정

- **생성기는 Quarto**: md와 ipynb를 한 책에 섞을 수 있고, 같은 원고로 PDF·docx도 뽑는다.
- **노트북은 실행 결과를 저장한 채로 커밋**: Actions에서 다시 실행하지 않으므로 GPU가 필요한 실습도 무료 빌드 서버로 배포된다.
- **사이트 하나에 책 여러 권**: 책마다 사이드바를 따로 두고, 상단 Book 메뉴에서 고른다.

## 새 글을 쓰는 법

`blog/posts/` 아래에 날짜로 시작하는 폴더를 만들고 `index.md`를 넣은 뒤 push하면 이 목록에 나타난다.

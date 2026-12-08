---
title: "A Pipeline for Publishing Books on the Web"
description: "Pushing Google Docs manuscripts and Jupyter notebooks to a site with a single push"
date: 2026-12-07
categories: [publishing, quarto, github-actions]
---

This post lays out how to publish books on the web while keeping the existing workflow: manuscripts in Google Docs, hands-on code on GitHub.

## Structure

```
Google Docs ─(docx → pandoc)─┐
GitHub notebooks ─────────────┼→ Quarto repo → git push → Actions → GitHub Pages
New drafts from Claude Code ──┘
```

## Key decisions

- **Quarto as the generator**: Markdown and notebooks can be mixed in one book, and the same source also produces PDF and docx.
- **Notebooks are committed with their outputs saved**: Actions never re-runs them, so even GPU-heavy exercises deploy on the free build servers.
- **Several books on one site**: each book gets its own sidebar, chosen from the Book menu at the top.

## Writing a new post

Create a folder under `blog/posts/` whose name starts with the date, put an `index.md` in it and push. The post then appears in this list.

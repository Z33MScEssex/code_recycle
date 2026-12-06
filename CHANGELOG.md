# Changelog

## Unreleased

Found by GPT and Gemini reviews on 2026-12-06. Each point was checked against the code first, and
each fix has a test that failed before it.

- Fix: a result whose shown name contained a secret still printed that name. The name is now
  withheld with the rest of the result.
- Fix: `no_suggest_into` switched itself off when an indexed folder was reached through a link.
  Folders are now always resolved.
- Fix: with a reuse rule on, only the best 200 matches were checked, so a protected folder's own
  code could go missing behind matches elsewhere. The rules now see every match.
- Fix: only the `.gitignore` at the top of each folder was read. Every `.gitignore` is now honoured
  below its own folder, so `folders = ["~/projects"]` respects each project's own file.
- Fix: one unreadable file stopped the whole index build. It's now skipped and reported.
- Fix: Python code outside functions and classes (constants, tables, a `__main__` block) was never
  indexed. Functions defined inside `if` or `try` blocks were missed, and class pieces left out
  dataclass fields. All three are indexed now.
- Fix: a research entry with two URL lines kept only the second.
- Fix: more secret file names are never opened: `*.env`, `.envrc`, `secrets.toml`, `secrets.yaml`,
  `secrets.yml`, `secrets.json`.
- Fix: a missing `[embed]` install or a failed scanner self-check now gives one clear line, not a
  traceback.
- Fix: the embedding model was stored in the temp folder, so it downloaded again after a restart.
  It now lives in `~/.cache/code_recycle/models` (or `FASTEMBED_CACHE_PATH`).
- The MCP tool now tells clients it only reads, so they needn't ask before each search.
- README: says plainly that results sent to a cloud assistant leave the machine.
- METHOD: corrects what the "function names hidden" check shows.

## 0.1.0 (2026-11-06)

First release.

- Index folders: Python split by function, method and class with line numbers; Markdown research
  notes read as structured entries (URL, where on the page, what it taught, copied code); other
  Markdown by heading; other text in 60-line windows.
- Keyword search with SQLite FTS5: stemming, camelCase splitting, per-field weights, identical
  copies shown once.
- MCP tool `search_own_work`, read-only, over stdio.
- Command `code-recycle`: `init`, `index`, `search`, `serve`.
- Settings file with typo checking, skip rules, `.gitignore` support and a file-type list.
- Secrets: secret-named files never opened, every file scanned before indexing, every result
  scanned before returning, and a self-check that stops indexing if the scanner can't see a
  planted fake key.
- Reuse rules: `no_suggest_from` and `no_suggest_into`. Rules apply before duplicate copies are
  removed, and the MCP tool falls back to the folder it was started in when no `from_path` is given.
- Accuracy published: CodeSearchNet Python MRR 0.797; own research notes MRR 0.308.
- Experimental, off by default: meaning search with local embeddings (`pip install "code-recycle[embed]"`).
  Tested and not adopted; see `results/prereg_embeddings.md`.

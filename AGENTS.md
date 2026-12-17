# Agent instructions

## Git commits

- Do not add a `Co-Authored-By` trailer (or any other AI attribution line) to commit messages.
- Do not add "Generated with Claude Code" or similar lines to commit messages or pull request descriptions.
- Commit messages should contain only the message itself.

## Searching git history

Use `git_search.py` to search commit history, in this repo or across many repos. Standard library only. Full reference: `docs/git-search.md`; quick help: `python git_search.py --help`.

```bash
python git_search.py "fix login"                  # commit messages, current repo
python git_search.py "fix login" -r ~/dev         # every repo under ~/dev
python git_search.py "API_KEY" -c                 # when was this text added/removed (code changes)
python git_search.py "bug" -i -a alice --since 2025-01-01 -f   # filters; -f lists changed files
python git_search.py "TODO" -c --json -n 20       # JSON output, max 20 per repo
python git_search.py "PySide6" -c -- requirements.txt          # limit to paths (after --)
```

- Default mode searches commit messages; `-c` searches code changes. `-E` makes the query a regex.
- Regex: use POSIX classes (`[a-z_]`, `[[:digit:]]`), not `\w`/`\d`: those silently match nothing on macOS.
- Exit codes: `0` matches, `1` none, `2` error. Match count goes to stderr; results go to stdout.

<!-- backfill-memory:start -->
## Project memory

This project keeps agent memory in `.agents/memory/` (local: ignored by git; shared by Claude Code and Codex).
Read `MEMORY.md` there at the start of a session. To remember something durable, write one fact per file
with a frontmatter header (`name`, `description`, `metadata.type`: user, feedback, project or reference) and
add a one-line pointer to `MEMORY.md`. Update an existing file instead of adding a duplicate, and never
store passwords, tokens or keys. Files in `global/` are shared by every project: do not edit them in place
(`backfill memory promote <file>` publishes an edit).
<!-- backfill-memory:end -->

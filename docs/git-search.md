# git_search.py — search git history from the command line

Search commit history in one repository, or across every repository under a folder.
Standard library only (Python 3.10+ and `git` in `PATH`); PySide6 is not needed.

```
python git_search.py QUERY [PATH ...] [options]
```

Put paths after `--` so they aren't mistaken for options:

```bash
python git_search.py "refactor" -- src/ tests/
```

## Two search modes

| Mode | Flag | Finds | Git feature |
|------|------|-------|-------------|
| Message (default) | – | commits whose **message** contains the query | `git log --grep` |
| Content | `-c`, `--content` | commits that **added or removed** the query in code | `git log -S` / `-G` (pickaxe) |

Content mode finds *when* something was introduced or deleted, not every commit that merely touches a file containing it.

## Options

| Option | Description |
|--------|-------------|
| `-r, --root DIR` | A repo, or a folder containing repos. Default: `.` |
| `-d, --depth N` | How deep to look for repos under `--root`. Default: `3` |
| `-c, --content` | Search code changes instead of commit messages |
| `-E, --regex` | Treat the query as a regular expression (otherwise a literal string) |
| `-i, --ignore-case` | Case-insensitive matching |
| `-a, --author TEXT` | Only commits whose author name/email matches |
| `--since DATE` | Only commits after this date: `2025-01-01`, `"2 weeks ago"` |
| `--until DATE` | Only commits before this date |
| `--all-branches` | Search all refs, not only the current `HEAD` |
| `-n, --max-count N` | Max matches **per repository** |
| `-f, --files` | List the files changed by each match |
| `--json` | Machine-readable output |

`node_modules`, `.venv`, `venv`, `dist`, `build`, `.idea`, `.gradle` and `Pods` are skipped when scanning for repos. A repo is not searched for nested repos.

## Examples

### Search commit messages in the current repo

```console
$ python git_search.py "setup"
4495fa5  2026-09-29  Agent Lenny  Initial project setup

1 match(es) in 1 repo(s)
```

The match count goes to stderr, so stdout stays clean for piping.

### Search every repo under a folder

```console
$ python git_search.py "Initial" -r ~/Documents/dev -d 2
[dev-backfill] c636051  2026-12-01  Agent Smith  Initial backfill: unified Claude Code and Codex session logger
[dev-project-dashboard] 4495fa5  2026-09-29  Agent Lenny  Initial project setup
[ibcs-lab] 1896fdb  2026-09-27  Agent Lenny  Initialize repository with Codex logging
...
```

With more than one repo, each line is prefixed with `[repo-name]`. Results from all repos are merged and sorted newest first.

### Find when a string was added or removed

```console
$ python git_search.py "PySide6" --content
4495fa5  2026-09-29  Agent Lenny  Initial project setup
```

Typical uses: when did `API_KEY` appear, when was a function deleted, who introduced a dependency.

### Show which files each match changed

```console
$ python git_search.py "setup" -f
4495fa5  2026-09-29  Agent Lenny  Initial project setup
    .gitignore
    README.md
    git_dashboard.py
    requirements.txt
    run-macos-linux.sh
    run-windows.bat
    run-windows.ps1
```

### Restrict to a path

```console
$ python git_search.py "PySide6" -c -- requirements.txt
4495fa5  2026-09-29  Agent Lenny  Initial project setup
```

### Regular expressions

```bash
# commits whose message starts with "fix" or "feat"
python git_search.py "^(fix|feat)" -E

# code changes that touch any run_* identifier
python git_search.py "run_[a-z]+" -c -E -f
```

> **Portability:** the regex dialect comes from your system's `git`/libc. Use POSIX classes
> (`[a-z_]`, `[[:digit:]]`, `[[:space:]]`) rather than `\w`, `\d`, `\s`: those fail silently on
> macOS (zero matches, no error).

### Filter by author and date

```bash
python git_search.py "bug" -i -a alice --since 2025-01-01 --until 2025-06-30
python git_search.py "deploy" --since "2 weeks ago" -r ~/dev
```

`--author` matches a substring of the author's name or email, so `-a alice` and `-a @example.com` both work.

### Search all branches

```bash
python git_search.py "hotfix" --all-branches
```

### Limit results

```bash
python git_search.py "update" -r ~/dev -n 3     # at most 3 per repo
```

### JSON output

```console
$ python git_search.py "PySide6" -c --json
[
  {
    "repo": "/Users/me/dev/dev-project-dashboard",
    "hash": "4495fa558a3bbfeb3cfb2d2679a9d2464ddf55cc",
    "short": "4495fa5",
    "author": "Agent Lenny",
    "email": "agent@focsd.com",
    "date": "2026-09-29T21:27:32+03:00",
    "subject": "Initial project setup",
    "files": ["README.md", "git_dashboard.py", "requirements.txt"]
  }
]
```

Combine with `jq`:

```bash
python git_search.py "TODO" -c -r ~/dev --json | jq -r '.[] | "\(.repo)\t\(.short)\t\(.subject)"'
python git_search.py "release" -r ~/dev --json | jq 'group_by(.repo) | map({repo: .[0].repo, n: length})'
```

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | At least one match |
| `1` | No matches |
| `2` | Error (bad `--root`, no repos found, or git failed and nothing matched) |

Per-repo git failures print `warning: <repo>: <message>` to stderr and the search continues with the other repos. Empty repos (no commits yet) are skipped silently.

```bash
if python git_search.py "password" -c -r ~/dev -n 1 >/dev/null; then
  echo "found a commit that touched 'password'"
fi
```

## Notes and limits

- Each git call has a 120 s timeout; a timed-out repo produces a warning.
- Content searches read diffs and are slower on large histories. Narrow with `--since`, a path, or `-n`.
- Matches are per commit; a merge commit only appears if git's log reports it for the query.

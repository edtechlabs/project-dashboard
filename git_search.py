#!/usr/bin/env python3
"""Search git history across one repository or a whole folder of repositories.

Examples:
    git_search.py "fix login"                      # commit messages, current repo
    git_search.py "fix login" -r ~/dev             # every repo under ~/dev
    git_search.py "API_KEY" --content              # commits that added/removed the string
    git_search.py "def [a-z_]+_handler" --content --regex
    git_search.py "refactor" --author alice --since 2025-01-01 -- src/
    git_search.py "timeout" --json -n 20
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SKIP_DIRS = {"node_modules", ".venv", "venv", "dist", "build", ".idea", ".gradle", "Pods"}
FIELD_SEP = "\x1f"
RECORD_SEP = "\x1e"
LOG_FORMAT = RECORD_SEP + FIELD_SEP.join(["%H", "%h", "%an", "%ae", "%aI", "%s"])


@dataclass
class Match:
    repo: str
    hash: str
    short: str
    author: str
    email: str
    date: str
    subject: str
    files: list[str]


def run_git(repo: Path, args: list[str], timeout: int = 120) -> tuple[int, str, str]:
    try:
        p = subprocess.run(
            ["git", "-C", str(repo), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return p.returncode, p.stdout, p.stderr.strip()
    except FileNotFoundError:
        return 127, "", "git executable not found"
    except subprocess.TimeoutExpired:
        return 124, "", "git command timed out"


def discover_repos(root: Path, max_depth: int) -> list[Path]:
    root = root.resolve()
    if (root / ".git").exists():
        return [root]
    repos: list[Path] = []
    for current, dirs, _ in os.walk(root):
        cur = Path(current)
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if ".git" in dirs or (cur / ".git").is_file():
            repos.append(cur)
            dirs[:] = []
            continue
        if len(cur.relative_to(root).parts) >= max_depth:
            dirs[:] = []
    return sorted(repos, key=lambda p: p.name.lower())


def build_log_args(a: argparse.Namespace) -> list[str]:
    args = ["log", f"--format={LOG_FORMAT}", "--name-only"]
    args.append("--all" if a.all_branches else "HEAD")
    if a.content:
        # Pickaxe: commits that change the number of occurrences (-S) or match a diff line (-G).
        args.append(f"-G{a.query}" if a.regex else f"-S{a.query}")
    else:
        args.append(f"--grep={a.query}")
        if a.regex:
            args.append("-E")
        else:
            args.append("-F")
    if a.ignore_case:
        args.append("-i")
    if a.author:
        args.append(f"--author={a.author}")
    if a.since:
        args.append(f"--since={a.since}")
    if a.until:
        args.append(f"--until={a.until}")
    if a.max_count:
        args.append(f"--max-count={a.max_count}")
    if a.paths:
        args += ["--", *a.paths]
    return args


def parse_log(repo: Path, out: str) -> list[Match]:
    matches: list[Match] = []
    for rec in out.split(RECORD_SEP):
        if not rec.strip():
            continue
        head, _, files = rec.partition("\n")
        parts = head.split(FIELD_SEP)
        if len(parts) < 6:
            continue
        matches.append(
            Match(
                repo=str(repo),
                hash=parts[0],
                short=parts[1],
                author=parts[2],
                email=parts[3],
                date=parts[4],
                subject=parts[5],
                files=[f for f in files.splitlines() if f.strip()],
            )
        )
    return matches


def search_repo(repo: Path, a: argparse.Namespace) -> tuple[list[Match], str | None]:
    code, out, err = run_git(repo, build_log_args(a))
    if code != 0:
        # Empty repos (no HEAD yet) are not worth shouting about.
        if "does not have any commits" in err or "unknown revision" in err:
            return [], None
        return [], err or f"git exited with {code}"
    return parse_log(repo, out), None


def print_text(matches: list[Match], multi: bool, show_files: bool) -> None:
    for m in matches:
        prefix = f"[{Path(m.repo).name}] " if multi else ""
        print(f"{prefix}{m.short}  {m.date[:10]}  {m.author}  {m.subject}")
        if show_files:
            for f in m.files:
                print(f"    {f}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="git_search",
        description="Search git history (commit messages or code changes) in one or many repositories.",
    )
    p.add_argument("query", help="text (or regex with --regex) to search for")
    p.add_argument("paths", nargs="*", help="limit to these paths (put after --)")
    p.add_argument("-r", "--root", default=".", help="repo, or folder containing repos (default: .)")
    p.add_argument("-d", "--depth", type=int, default=3, help="max scan depth for repos under root (default: 3)")
    p.add_argument("-c", "--content", action="store_true",
                   help="search code changes (pickaxe) instead of commit messages")
    p.add_argument("-E", "--regex", action="store_true", help="treat query as a regular expression")
    p.add_argument("-i", "--ignore-case", action="store_true", help="case-insensitive match")
    p.add_argument("-a", "--author", help="only commits by this author (name/email substring or regex)")
    p.add_argument("--since", help="only commits after this date (e.g. 2025-01-01, '2 weeks ago')")
    p.add_argument("--until", help="only commits before this date")
    p.add_argument("--all-branches", action="store_true", help="search all refs, not just HEAD")
    p.add_argument("-n", "--max-count", type=int, help="max matches per repository")
    p.add_argument("-f", "--files", action="store_true", help="list changed files for each match")
    p.add_argument("--json", action="store_true", help="output JSON")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    root = Path(a.root).expanduser()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2

    repos = discover_repos(root, a.depth)
    if not repos:
        print(f"error: no git repositories found under {root}", file=sys.stderr)
        return 2

    all_matches: list[Match] = []
    had_error = False
    for repo in repos:
        found, err = search_repo(repo, a)
        if err:
            had_error = True
            print(f"warning: {repo}: {err}", file=sys.stderr)
        all_matches.extend(found)

    all_matches.sort(key=lambda m: m.date, reverse=True)

    if a.json:
        json.dump([asdict(m) for m in all_matches], sys.stdout, indent=2)
        print()
    else:
        print_text(all_matches, multi=len(repos) > 1, show_files=a.files)
        print(f"\n{len(all_matches)} match(es) in {len(repos)} repo(s)", file=sys.stderr)

    if all_matches:
        return 0
    return 2 if had_error else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)
    except KeyboardInterrupt:
        sys.exit(130)

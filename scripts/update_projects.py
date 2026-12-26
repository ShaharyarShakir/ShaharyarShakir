#!/usr/bin/env python3
"""Refresh the "Currently building" section of README.md.

Lists the most recently pushed *public* repositories of the profile owner and
rewrites the block between the LIVE-PROJECTS markers. Private repositories are
never listed (the API call asks for public repos only).
Standard library only. Needs GITHUB_TOKEN (the Actions one is enough) and
GITHUB_REPOSITORY_OWNER, or pass the user name as the first argument.
"""
import json
import os
import re
import sys
import urllib.request

START, END = "<!-- LIVE-PROJECTS:START -->", "<!-- LIVE-PROJECTS:END -->"
COUNT = 5
SKIP = {"ShaharyarShakir"}  # the profile repo itself

user = sys.argv[1] if len(sys.argv) > 1 else os.environ["GITHUB_REPOSITORY_OWNER"]
req = urllib.request.Request(
    f"https://api.github.com/users/{user}/repos?type=owner&sort=pushed&per_page=30",
    headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "User-Agent": "profile-readme-updater",
    },
)
with urllib.request.urlopen(req, timeout=30) as r:
    repos = json.load(r)

rows = []
for repo in repos:
    if repo["fork"] or repo["archived"] or repo["private"] or repo["name"] in SKIP:
        continue
    desc = (repo["description"] or "").strip()
    if len(desc) > 110:  # keep the table tidy: first sentence, else a hard cut
        first = desc.split(". ")[0].rstrip(".")
        desc = first if 20 < len(first) <= 110 else desc[:107].rstrip() + "..."
    desc = desc.replace("|", "\\|")
    lang = repo["language"] or "-"
    rows.append(
        f"| [**{repo['name']}**]({repo['html_url']}) | {desc or '—'} | {lang} | {repo['pushed_at'][:10]} |"
    )
    if len(rows) == COUNT:
        break

block = "\n".join(
    [
        START,
        "| Project | What it is | Language | Last push |",
        "| :--- | :--- | :--- | :--- |",
        *rows,
        END,
    ]
)

path = "README.md"
text = open(path, encoding="utf-8").read()
pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
if not pattern.search(text):
    sys.exit("README.md has no LIVE-PROJECTS markers")
new = pattern.sub(lambda _m: block, text)
if new != text:
    open(path, "w", encoding="utf-8").write(new)
    print("README updated")
else:
    print("README unchanged")

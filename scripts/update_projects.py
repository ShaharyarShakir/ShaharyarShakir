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
# The profile repo itself, plus collections of small exercises and personal
# config: the table is for single, finished-looking projects only.
SKIP = {
    "ShaharyarShakir", "200-projects", "mobile_apps", "devops-practice",
    "30-day-30-devops-projects", "ai-engineering", "roadmap.sh-solutions",
    "dotfiles", "dotfiles-devpod", "nixos", "jenkins-shared-libraries",
    "jenkinspiplinedemo",
}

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
names = []
for repo in repos:
    if repo["fork"] or repo["archived"] or repo["private"] or repo["name"] in SKIP:
        continue
    desc = (repo["description"] or "").strip()
    if len(desc) > 110:  # keep the table tidy: first sentence, else a hard cut
        first = desc.split(". ")[0].rstrip(".")
        desc = first if 20 < len(first) <= 110 else desc[:107].rstrip() + "..."
    desc = desc.replace("|", "\\|")
    lang = repo["language"] or "-"
    names.append(repo["name"])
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
# The terminal picture shows the four newest repos on its `ls ./workbench` line,
# and the README's alt text for it is kept in step.
shown = names[:4]
ls_line = "   ".join(f"{n}/" for n in shown)
new = re.sub(
    r"(Working on )[^.]*(\. Building)",
    lambda m: m.group(1) + ", ".join(shown[:-1]) + " and " + shown[-1] + m.group(2),
    new,
)
with open("terminal.svg", encoding="utf-8") as f:
    svg = f.read()
svg_new = re.sub(
    r'(ls \./workbench</tspan></text>\s*<text[^>]*>\s*<tspan fill="#93c5fd">)[^<]*(</tspan>)',
    lambda m: m.group(1) + ls_line + m.group(2),
    svg,
)
if svg_new != svg:
    with open("terminal.svg", "w", encoding="utf-8") as f:
        f.write(svg_new)
    print("terminal.svg updated")
if new != text:
    open(path, "w", encoding="utf-8").write(new)
    print("README updated")
else:
    print("README unchanged")

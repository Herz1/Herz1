"""Reprint the colophon (奥付) with today's edition number and public track count.

stdlib only; reads public repository metadata. The colophon artwork itself is
built by scripts/build_artwork.py into scripts/colophon.{light,dark}.svg; this
script only fills the {{PRINT}}, {{DATE}} and {{TRACKS}} slots.
"""

import argparse
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import subprocess
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
FIRST_PRINT = date(2026, 11, 29)


def public_repos(username, local):
    repos = []
    for page in range(1, 101):
        path = f"/users/{username}/repos?per_page=100&page={page}&type=owner"
        if local:
            result = subprocess.run(
                ["gh", "api", path], check=True, capture_output=True, text=True,
                encoding="utf-8",
            )
            batch = json.loads(result.stdout)
        else:
            headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-colophon"}
            if os.environ.get("GITHUB_TOKEN"):
                headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
            with urlopen(Request("https://api.github.com" + path, headers=headers), timeout=30) as response:
                batch = json.load(response)
        repos.extend(repo for repo in batch if not repo.get("private"))
        if len(batch) < 100:
            return repos
    raise RuntimeError("Repository pagination limit reached")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default="Herz1")
    parser.add_argument("--local", action="store_true", help="use the existing gh CLI login")
    args = parser.parse_args()
    today = datetime.now(timezone.utc).date()
    values = {
        "{{PRINT}}": f"{max(1, (today - FIRST_PRINT).days + 1):04d}",
        "{{DATE}}": today.isoformat(),
        "{{TRACKS}}": str(len(public_repos(args.username, args.local))),
    }
    for theme in ("light", "dark"):
        svg = (ROOT / "scripts" / f"colophon.{theme}.svg").read_text(encoding="utf-8")
        for slot, value in values.items():
            svg = svg.replace(slot, value)
        (ROOT / "assets" / f"colophon-{theme}.svg").write_text(svg, encoding="utf-8")
    print("colophon reprinted:", values)


if __name__ == "__main__":
    main()

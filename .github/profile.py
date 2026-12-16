"""Refresh the public profile with gh. Only the three selected projects get links."""
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

PROJECTS = {
    "mcu-ai-debug": "MCU AI Debug",
    "switchyard": "Switchyard",
    "open_master_controller": "Open Master Controller",
}
ROOT = Path(__file__).resolve().parents[1]


def repositories():
    query = (ROOT / ".github/profile.graphql").read_text()
    cursor = None
    while True:
        cmd = ["gh", "api", "graphql", "-f", "query=" + query, "-f", "owner=Runzelee"]
        if cursor:
            cmd.extend(["-f", "cursor=" + cursor])
        page = json.loads(subprocess.check_output(cmd))["data"]["user"]["repositories"]
        yield from page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]


def activity(repos):
    events = []
    for repo in repos:
        name = repo["name"]
        if name not in PROJECTS:
            continue
        release = repo["latestRelease"]
        commit = repo["defaultBranchRef"]["target"]
        if release and release["publishedAt"] >= commit["committedDate"]:
            date, url, action = release["publishedAt"], release["url"], "Released"
            tag = release["tagName"]
            suffix = " " + tag if re.fullmatch(r"v?[0-9]+(?:[.][0-9]+)*", tag) else ""
        else:
            date, url, action, suffix = commit["committedDate"], commit["url"], "Updated", ""
        assert url.startswith(f"https://github.com/Runzelee/{name}/")
        day = datetime.fromisoformat(date.replace("Z", "+00:00")).strftime("%b %d, %Y")
        events.append((date, f"- `{day}` &nbsp; {action} [{PROJECTS[name]}{suffix}]({url})"))
    if len(events) != len(PROJECTS):
        raise ValueError("Missing project, keeping the previous activity list")
    return "\n".join(line for _, line in sorted(events, reverse=True))


def update(repos):
    owned = [r for r in repos if not r["isFork"]]
    stats = {
        "Public repos": len(repos),
        "Stars earned": sum(r["stargazerCount"] for r in owned),
        "Forks": sum(r["forkCount"] for r in owned),
        "Languages": len({r["primaryLanguage"]["name"] for r in owned if r["primaryLanguage"]}),
    }
    readme = ROOT / "README.md"
    content = readme.read_text()
    images = []
    files = {}
    for (label, value), key in zip(stats.items(), ("repos", "stars", "forks", "languages")):
        asset = ROOT / "assets" / (key + ".svg")
        svg, count = re.subn(r'(<text id="count" [^>]*>)[0-9]+', rf"\g<1>{value}", asset.read_text())
        if count != 1:
            raise ValueError(asset)
        files[asset] = svg
        images.append(f'  <img src="./assets/{key}.svg" alt="{label}: {value}">')
    section = '<p align="center">\n' + "\n".join(images) + "\n</p>\n\n" + activity(owned)
    result, count = re.subn(r"(?s)(?<=<!-- stats:start -->).*?(?=<!-- stats:end -->)",
                            lambda _: "\n" + section + "\n\n", content)
    if count != 1:
        raise ValueError("Expected one stats section")
    for asset, svg in files.items():
        asset.write_text(svg)
    readme.write_text(result)


if __name__ == "__main__":
    update(list(repositories()))

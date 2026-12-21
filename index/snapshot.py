#!/usr/bin/env python3
"""Pin every GitHub entry in the AI Training Index to the commit it was verified at.

  python index/snapshot.py [--archive-dir DIR] [--no-readme]

Writes:
  index/snapshots/manifest.jsonl   public, committed: one line per GitHub repo with
                                   owner/repo, HEAD sha + date, default branch,
                                   description, homepage, license, stars, archived,
                                   pushed_at, topics, disk KB, readme sha256/bytes.
  <archive-dir>/readmes/           internal (not committed): the README text captured
                                   at the pinned commit, one file per repo.
  index/entries.json               adds "head_sha" to every GitHub entry.

Requires the authenticated `gh` CLI (GraphQL, batched). READMEs are fetched from
raw.githubusercontent.com at the pinned branch; ones that fail fall back to `gh api`.
"""
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent
ENTRIES = BASE / "entries.json"
SNAP_DIR = BASE / "snapshots"
MANIFEST = SNAP_DIR / "manifest.jsonl"
BATCH = 15

FIELDS = """
  nameWithOwner
  description
  homepageUrl
  stargazerCount
  isArchived
  pushedAt
  diskUsage
  licenseInfo { spdxId }
  repositoryTopics(first: 12) { nodes { topic { name } } }
  defaultBranchRef { name target { ... on Commit { oid committedDate } } }
"""

README_CANDIDATES = ["README.md", "readme.md", "Readme.md", "README.rst", "README.txt", "README"]


def gh_graphql(query):
    r = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:400])
    data = json.loads(r.stdout)
    if data.get("errors"):
        raise RuntimeError(str(data["errors"])[:400])
    return data["data"]


def fetch_meta(slugs):
    meta = {}
    for i in range(0, len(slugs), BATCH):
        chunk = slugs[i:i + BATCH]
        parts = []
        for j, slug in enumerate(chunk):
            owner, name = slug.split("/", 1)
            parts.append(f'r{j}: repository(owner: "{owner}", name: "{name}") {{{FIELDS}}}')
        q = "query {\n" + "\n".join(parts) + "\n}"
        try:
            data = gh_graphql(q)
        except Exception as exc:
            print("batch failed, retrying one by one:", exc)
            data = {}
            for j, slug in enumerate(chunk):
                owner, name = slug.split("/", 1)
                try:
                    d = gh_graphql(f'query {{ r: repository(owner: "{owner}", name: "{name}") {{{FIELDS}}} }}')
                    data[f"r{j}"] = d["r"]
                except Exception as exc2:
                    data[f"r{j}"] = None
        for j, slug in enumerate(chunk):
            meta[slug] = data.get(f"r{j}")
        print(f"meta {min(i + BATCH, len(slugs))}/{len(slugs)}")
    return meta


def fetch_readme(slug, branch):
    """Return (text, source) for the README at the default branch, or (None, None)."""
    if branch:
        for name in README_CANDIDATES:
            url = f"https://raw.githubusercontent.com/{slug}/{branch}/{name}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "dirgha-science-index/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    if resp.status == 200:
                        return resp.read().decode("utf-8", errors="replace"), f"raw:{name}"
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
                continue
    # fallback: GitHub REST readme endpoint (follows any README name)
    r = subprocess.run(["gh", "api", f"repos/{slug}/readme", "-H", "Accept: application/vnd.github.raw"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout, "gh:readme"
    return None, None


def main():
    args = sys.argv[1:]
    archive_dir = None
    if "--archive-dir" in args:
        archive_dir = Path(args[args.index("--archive-dir") + 1])
    do_readme = "--no-readme" not in args

    entries = json.loads(ENTRIES.read_text(encoding="utf-8"))
    slugs = sorted({e["github"] for e in entries if e.get("github")})
    print(f"pinning {len(slugs)} GitHub repos")

    meta = fetch_meta(slugs)

    readmes = {}
    if do_readme:
        def work(slug):
            m = meta.get(slug) or {}
            branch = (m.get("defaultBranchRef") or {}).get("name")
            return slug, fetch_readme(slug, branch)
        with ThreadPoolExecutor(max_workers=6) as ex:
            for slug, res in ex.map(work, slugs):
                readmes[slug] = res
        got = sum(1 for t, _ in readmes.values() if t)
        print(f"readmes captured: {got}/{len(slugs)}")

    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    if archive_dir:
        rd = archive_dir / "readmes"
        rd.mkdir(parents=True, exist_ok=True)

    today = time.strftime("%Y-%m-%d")
    rows = []
    by_slug = {}
    for slug in slugs:
        m = meta.get(slug) or {}
        br = m.get("defaultBranchRef") or {}
        target = br.get("target") or {}
        text, src = readmes.get(slug, (None, None))
        row = {
            "slug": slug,
            "name_with_owner": m.get("nameWithOwner") or slug,
            "head_sha": target.get("oid"),
            "head_committed_at": target.get("committedDate"),
            "default_branch": br.get("name"),
            "description": m.get("description"),
            "homepage": m.get("homepageUrl"),
            "license": (m.get("licenseInfo") or {}).get("spdxId"),
            "stars": m.get("stargazerCount"),
            "archived": m.get("isArchived"),
            "pushed_at": m.get("pushedAt"),
            "topics": [n["topic"]["name"] for n in ((m.get("repositoryTopics") or {}).get("nodes") or [])],
            "disk_kb": m.get("diskUsage"),
            "readme_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if text else None,
            "readme_bytes": len(text.encode("utf-8")) if text else None,
            "readme_source": src,
            "snapshot_on": today,
        }
        if archive_dir and text:
            fn = slug.replace("/", "__") + ".md"
            fp = archive_dir / "readmes" / fn
            fp.write_text(text, encoding="utf-8", newline="\n")
            stored = fp.read_bytes()
            row["readme_sha256"] = hashlib.sha256(stored).hexdigest()
            row["readme_bytes"] = len(stored)
        by_slug[slug] = row
        rows.append(row)

    with MANIFEST.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    for e in entries:
        s = e.get("github")
        if s and s in by_slug:
            e["head_sha"] = by_slug[s]["head_sha"]
    ENTRIES.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")

    total_kb = sum(r["disk_kb"] or 0 for r in rows)
    top = sorted(rows, key=lambda r: r["disk_kb"] or 0, reverse=True)[:8]
    missing = [r["slug"] for r in rows if not r["head_sha"]]
    no_readme = [r["slug"] for r in rows if not r["readme_sha256"]]
    print(f"manifest rows: {len(rows)} | total disk KB: {total_kb} (~{total_kb/1024/1024:.1f} GB)")
    print("largest:", ", ".join(f"{r['slug']}={r['disk_kb']}KB" for r in top))
    print("no head_sha:", missing[:10], "| no readme:", len(no_readme), no_readme[:8])


if __name__ == "__main__":
    main()

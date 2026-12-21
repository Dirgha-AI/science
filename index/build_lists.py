#!/usr/bin/env python3
"""Build, check and refresh the Dirgha Science AI Training Index.

  python index/build_lists.py            parse index/README.md tables, write entries.json
                                         (carries verification fields from an existing entries.json)
  python index/build_lists.py --check    offline: prove README.md tables and entries.json agree
  python index/build_lists.py --refresh  online: re-verify GitHub links via `gh api`, update
                                         entries.json + link-check.json, print star drift

Standard library only. The GitHub API is only called in --refresh mode.
"""
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent
README = BASE / "README.md"
ENTRIES = BASE / "entries.json"
LINKCHECK = BASE / "link-check.json"

URL_RE = re.compile(r"https?://[^\s)\]|<>\"']+")
GH_RE = re.compile(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
DOMAIN_RE = re.compile(r"^## (\d\d) \S ")
SUBSECTION_RE = re.compile(r"^### (.+)$")


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_separator(cells):
    return bool(cells) and set(cells[0]) <= set("-: ")


def parse_tables(md_text):
    """Parse entry tables that sit under `## NN ...` domain headings."""
    rows = []
    domain = None
    sub = ""
    in_table = False
    for line in md_text.replace("\r\n", "\n").splitlines():
        if line.startswith("## "):
            m = DOMAIN_RE.match(line)
            domain = line[3:].strip() if m else None
            sub = ""
            in_table = False
            continue
        if domain is None:
            continue
        ms = SUBSECTION_RE.match(line)
        if ms:
            sub = ms.group(1).strip()
            in_table = False
            continue
        if line.startswith("|"):
            cells = split_row(line)
            if not in_table:
                in_table = True  # header row
                continue
            if is_separator(cells):
                continue
            if len(cells) < 5 or not cells[0]:
                continue
            m = URL_RE.search(line)
            url = m.group(0).rstrip(".,;") if m else ""
            gm = GH_RE.search(url)
            slug = None
            if gm:
                slug = re.sub(r"\.git$", "", f"{gm.group(1)}/{gm.group(2)}")
            rows.append({
                "name": cells[0],
                "url": url,
                "type": cells[2],
                "what": cells[3],
                "stars": cells[4],
                "section": f"{domain} / {sub}" if sub else domain,
                "domain": domain,
                "github": slug,
            })
        else:
            in_table = False
    return rows


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def gh_repo_info(slug, tries=3):
    out = None
    for attempt in range(tries):
        out = subprocess.run(
            ["gh", "api", f"repos/{slug}", "--jq",
             "[.full_name,.stargazers_count,.archived,.pushed_at,.license.spdx_id]|@tsv"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if out.returncode == 0:
            break
        time.sleep(3.0 * (attempt + 1))
    if out is None or out.returncode != 0:
        return None
    parts = out.stdout.rstrip("\r\n").split("\t")
    if len(parts) < 4:
        return None
    lic = parts[4] if len(parts) > 4 else ""
    return {
        "full_name": parts[0],
        "stars": int(parts[1]) if parts[1].isdigit() else None,
        "archived": parts[2] == "true",
        "pushed_at": parts[3],
        "license": None if lic in ("", "null") else lic,
    }


def verify_slugs(slugs):
    with ThreadPoolExecutor(max_workers=5) as ex:
        results = list(ex.map(gh_repo_info, list(slugs)))
    return dict(zip(slugs, results))


def build():
    rows = parse_tables(README.read_text(encoding="utf-8"))
    old = load_json(ENTRIES) or []
    by_url = {e.get("url"): e for e in old}
    lc = load_json(LINKCHECK) or {}
    ok = lc.get("ok", {})
    out = []
    for r in rows:
        e = dict(r)
        prev = by_url.get(r["url"], {})
        if prev.get("head_sha"):
            e["head_sha"] = prev["head_sha"]
        slug = r["github"]
        if slug:
            src = ok.get(slug) or prev
            e["verified"] = bool(src) and src.get("verified", True) is not False
            e["stars_verified"] = src.get("stars", src.get("stars_now"))
            e["archived"] = src.get("archived")
            e["pushed_at"] = src.get("pushed_at")
            e["license"] = src.get("license")
            e["verified_on"] = prev.get("verified_on") or lc.get("retrieved") or "2026-12-20"
        else:
            e["verified"] = None
            e["stars_verified"] = None
            e["archived"] = None
            e["pushed_at"] = None
            e["license"] = None
            e["verified_on"] = None
        out.append(e)
    ENTRIES.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    gh = sum(1 for e in out if e["github"])
    uniq = len({e["github"] for e in out if e["github"]})
    print(f"entries: {len(out)} | github rows: {gh} | unique repos: {uniq} | non-github: {len(out)-gh}")
    if not ok:
        print("note: link-check.json missing or empty; run --refresh to verify GitHub links")
    return 0


def check():
    md = README.read_text(encoding="utf-8")
    rows = parse_tables(md)
    data = load_json(ENTRIES)
    if data is None:
        print("FAIL: entries.json missing or unparseable")
        return 1
    errs = []
    if len(rows) != len(data):
        errs.append(f"row count README={len(rows)} entries.json={len(data)}")
    key = lambda e: (e.get("name"), e.get("url"), e.get("type"))
    missing = [key(e) for e in rows if key(e) not in {key(x) for x in data}]
    extra = [key(e) for e in data if key(e) not in {key(x) for x in rows}]
    if missing:
        errs.append(f"{len(missing)} README rows missing from entries.json (e.g. {missing[0]})")
    if extra:
        errs.append(f"{len(extra)} entries.json rows missing from README (e.g. {extra[0]})")
    for e in data:
        if not e.get("url"):
            errs.append(f"entry without url: {e.get('name')}")
    domains = sorted({e.get("domain", "") for e in data if e.get("domain")})
    if len(domains) != 7:
        errs.append(f"expected 7 domain sections, found {len(domains)}: {domains}")
    if errs:
        for x in errs:
            print("FAIL:", x)
        return 1
    print(f"OK: {len(rows)} README rows == {len(data)} entries.json rows; {len(domains)} sections")
    return 0


def refresh():
    rows = parse_tables(README.read_text(encoding="utf-8"))
    slugs = sorted({r["github"] for r in rows if r["github"]})
    print(f"verifying {len(slugs)} unique GitHub repos via gh api ...")
    res = verify_slugs(slugs)
    ok = {s: v for s, v in res.items() if v}
    dead = [s for s, v in res.items() if not v]
    today = time.strftime("%Y-%m-%d")
    LINKCHECK.write_text(json.dumps({"retrieved": today, "dead": dead, "ok": ok},
                                    ensure_ascii=False, indent=1), encoding="utf-8")
    data = load_json(ENTRIES) or []
    drift = 0
    for e in data:
        s = e.get("github")
        if s and s in ok:
            e["verified"] = True
            e["stars_verified"] = ok[s]["stars"]
            e["archived"] = ok[s]["archived"]
            e["pushed_at"] = ok[s]["pushed_at"]
            e["license"] = ok[s]["license"]
            e["verified_on"] = today
            try:
                if e.get("stars", "").isdigit() and int(e["stars"]) != ok[s]["stars"]:
                    drift += 1
            except ValueError:
                pass
    ENTRIES.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"verified {len(ok)}/{len(slugs)} | dead: {len(dead)} | star drift vs README table: {drift}")
    for d in dead[:20]:
        print("  DEAD:", d)
    return 0 if not dead else 1


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--check":
        sys.exit(check())
    if arg == "--refresh":
        sys.exit(refresh())
    sys.exit(build())

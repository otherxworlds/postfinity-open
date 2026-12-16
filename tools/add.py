#!/usr/bin/env python3
"""Add a brand and the accounts it should watch, scan them and rebuild the dashboard, in one command.

Usage:
  python3 tools/add.py "Brand name" @handle https://www.youtube.com/@channel ... [--desc "One line about the brand"]

The brand is created if it doesn't exist yet. Accounts are TikTok handles (@name), or TikTok/YouTube
profile or video links. Adding an account that's already there rescans it. Same as the dashboard's
"+ New brand" and "Add and scan", without the browser.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # print UTF-8 everywhere, Windows included (captions have emoji)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from serve import BRANDS, ROOT, add_profile, create_brand, profile_url, rebuild  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brand", help="brand name (created if new)")
    ap.add_argument("accounts", nargs="*", help="@handle or TikTok/YouTube profile links")
    ap.add_argument("--desc", default="", help="one-line description for a new brand")
    a = ap.parse_args()

    slug = re.sub(r"[^a-z0-9]+", "-", a.brand.lower()).strip("-")
    if not (BRANDS / slug / "brand.md").exists():  # a renamed brand keeps its folder: match its display name too
        want = a.brand.strip().lower()
        for md in BRANDS.glob("*/brand.md") if BRANDS.exists() else []:
            first = next((l[2:].strip() for l in md.read_text(encoding="utf-8").splitlines() if l.startswith("# ")), "")
            if first.lower() == want:
                slug = md.parent.name
                break
    if not (BRANDS / slug / "brand.md").exists():
        slug, err = create_brand(a.brand, a.desc)
        if err:
            sys.exit(err)
        print(f"Created brand {a.brand} (brands/{slug}/)")

    failed = []
    for raw in a.accounts:
        url = profile_url(raw)
        if not url:
            print(f"Skipped {raw}: use a TikTok handle (@name) or a TikTok/YouTube profile link", file=sys.stderr)
            failed.append(raw)
            continue
        add_profile(slug, url)
        print(f"Scanning {url} ...", flush=True)
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "scan-profile.py"), slug, url], cwd=ROOT)
        if r.returncode != 0:
            failed.append(raw)
    rebuild()
    print(f"Done. Open the dashboard: python3 tools/serve.py, then http://localhost:8765/#/b/{slug}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

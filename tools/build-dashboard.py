#!/usr/bin/env python3
"""Collect every brand's latest scans into dashboard/data.js for dashboard/index.html.

Usage: python3 tools/build-dashboard.py
tools/serve.py runs it after every change. Opening dashboard/index.html as a file also works for
browsing (adding brands and accounts needs tools/serve.py).
"""
import json
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRANDS = ROOT / "brands"
OUT = ROOT / "dashboard" / "data.js"


def posted_ts(p):
    if p.get("timestamp"):
        return int(p["timestamp"])
    if p.get("upload_date"):
        return int(datetime.strptime(str(p["upload_date"]), "%Y%m%d").replace(tzinfo=timezone.utc).timestamp())
    return None


def parse_brand_md(path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    name = next((l[2:].strip() for l in lines if l.startswith("# ")), path.parent.name)
    desc = ""
    for l in lines[1:]:
        if l.startswith("#"):
            break
        if l.strip():
            desc = l.strip()
            break
    notes = {}
    for m in re.finditer(r"https://www\.(tiktok|youtube)\.com/@([A-Za-z0-9._-]+)(?::[ \t]*(.*))?", text):
        notes[f"{m.group(1)}-{m.group(2)}"] = re.sub(r"\s*\([^)]*\)\s*$", "", m.group(3) or "").strip()
    instagram = []
    m = re.search(r"### Instagram.*?\n\n(.+?)\n", text, re.S)
    if m:
        instagram = [s.strip(" .") for s in m.group(1).split(",") if s.strip()]
    return name, desc, notes, instagram


def slim(p, med, rel):
    ts = posted_ts(p)
    return {
        "id": p["id"],
        "url": p["url"],
        "title": (p.get("title") or "").strip(),
        "views": p.get("view_count"),
        "likes": p.get("like_count"),
        "comments": p.get("comment_count"),
        "shares": p.get("repost_count"),
        "saves": p.get("save_count"),
        "ts": ts,
        "dur": p.get("duration"),
        "track": p.get("track"),
        "x": round(p["view_count"] / med, 1) if med and p.get("view_count") is not None else None,
        "thumb": f"{rel}/{p['thumb']}" if p.get("thumb") else None,
    }


def main():
    now = int(datetime.now(timezone.utc).timestamp())
    brands = []
    for bdir in sorted(d for d in BRANDS.iterdir() if d.is_dir()) if BRANDS.exists() else []:
        md = bdir / "brand.md"
        if not md.exists():
            continue
        name, desc, notes, instagram = parse_brand_md(md)
        breakdowns = {f.stem: f"../brands/{bdir.name}/breakdowns/{f.name}"
                      for f in (bdir / "breakdowns").glob("*.md")} if (bdir / "breakdowns").exists() else {}
        accounts = []
        scans = bdir / "scans"
        for adir in sorted(d for d in scans.iterdir() if d.is_dir()) if scans.exists() else []:
            dates = sorted(d for d in adir.iterdir() if (d / "posts.json").exists())
            if not dates:
                continue
            latest = dates[-1]
            posts = [p for p in json.loads((latest / "posts.json").read_text(encoding="utf-8")) if p.get("view_count") is not None]
            if not posts:
                continue
            med = statistics.median(p["view_count"] for p in posts)
            rel = f"../brands/{bdir.name}/scans/{adir.name}/{latest.name}"
            platform, _, handle = adir.name.partition("-")
            all_s = [slim(p, med, rel) for p in posts]
            for s in all_s:
                s["breakdown"] = breakdowns.get(f"{platform}-{s['id']}")
            by_views = sorted(all_s, key=lambda s: s["views"], reverse=True)
            tss = [s["ts"] for s in all_s if s["ts"]]
            accounts.append({
                "key": adir.name,
                "platform": platform,
                "handle": handle,
                "note": notes.get(adir.name, ""),
                "profile": f"https://www.tiktok.com/@{handle}" if platform == "tiktok" else f"https://www.youtube.com/@{handle}",
                "scanned": latest.name,
                "count": len(all_s),
                "median": med,
                "best": by_views[0]["views"],
                "first": min(tss) if tss else None,
                "last": max(tss) if tss else None,
                "outliers": sum(1 for s in all_s if s["x"] and s["x"] >= 3),
                "top": by_views[:24],
                "featured": [s for s in all_s if (s["x"] and s["x"] >= 3) or (s["ts"] and now - s["ts"] < 30 * 86400)],
                "points": [[s["ts"], s["views"], s["id"]] for s in all_s if s["ts"]],
            })
        brands.append({"slug": bdir.name, "name": name, "desc": desc, "accounts": accounts,
                       "instagram": instagram, "breakdowns": len(breakdowns)})
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("window.DASH = " + json.dumps({"built": now, "brands": brands}, ensure_ascii=False) + ";\n", encoding="utf-8")
    n = sum(len(b["accounts"]) for b in brands)
    print(f"Dashboard data: {len(brands)} brands, {n} accounts -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

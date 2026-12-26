#!/usr/bin/env python3
"""Scan a TikTok or YouTube Shorts profile and rank its posts.

Usage:
  python3 tools/scan-profile.py BRAND PROFILE_URL [--max 300] [--days 7] [--top 10]
  python3 tools/scan-profile.py BRAND --from-json posts.json --profile NAME   # e.g. Instagram, collected in the browser

Writes brands/BRAND/scans/<platform>-<handle>/<YYYY-MM-DD>/posts.json and report.md:
  - best of all time (by views), with each post's "x median" outlier score
  - outliers: posts at 3x the profile's median views or more
  - this week's best: posted in the last --days days, ranked by views per day

Views are totals. "This week" means posted this week, not views gained this week.
Needs yt-dlp (brew install yt-dlp). Instagram profiles are not supported by yt-dlp:
collect them another way and pass --from-json (a list of objects with url, title,
view_count, like_count, comment_count, timestamp or upload_date, duration).
"""
import argparse
import filecmp
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # print UTF-8 everywhere, Windows included (captions have emoji)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
KEEP = ["id", "url", "title", "view_count", "like_count", "comment_count", "repost_count", "save_count",
        "timestamp", "upload_date", "duration", "track", "artists"]


def cover_url(e):
    for t in e.get("thumbnails") or []:
        if t.get("id") in ("cover", "originCover") and t.get("url"):
            return t["url"]
    th = e.get("thumbnails") or []
    return (th[-1].get("url") if th else None) or e.get("thumbnail")


def platform_and_handle(url):
    u = url.lower()
    if "tiktok.com" in u:
        m = re.search(r"tiktok\.com/@([^/?#]+)", url)
        return "tiktok", m.group(1) if m else "profile"
    if "youtube.com" in u or "youtu.be" in u:
        m = re.search(r"youtube\.com/(?:@|c/|channel/|user/)([^/?#]+)", url)
        return "youtube", m.group(1) if m else "channel"
    if "instagram.com" in u:
        sys.exit("Instagram profiles aren't supported by yt-dlp. Collect the posts another way and use --from-json.")
    sys.exit(f"Unsupported profile URL: {url}")


def ytdlp_json(args):
    r = subprocess.run(["yt-dlp", "--encoding", "utf-8", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "yt-dlp failed")
    return json.loads(r.stdout)


def fetch(url, platform, limit):
    if platform == "youtube" and "/shorts" not in url and "/videos" not in url:
        url = url.rstrip("/") + "/shorts"
    print(f"Listing up to {limit} posts from {url} ...", file=sys.stderr)
    data = ytdlp_json(["--flat-playlist", "--playlist-end", str(limit), "-J", url])
    posts = [{**{k: e.get(k) for k in KEEP}, "cover": cover_url(e)} for e in data.get("entries") or []]
    missing = [p for p in posts if not p.get("timestamp") and not p.get("upload_date")]
    if missing:  # YouTube's quick listing has no dates: look each video up
        print(f"Looking up dates for {len(missing)} posts ...", file=sys.stderr)

        def detail(p):
            try:
                d = ytdlp_json(["-J", "--skip-download", "--no-warnings", p["url"]])
                for k in KEEP:
                    if p.get(k) is None and d.get(k) is not None:
                        p[k] = d[k]
                p["cover"] = p.get("cover") or d.get("thumbnail")
            except Exception as e:  # keep the post without a date
                print(f"  {p['url']}: {e}", file=sys.stderr)

        with ThreadPoolExecutor(6) as ex:
            list(ex.map(detail, missing))
    return posts


def posted_at(p):
    if p.get("timestamp"):
        return datetime.fromtimestamp(p["timestamp"], timezone.utc)
    if p.get("upload_date"):
        return datetime.strptime(str(p["upload_date"]), "%Y%m%d").replace(tzinfo=timezone.utc)
    return None


def fmt_n(n):
    if n is None:
        return "–"
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= div:
            return f"{n / div:.1f}".rstrip("0").rstrip(".") + suf
    return str(int(n))


def clean(t, n=70):
    t = re.sub(r"\s+", " ", (t or "").replace("|", "/")).strip()
    return t if len(t) <= n else t[: n - 1] + "…"


def table(rows, now, med, extra=None):
    head = "| # | Posted | Views | Likes | Comments | x median | Length | Caption |"
    sep = "| --- | --- | --- | --- | --- | --- | --- | --- |"
    if extra:
        head = head.replace("| Views |", f"| Views | {extra[0]} |")
        sep += " --- |"
    out = [head, sep]
    for i, p in enumerate(rows, 1):
        d = posted_at(p)
        x = f"{p['view_count'] / med:.1f}x" if med and p.get("view_count") else "–"
        cells = [str(i), d.strftime("%Y-%m-%d") if d else "?", fmt_n(p.get("view_count"))]
        if extra:
            cells.append(extra[1](p))
        cells += [fmt_n(p.get("like_count")), fmt_n(p.get("comment_count")), x,
                  f"{int(p['duration'])}s" if p.get("duration") else "–",
                  f"[{clean(p.get('title')) or 'post'}]({p['url']})"]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def report(posts, profile, platform, days, top, now):
    viewed = [p for p in posts if p.get("view_count") is not None]
    med = statistics.median(p["view_count"] for p in viewed) if viewed else 0
    dates = [d for d in map(posted_at, posts) if d]
    best = sorted(viewed, key=lambda p: p["view_count"], reverse=True)[:top]
    outliers = sorted([p for p in viewed if med and p["view_count"] >= 3 * med],
                      key=lambda p: p["view_count"], reverse=True)
    recent = [p for p in viewed if posted_at(p) and (now - posted_at(p)).total_seconds() <= days * 86400]

    def per_day(p):
        age = max((now - posted_at(p)).total_seconds() / 86400, 0.5)
        return p["view_count"] / age

    recent.sort(key=per_day, reverse=True)
    lines = [
        f"# {profile} ({platform}): top performers",
        "",
        f"Scanned {now:%Y-%m-%d %H:%M} UTC. {len(posts)} posts"
        + (f", posted {min(dates):%Y-%m-%d} to {max(dates):%Y-%m-%d}" if dates else "")
        + f". Median views: **{fmt_n(med)}**.",
        "",
        "\"x median\" is a post's views divided by this profile's median. Views are totals, so",
        "\"this week\" means posted this week, ranked by views per day since posting.",
        "",
        f"## Best of all time (top {len(best)} by views)",
        "",
        table(best, now, med),
        "",
        f"## Outliers (3x median or more): {len(outliers)}",
        "",
        table(outliers, now, med) if outliers else "None in this scan.",
        "",
        f"## This week's best (posted in the last {days} days): {len(recent)} posts",
        "",
        table(recent[:top], now, med, ("Views/day", lambda p: fmt_n(per_day(p)))) if recent else "No posts in this window.",
        "",
        "## Hook breakdowns",
        "",
        "Breakdowns of the winners go in `../../../breakdowns/` (one file per post).",
        "",
    ]
    return "\n".join(lines)


COVER_WIDTH = 480       # pixels; the dashboard shows covers smaller than this
COVER_BIG = 150_000     # bytes; a cover above this is worth shrinking


def is_cover(f):
    return f.is_file() and f.stat().st_size >= 1000


def shrink_cover(f):
    """Make a large cover COVER_WIDTH wide (platforms send up to 15 MB). It stays as it is if that doesn't work."""
    size = f.stat().st_size
    if size < COVER_BIG:
        return
    tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
    try:
        if shutil.which("ffmpeg"):
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(f), "-frames:v", "1", "-vf", f"scale='min({COVER_WIDTH},iw)':-2",
                   "-c:v", "mjpeg", "-q:v", "4", "-f", "image2", "-update", "1", str(tmp)]
        elif shutil.which("sips"):  # every Mac has it
            r = subprocess.run(["sips", "-g", "pixelWidth", str(f)], capture_output=True, text=True, timeout=60)
            m = re.search(r"pixelWidth: (\d+)", r.stdout)
            if not m or int(m.group(1)) <= COVER_WIDTH:
                return
            cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "75", "--resampleWidth", str(COVER_WIDTH),
                   str(f), "--out", str(tmp)]
        else:
            return
        r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
        if r.returncode == 0 and is_cover(tmp) and tmp.stat().st_size < size * 0.7:
            os.replace(tmp, f)
    except (OSError, subprocess.TimeoutExpired):
        pass
    finally:
        tmp.unlink(missing_ok=True)


def share_cover(src, dst):
    """Make dst the same file as src, so both take the space of one. A disk without links gets a copy."""
    tmp = dst.with_name(f"{dst.name}.{os.getpid()}.tmp")
    try:
        try:
            os.link(src, tmp)
        except OSError:
            if dst.exists() and filecmp.cmp(src, dst, shallow=False):
                return
            shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    except OSError:
        pass  # dst is in use (Windows): the next scan does it
    finally:
        tmp.unlink(missing_ok=True)


def tidy_covers(account_dir):
    """Keep one small cover per post: the newest, shared by every daily scan of this account that shows the post."""
    days = {}
    for f in account_dir.glob("*/thumbs/*.jpg"):
        days.setdefault(f.name, []).append(f)

    def tidy(files):
        files.sort(key=lambda f: f.parent.parent.name, reverse=True)
        keep = next((f for f in files if is_cover(f)), None)
        if not keep:
            return
        shrink_cover(keep)
        for f in files:
            if not os.path.samefile(f, keep):
                share_cover(keep, f)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(tidy, days.values()))


def save_thumbs(posts, folder, top):
    """Download covers for the posts the report and dashboard show (cover links expire)."""
    viewed = [p for p in posts if p.get("view_count") is not None and p.get("cover")]
    if not viewed:
        return
    med = statistics.median(p["view_count"] for p in viewed)
    now = datetime.now(timezone.utc)
    pick = sorted(viewed, key=lambda p: p["view_count"], reverse=True)[: max(top, 24)]
    pick += [p for p in viewed if p["view_count"] >= 3 * med]
    pick += [p for p in viewed if posted_at(p) and (now - posted_at(p)).days < 14]
    folder.mkdir(exist_ok=True)

    def get(p):
        f = folder / f"{p['id']}.jpg"
        if not f.exists():
            r = subprocess.run(["curl", "-fsSL", "--max-time", "20", "-o", str(f), p["cover"]])
            if r.returncode != 0:
                f.unlink(missing_ok=True)
            elif f.exists():
                shrink_cover(f)
        if f.exists():
            p["thumb"] = f"thumbs/{f.name}"

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(get, {p["id"]: p for p in pick}.values()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brand")
    ap.add_argument("url", nargs="?")
    ap.add_argument("--from-json", help="posts collected another way (e.g. Instagram)")
    ap.add_argument("--profile", help="profile name when using --from-json")
    ap.add_argument("--platform", default="instagram", help="platform name when using --from-json")
    ap.add_argument("--max", type=int, default=300, help="most posts to list (default 300)")
    ap.add_argument("--days", type=int, default=7, help="window for 'this week' (default 7)")
    ap.add_argument("--top", type=int, default=10, help="rows per table (default 10)")
    a = ap.parse_args()

    if a.from_json:
        posts = json.loads(Path(a.from_json).read_text(encoding="utf-8"))
        platform, handle = a.platform, (a.profile or Path(a.from_json).stem)
    elif a.url:
        platform, handle = platform_and_handle(a.url)
        posts = fetch(a.url, platform, a.max)
    else:
        ap.error("give a profile URL or --from-json")

    now = datetime.now(timezone.utc)
    brand_dir = ROOT / "brands" / a.brand
    if not brand_dir.exists():
        sys.exit(f"No brand folder {brand_dir}. Add the brand from the dashboard (python3 tools/serve.py) first.")
    out = brand_dir / "scans" / f"{platform}-{handle}" / now.strftime("%Y-%m-%d")
    out.mkdir(parents=True, exist_ok=True)
    save_thumbs(posts, out / "thumbs", a.top)
    tidy_covers(out.parent)
    (out / "posts.json").write_text(json.dumps(posts, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "report.md").write_text(report(posts, "@" + handle.lstrip("@"), platform, a.days, a.top, now), encoding="utf-8")
    print(out / "report.md")


if __name__ == "__main__":
    main()

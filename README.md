# PostFinity Open

See which posts are working for your competitors on TikTok and YouTube Shorts.

Add a brand, add the competitor accounts it should watch, and PostFinity ranks their posts:

- **This week:** posted in the last 7, 14 or 30 days, ranked by views per day.
- **Outliers:** posts at 3× or more of the account's usual (median) views. They beat that creator's normal, so they're the ones worth studying.
- **Best of all time:** each account's most-viewed posts.

Each account also gets a chart of views per post over time.

## Setup

You need Python 3 and [yt-dlp](https://github.com/yt-dlp/yt-dlp), which reads the public post lists.

```bash
brew install yt-dlp
```

## Run it

```bash
python3 tools/serve.py
```

Then open http://localhost:8765/ and click **+ New brand**. On the brand's **Accounts** tab, paste a TikTok or YouTube profile link (or any video link from it) and click **Add and scan**. Adding the same profile again rescans it.

Everything stays on your computer: brands and scans are saved in `brands/`, one folder per brand.

## Command line

```bash
python3 tools/scan-profile.py BRAND-SLUG https://www.tiktok.com/@handle   # scan one profile
python3 tools/build-dashboard.py                                          # rebuild the dashboard data
```

Each scan also writes a Markdown report to `brands/<brand>/scans/<platform>-<handle>/<date>/report.md`.

Instagram profiles can't be read by yt-dlp. If you collect posts another way, pass them as JSON:
`python3 tools/scan-profile.py BRAND --from-json posts.json --profile handle`.

# PostFinity Open

See which posts are working for your competitors on TikTok and YouTube Shorts.

![The PostFinity Open dashboard: each brand's competitors and their best posts this week](docs/dashboard.jpg)

Add a brand, add the competitor accounts it should watch, and PostFinity ranks their posts:

- **This week:** posted in the last 7, 14 or 30 days, ranked by views per day.
- **Outliers:** posts at 3× or more of the account's usual (median) views. They beat that creator's normal, so they're the ones worth studying.
- **Best of all time:** each account's most-viewed posts.

Each account also gets a chart of views per post over time.

## Set it up with Claude or ChatGPT (easiest)

Open an AI that can run things on your computer: **Claude Code** (the Code tab in the Claude desktop app, or `claude` in Terminal) or **ChatGPT's Codex** (the Codex app or `codex` in Terminal). Ordinary chat in a browser can't do this. Paste this, with your own brand and accounts:

```text
Install PostFinity Open from github.com/otherxworlds/postfinity-open (follow its AGENTS.md) and add my brands
```

It asks for your brand names and the competitor accounts to watch (or suggests some). You can also give them up front: *"…and add my brand My Brand watching @competitor1 and @competitor2"*.

The AI reads the repo's setup notes (`AGENTS.md`), installs it in a `postfinity-open` folder in your home folder, installs `yt-dlp` if needed, scans the accounts and opens the dashboard. Afterwards you can ask it things like "add @another to My Brand" or "what's working for my competitors this week?".

## Set it up yourself

You need Python 3 and [yt-dlp](https://github.com/yt-dlp/yt-dlp), which reads the public post lists.

```bash
brew install yt-dlp
```

No Homebrew? Use `python3 -m pip install --user yt-dlp`. If scans start failing, update yt-dlp (`brew upgrade yt-dlp`): TikTok and YouTube change often. On Windows, use `python` where these steps say `python3`.

## Run it

```bash
python3 tools/serve.py
```

Then open http://localhost:8765/ and click **+ New brand**. On the brand's **Accounts** tab, paste a TikTok or YouTube profile link (or any video link from it) and click **Add and scan**. Adding the same profile again rescans it.

Everything stays on your computer: brands and scans are saved in `brands/`, one folder per brand. The only thing ever sent to us is your email, and only if you choose **Get updates** in the sidebar.

## Command line

```bash
python3 tools/add.py "My Brand" @handle1 @handle2                        # add a brand + accounts and scan them
python3 tools/scan-profile.py BRAND-SLUG https://www.tiktok.com/@handle   # scan one profile
python3 tools/build-dashboard.py                                          # rebuild the dashboard data
```

Each scan also writes a Markdown report to `brands/<brand>/scans/<platform>-<handle>/<date>/report.md`.

Instagram profiles can't be read by yt-dlp. If you collect posts another way, pass them as JSON:
`python3 tools/scan-profile.py BRAND --from-json posts.json --profile handle`.

## License

MIT: free to use, change and build on. See [LICENSE](LICENSE). The PostFinity name and logo aren't covered by the license.

Built something on it? Tell us. We'd love to feature it.

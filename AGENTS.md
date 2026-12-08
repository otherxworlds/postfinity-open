# PostFinity Open: instructions for AI coding agents

You're helping someone run PostFinity on their own computer. It scans public TikTok and YouTube Shorts accounts
and shows which posts beat each account's usual views. Most users aren't developers: do the setup for them,
explain in plain words, and keep answers short.

## Set up (once)

1. Check Python 3: `python3 --version`. If it's missing on a Mac, install it with `xcode-select --install`
   or from python.org (ask before installing).
2. Check yt-dlp: `yt-dlp --version`. If it's missing, install it: `brew install yt-dlp` on a Mac with
   Homebrew, otherwise `python3 -m pip install --user yt-dlp`. Ask before installing.
3. No other packages, keys or accounts are needed. Everything stays on this computer.

## First run

If the user just asked to install it ("install PostFinity Open and add my brands"), do the setup above, then
ask in one short message:

- the name of each brand (theirs, or ones they make content for), with an optional one-line description;
- the competitor accounts each brand should watch (TikTok handles, or TikTok/YouTube links). If they don't
  know, offer to suggest a few accounts in the same niche and confirm them before scanning.

Then add every brand as below and open the dashboard.

## When the user gives you a brand and handles

Run one command from the repo folder for each brand. It creates the brand if needed, scans each account and rebuilds the
dashboard:

```bash
python3 tools/add.py "Brand name" @handle1 @handle2 https://www.youtube.com/@channel --desc "One line about the brand"
```

- Accounts can be TikTok handles (`@name`), or TikTok/YouTube profile or video links.
- If the user only gives their own handle, ask which competitor accounts to watch, or suggest a few
  accounts in the same niche and confirm them before scanning.
- Each account takes up to a minute or two. Instagram can't be scanned (yt-dlp doesn't support it).
- Adding an account that's already there rescans it.

## Show the dashboard

Start the local server in the background and open the page:

```bash
python3 tools/serve.py          # then open http://localhost:8765/
```

The dashboard has the same "+ New brand" and "Add and scan" buttons, so the user can carry on without you.

## Answering questions about the results

Each scan writes `brands/<brand>/scans/<platform>-<handle>/<date>/report.md` (best of all time, outliers at 3x
the account's median views or more, and this week's best by views per day) and `posts.json` (every post's
stats). Read those to answer questions like "what's working for my competitors this week?". Views are totals,
so "this week" means posted this week.

## Rules

- Don't commit or upload anything in `brands/` or `dashboard/data.js`: it's the user's own research.
- Copy formats (structure, pacing, hooks), never other people's footage.

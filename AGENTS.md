# PostFinity Open: instructions for AI coding agents

You're helping someone run PostFinity on their own computer. It scans public TikTok and YouTube Shorts accounts
and shows which posts beat each account's usual views. Most users aren't developers: do the setup for them,
explain in plain words, and keep answers short.

## Set up (once)

1. Put the repo somewhere permanent: `git clone https://github.com/otherxworlds/postfinity-open.git ~/postfinity-open`
   (if that folder already exists, use it). Never install it in a temporary or per-session folder: the user's
   brands and scans live inside the repo folder and would be lost. Run every command below from this folder.
2. Check Python 3: `python3 --version`. If it's missing on a Mac, install it with `xcode-select --install`
   or from python.org (ask before installing). On Windows the command may be `python` instead of `python3`;
   use whichever works in the commands below.
3. Check yt-dlp: `yt-dlp --version`. If it's missing, install it: `brew install yt-dlp` on a Mac with
   Homebrew, otherwise `python3 -m pip install --user yt-dlp`. Ask before installing.
4. No other packages, keys or accounts are needed. Everything stays on this computer.

## First run

If the user just asked to install it ("install PostFinity Open and add my brands"), do the setup above, then
ask in one short message:

- the name of each brand (theirs, or ones they make content for), with an optional one-line description;
- the competitor accounts each brand should watch (TikTok handles, or TikTok/YouTube links). If they don't
  know, offer to suggest a few accounts in the same niche and confirm them before scanning.

If you can already see the user's projects (for example a list of their recent project folders, or the folder
you're running in), suggest the ones that look like apps, products or brands as brands to add, by name, and let
them pick. Group folders that are clearly the same brand (e.g. `MyApp-Web` and `MyApp-iOS`). Don't search their
disk for projects. Once they pick one, you may read that project's README to write its one-line description and
to suggest competitors in its niche.

Don't report setup steps that needed nothing. Only mention something you actually installed, or a problem.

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
- If a scan fails, yt-dlp is probably out of date (TikTok and YouTube change often). Update it with
  `brew upgrade yt-dlp`, or `python3 -m pip install --user -U yt-dlp` if it came from pip, then scan again.

## Show the dashboard

Start the local server in the background and open the page:

```bash
python3 tools/serve.py          # then open http://localhost:8765/
```

If port 8765 is already in use, check whether it's PostFinity already running (http://localhost:8765/ shows the
dashboard). If it's something else, start it on another port, e.g. `python3 tools/serve.py --port 8766`.

The dashboard has the same "+ New brand" and "Add and scan" buttons, so the user can carry on without you.

## Answering questions about the results

Each scan writes `brands/<brand>/scans/<platform>-<handle>/<date>/report.md` (best of all time, outliers at 3x
the account's median views or more, and this week's best by views per day) and `posts.json` (every post's
stats). Read those to answer questions like "what's working for my competitors this week?". Views are totals,
so "this week" means posted this week.

## Rules

- Don't commit or upload anything in `brands/` or `dashboard/data.js`: it's the user's own research.
- Copy formats (structure, pacing, hooks), never other people's footage.

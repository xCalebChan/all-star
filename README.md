# Courtside · All-Star Ladder

A current-season, explainable NBA All-Star ladder built on the original project. The previous scripts and documentation remain in [`legacy/`](legacy/).

## What it does

- Pulls regular-season player statistics and team records from ESPN's public NBA feeds for **2026–27**. NBA Stats is retained as a fallback.
- At **3:00 AM America/Toronto**, checks whether games finished the previous local day. It refreshes the snapshot only when at least one game is final.
- Publishes player headshots, rank, scoring and playmaking stats, rebounds, steals, blocks, shooting, team record, ladder index, strengths and statistical watch-outs to the responsive website.
- Shows the top five in each conference as a stat-led starter watch, the top 12 as the All-Star line, and ranks 13–15 as injury-replacement watches. Official fan/player/media votes are not in the data feed.
- Includes a draft view whose East and West selections are saved in a browser cookie, plus weekly ranking snapshots and week-over-week movers.
- Uses an explainable within-season impact index. It is a ranking aid, not an official selection or a probability of receiving votes.
- Does not invent fan-vote totals. Official vote results are shown only if a future source is wired in.

The existing repository did not include its historical CSV training files. The live site therefore runs a transparent season-relative index, rather than pretending the old supervised model was trained on data that is absent. The archived predictor scripts are available for future historical-model work.

## First refresh

The workflow supports a manual kickoff. In GitHub, open **Actions → Refresh All-Star ladder → Run workflow**. A manual run fetches stats even if the previous day had no games. Scheduled runs start publishing after the first game day.

The NBA Stats API can occasionally throttle requests, so ESPN is the primary stats source. A failed refresh leaves the last successful snapshot in place.

Each successful refresh updates the current ISO-week snapshot in `site/data/history/`. The history section compares weekly conference ranks; it begins with the first stored week and accumulates as the season continues.

## Website

The site is a static app in `site/` and reads `site/data/ladder.json`. The included `vercel.json` publishes that folder at the domain root. Import this repository into Vercel with the repository root as the project root; no build command is needed. Vercel can then deploy on each push, including the daily ladder snapshot commits.

For local preview, serve the repository root so the relative JSON endpoint resolves:

```bash
python -m http.server 8000
```

Then open `http://localhost:8000/site/`.

## Local data refresh

Python 3.10 or newer is required.

```bash
pip install -r requirements.txt
python -m allstar.refresh --force
```

The season can be changed with `NBA_SEASON`, for example `NBA_SEASON=2027-28`.

## Schedule details

GitHub Actions schedules use UTC. The workflow runs at both 07:00 and 08:00 UTC so one run aligns with 3 AM Toronto time through daylight-saving changes; a timezone check skips the other run. GitHub may delay scheduled runs during busy periods. The scheduler requires Actions to be enabled and the workflow on the default branch.

"""Fetch completed-game season stats and update the static ladder payload."""
from __future__ import annotations

import argparse
import json
import logging
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from nba_api.stats.endpoints import leaguedashplayerstats

from .model import score_players

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "site" / "data" / "ladder.json"
HISTORY_DIR = ROOT / "site" / "data" / "history"
HISTORY_INDEX = HISTORY_DIR / "index.json"
TORONTO = ZoneInfo("America/Toronto")
WEST_TEAMS = {"DEN", "MIN", "OKC", "LAC", "DAL", "PHX", "NOP", "NO", "LAL", "SAC", "GSW", "GS", "HOU", "UTA", "MEM", "POR", "SAS", "SA"}


def season_for_day(day: date) -> str:
    start_year = day.year if day.month >= 10 else day.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


SEASON = os.getenv("NBA_SEASON") or season_for_day(datetime.now(TORONTO).date())
NBA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Accept": "application/json, text/plain, */*",
}
LOG = logging.getLogger("allstar.refresh")


def _number(item: dict, key: str) -> float:
    value = item.get(key)
    return 0.0 if pd.isna(value) else float(value)


def completed_games(game_day: date) -> int:
    url = f"https://cdn.nba.com/static/json/liveData/scoreboard/scoreboard_{game_day:%Y%m%d}.json"
    try:
        response = requests.get(url, headers=NBA_HEADERS, timeout=20)
        response.raise_for_status()
        games = response.json().get("scoreboard", {}).get("games", [])
        return sum(1 for game in games if game.get("gameStatus") == 3)
    except requests.RequestException as nba_error:
        # ESPN is used only as a scoreboard fallback; player stats still come from NBA Stats.
        fallback = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
        try:
            response = requests.get(fallback, params={"dates": game_day.strftime("%Y%m%d")}, headers=NBA_HEADERS, timeout=20)
            response.raise_for_status()
            events = response.json().get("events", [])
            return sum(
                1 for event in events
                if event.get("status", {}).get("type", {}).get("completed") is True
            )
        except requests.RequestException as espn_error:
            raise RuntimeError(f"Both NBA and ESPN scoreboards failed ({nba_error}; {espn_error})") from espn_error


def fetch_stats() -> pd.DataFrame:
    """Fetch the season leaderboard from ESPN, which is reachable in CI.

    NBA Stats remains a fallback because its public endpoint can time out on
    hosted runners even when the scoreboard CDN is available.
    """
    try:
        return fetch_espn_stats()
    except Exception as espn_error:
        LOG.warning("ESPN stats feed failed; trying NBA Stats: %s", espn_error)

    last_error = None
    for attempt in range(3):
        try:
            endpoint = leaguedashplayerstats.LeagueDashPlayerStats(
                season=SEASON,
                season_type_all_star="Regular Season",
                measure_type_detailed_defense="Base",
                per_mode_detailed="PerGame",
                timeout=50,
            )
            return endpoint.get_data_frames()[0]
        except Exception as error:  # NBA stats endpoint can intermittently throttle clients.
            last_error = error
            LOG.warning("NBA stats attempt %d failed: %s", attempt + 1, error)
            if attempt < 2:
                time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"Could not fetch NBA player stats: {last_error}")


def fetch_espn_stats() -> pd.DataFrame:
    api_root = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba"
    params = {
        "region": "us", "lang": "en", "contentorigin": "espn",
        "limit": 100, "page": 1, "season": int(SEASON.split("-")[0]) + 1,
        "seasontype": 2,
    }
    response = requests.get(f"{api_root}/statistics/byathlete", params=params, headers=NBA_HEADERS, timeout=25)
    response.raise_for_status()
    first_page = response.json()
    category_names = {category["name"]: category["names"] for category in first_page.get("categories", [])}
    total_pages = int(first_page.get("pagination", {}).get("pages", 1))
    athletes = list(first_page.get("athletes", []))
    for page in range(2, total_pages + 1):
        params["page"] = page
        response = requests.get(f"{api_root}/statistics/byathlete", params=params, headers=NBA_HEADERS, timeout=25)
        response.raise_for_status()
        athletes.extend(response.json().get("athletes", []))

    standings_url = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings"
    standings_response = requests.get(standings_url, params={"season": params["season"]}, headers=NBA_HEADERS, timeout=25)
    standings_response.raise_for_status()
    team_records = {}
    for conference in standings_response.json().get("children", []):
        for entry in conference.get("standings", {}).get("entries", []):
            team = entry.get("team", {})
            record = {stat.get("name"): stat.get("value") for stat in entry.get("stats", [])}
            record["conference"] = conference.get("abbreviation")
            team_records[team.get("abbreviation", "")] = record

    rows = []
    for entry in athletes:
        athlete = entry.get("athlete", {})
        values = {}
        for category in entry.get("categories", []):
            names = category_names.get(category.get("name"), [])
            values.update(zip(names, category.get("values", [])))
        team = athlete.get("teamShortName", "")
        record = team_records.get(team, {})
        rows.append({
            "PLAYER_ID": athlete.get("id"),
            "PLAYER_NAME": athlete.get("displayName", "Unknown"),
            "TEAM_ABBREVIATION": team,
            "CONFERENCE": record.get("conference"),
            "PLAYER_POSITION": athlete.get("position", {}).get("abbreviation", ""),
            "GP": values.get("gamesPlayed", 0),
            "MIN": values.get("avgMinutes", 0),
            "PTS": values.get("avgPoints", 0),
            "REB": values.get("avgRebounds", 0),
            "AST": values.get("avgAssists", 0),
            "STL": values.get("avgSteals", 0),
            "BLK": values.get("avgBlocks", 0),
            "FG_PCT": values.get("fieldGoalPct", 0) / 100,
            "FG3_PCT": values.get("threePointFieldGoalPct", 0) / 100,
            "FT_PCT": values.get("freeThrowPct", 0) / 100,
            "W": record.get("wins", 0),
            "L": record.get("losses", 0),
            "W_PCT": record.get("winPercent", 0.5),
            "HEADSHOT_URL": athlete.get("headshot", {}).get("href", ""),
        })
    if not rows:
        raise RuntimeError("ESPN returned no NBA player rows")
    return pd.DataFrame(rows)


def make_payload(df: pd.DataFrame, fetched_at: datetime, game_count: int) -> dict:
    if df.empty:
        raise RuntimeError("NBA Stats API returned no player rows; keeping the last good ladder.")
    df = df.copy()
    for col in ("GP", "MIN", "PTS", "REB", "AST", "STL", "BLK", "FG_PCT", "FG3_PCT", "FT_PCT", "W_PCT"):
        if col not in df:
            df[col] = 0
    df = df[df["GP"].fillna(0) > 0]
    rows = []
    for item in df.to_dict(orient="records"):
        player_id = int(_number(item, "PLAYER_ID"))
        rows.append({
            "id": player_id,
            "name": str(item.get("PLAYER_NAME") if pd.notna(item.get("PLAYER_NAME")) else "Unknown"),
            "team": str(item.get("TEAM_ABBREVIATION") if pd.notna(item.get("TEAM_ABBREVIATION")) else "—"),
            "conference": str(item.get("CONFERENCE") if pd.notna(item.get("CONFERENCE")) and item.get("CONFERENCE") in {"East", "West"} else ("West" if item.get("TEAM_ABBREVIATION") in WEST_TEAMS else "East")),
            "gp": int(_number(item, "GP")),
            "min": round(_number(item, "MIN"), 1),
            "pts": round(_number(item, "PTS"), 1),
            "reb": round(_number(item, "REB"), 1),
            "ast": round(_number(item, "AST"), 1),
            "stl": round(_number(item, "STL"), 1),
            "blk": round(_number(item, "BLK"), 1),
            "fgPct": round(_number(item, "FG_PCT") * 100, 1),
            "threePct": round(_number(item, "FG3_PCT") * 100, 1),
            "ftPct": round(_number(item, "FT_PCT") * 100, 1),
            "wins": int(_number(item, "W")),
            "losses": int(_number(item, "L")),
            "winPct": round(_number(item, "W_PCT") * 100, 1),
            "position": str(item.get("PLAYER_POSITION") if pd.notna(item.get("PLAYER_POSITION")) else ""),
            "image": str(item.get("HEADSHOT_URL") or f"https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png"),
        })
    model_rows = [{
        "id": r["id"], "GP": r["gp"], "PTS": r["pts"], "REB": r["reb"], "AST": r["ast"],
        "STL": r["stl"], "BLK": r["blk"], "FG_PCT": r["fgPct"] / 100,
        "FG3_PCT": r["threePct"] / 100, "FT_PCT": r["ftPct"] / 100,
        "W_PCT": r["winPct"] / 100,
    } for r in rows]
    scored = score_players(model_rows)
    by_id = {score["id"]: score for score in scored}
    for r in rows:
        score = by_id[r["id"]]
        r["score"], r["case"], r["watch"], r["rank"] = score["score"], score["case"], score["watch"], score["rank"]
    rows.sort(key=lambda r: r["rank"])
    conference_ranks = {"East": 0, "West": 0}
    for row in rows:
        side = row["conference"]
        conference_ranks[side] = conference_ranks.get(side, 0) + 1
        row["conferenceRank"] = conference_ranks[side]
    return {
        "season": SEASON,
        "updatedAt": fetched_at.isoformat(),
        "updatedLabel": f"{fetched_at.strftime('%b')} {fetched_at.day}, {fetched_at.year} · {fetched_at.strftime('%I:%M %p')} ET",
        "gamesOnRefreshDay": game_count,
        "model": "Season-relative impact index",
        "dataSource": "ESPN NBA player statistics",
        "modelNote": "An explainable score combining scoring, playmaking, rebounding, defense, shooting, team success and availability. It is a ranking aid, not an official selection or voting probability.",
        "voteData": "Starter watch is stat-led. The latest published NBA formula weights fans 50%, current players 25% and media 25%; official vote totals are not included in this stats feed.",
        "players": rows,
    }


def refresh(force: bool = False, today: date | None = None) -> bool:
    local_today = today or datetime.now(TORONTO).date()
    game_day = local_today - timedelta(days=1)
    games = 0
    if not force:
        games = completed_games(game_day)
        if games == 0:
            LOG.info("No completed NBA games on %s; ladder unchanged.", game_day)
            return False
    else:
        # Manual refresh still records yesterday's completed-game count when available.
        try:
            games = completed_games(game_day)
        except Exception as error:
            LOG.warning("Could not read scoreboard (%s); continuing with manual refresh.", error)
    payload = make_payload(fetch_stats(), datetime.now(TORONTO), games)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(OUTPUT)
    write_weekly_history(payload, local_today)
    LOG.info("Updated %d-player ladder for %s after %d games.", len(payload["players"]), SEASON, games)
    return True


def write_weekly_history(payload: dict, day: date) -> None:
    iso_year, iso_week, _ = day.isocalendar()
    week_key = f"{iso_year}-W{iso_week:02d}"
    week_start = day - timedelta(days=day.weekday())
    week_label = f"Week of {week_start.strftime('%b')} {week_start.day}"
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    snapshot_players = [{
        key: player.get(key) for key in (
            "id", "name", "team", "conference", "rank", "conferenceRank", "score", "pts", "image"
        )
    } for player in payload["players"]]
    snapshot = {"week": week_key, "label": week_label, "updatedAt": payload["updatedAt"], "players": snapshot_players}
    snapshot["season"] = payload["season"]
    (HISTORY_DIR / f"{week_key}.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    existing = {"weeks": []}
    if HISTORY_INDEX.exists():
        try:
            existing = json.loads(HISTORY_INDEX.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            LOG.warning("Could not read history index; rebuilding it.")
    weeks = {item["key"]: item for item in existing.get("weeks", []) if isinstance(item, dict) and item.get("key")}
    weeks[week_key] = {"key": week_key, "label": week_label, "season": payload["season"]}
    ordered = sorted(weeks.values(), key=lambda item: item["key"], reverse=True)
    HISTORY_INDEX.write_text(json.dumps({"weeks": ordered}, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Fetch stats even when there were no games yesterday.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    refresh(force=args.force)


if __name__ == "__main__":
    main()


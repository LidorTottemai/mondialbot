from __future__ import annotations

import logging
from datetime import date
from typing import Optional

import requests

import config
from models import OddsResult

logger = logging.getLogger(__name__)

_odds_cache: dict = {}

# Known name variations between football-data.org and The Odds API
TEAM_ALIASES: dict = {
    "united states": ["usa", "us", "united states of america"],
    "south korea": ["korea republic"],
    "north korea": ["korea dpr"],
    "iran": ["ir iran"],
    "ivory coast": ["côte d'ivoire", "cote d'ivoire"],
    "republic of ireland": ["ireland"],
    "czech republic": ["czechia"],
    "türkiye": ["turkey"],
}


def _normalize(name: str) -> str:
    return name.lower().strip()


def _teams_match(api_name: str, our_name: str) -> bool:
    n1, n2 = _normalize(api_name), _normalize(our_name)
    if n1 == n2 or n1 in n2 or n2 in n1:
        return True
    for canonical, aliases in TEAM_ALIASES.items():
        group = {canonical} | set(aliases)
        if n1 in group and n2 in group:
            return True
    return False


def _fetch_all_odds() -> list:
    today = date.today()
    if today in _odds_cache:
        return _odds_cache[today]

    if not config.ODDS_API_KEY:
        logger.info("No ODDS_API_KEY set, skipping odds")
        return []

    try:
        resp = requests.get(
            f"{config.ODDS_API_BASE_URL}/sports/{config.ODDS_SPORT_KEY}/odds",
            params={
                "apiKey": config.ODDS_API_KEY,
                "regions": "eu",
                "markets": "h2h",
                "oddsFormat": "decimal",
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        _odds_cache[today] = data
        logger.info(f"Fetched odds for {len(data)} matches (cached for today)")
        return data
    except Exception as e:
        logger.warning(f"Odds API failed: {e}")
        _odds_cache[today] = []
        return []


def _calculate_probabilities(
    bookmakers: list, home_team: str, away_team: str
) -> Optional[OddsResult]:
    home_odds_list: list = []
    draw_odds_list: list = []
    away_odds_list: list = []

    for bm in bookmakers:
        for market in bm.get("markets", []):
            if market.get("key") != "h2h":
                continue
            for outcome in market.get("outcomes", []):
                name = outcome.get("name", "")
                price = float(outcome.get("price", 0))
                if price <= 1:
                    continue
                if _normalize(name) == "draw":
                    draw_odds_list.append(price)
                elif _teams_match(name, home_team):
                    home_odds_list.append(price)
                elif _teams_match(name, away_team):
                    away_odds_list.append(price)

    if not home_odds_list or not away_odds_list:
        return None

    avg_home = sum(home_odds_list) / len(home_odds_list)
    avg_away = sum(away_odds_list) / len(away_odds_list)
    avg_draw = sum(draw_odds_list) / len(draw_odds_list) if draw_odds_list else 3.5

    implied_home = 1 / avg_home
    implied_draw = 1 / avg_draw
    implied_away = 1 / avg_away
    total = implied_home + implied_draw + implied_away

    return OddsResult(
        home_win_pct=round((implied_home / total) * 100, 1),
        draw_pct=round((implied_draw / total) * 100, 1),
        away_win_pct=round((implied_away / total) * 100, 1),
        home_decimal_odds=round(avg_home, 2),
        draw_decimal_odds=round(avg_draw, 2),
        away_decimal_odds=round(avg_away, 2),
    )


class OddsAPIClient:
    def get_match_odds(self, home_team: str, away_team: str) -> Optional[OddsResult]:
        all_odds = _fetch_all_odds()
        for game in all_odds:
            api_home = game.get("home_team", "")
            api_away = game.get("away_team", "")

            if _teams_match(api_home, home_team) and _teams_match(api_away, away_team):
                return _calculate_probabilities(
                    game.get("bookmakers", []), home_team, away_team
                )

            # Handle swapped home/away in the API
            if _teams_match(api_home, away_team) and _teams_match(api_away, home_team):
                result = _calculate_probabilities(
                    game.get("bookmakers", []), away_team, home_team
                )
                if result:
                    return OddsResult(
                        home_win_pct=result.away_win_pct,
                        draw_pct=result.draw_pct,
                        away_win_pct=result.home_win_pct,
                        home_decimal_odds=result.away_decimal_odds,
                        draw_decimal_odds=result.draw_decimal_odds,
                        away_decimal_odds=result.home_decimal_odds,
                    )

        logger.info(f"No odds found for {home_team} vs {away_team}")
        return None

from __future__ import annotations

import logging
import time
from collections import deque
from datetime import date, datetime, timedelta
from typing import Optional

import pytz
import requests

import config

logger = logging.getLogger(__name__)

JERUSALEM_TZ = pytz.timezone(config.TIMEZONE)


class FootballAPIError(Exception):
    pass


class FootballAPIClient:
    def __init__(self) -> None:
        self._session = requests.Session()
        self._session.headers.update({"X-Auth-Token": config.FOOTBALL_DATA_API_KEY})
        self._call_times: deque = deque(maxlen=10)

    def _wait_for_rate_limit(self) -> None:
        if len(self._call_times) == 10:
            oldest = self._call_times[0]
            elapsed = time.time() - oldest
            if elapsed < 60:
                wait = 60 - elapsed + 0.5
                logger.debug(f"Rate limit: sleeping {wait:.1f}s")
                time.sleep(wait)

    def _request(self, endpoint: str, params: dict = None) -> dict:
        url = f"{config.FOOTBALL_DATA_BASE_URL}{endpoint}"
        for attempt in range(3):
            self._wait_for_rate_limit()
            try:
                resp = self._session.get(url, params=params, timeout=15)
                self._call_times.append(time.time())
                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", 60))
                    logger.warning(f"Rate limited, sleeping {retry_after}s")
                    time.sleep(retry_after)
                    continue
                resp.raise_for_status()
                return resp.json()
            except requests.RequestException as e:
                if attempt == 2:
                    raise FootballAPIError(
                        f"Request to {endpoint} failed after 3 attempts: {e}"
                    ) from e
                wait = 2 ** (attempt + 1)
                logger.warning(f"Request failed (attempt {attempt + 1}), retry in {wait}s: {e}")
                time.sleep(wait)
        raise FootballAPIError("Request failed after all retries")

    def get_todays_matches(self) -> list:
        today_utc = date.today()
        tomorrow_utc = today_utc + timedelta(days=1)
        data = self._request(
            f"/competitions/{config.COMPETITION_CODE}/matches",
            params={
                "dateFrom": today_utc.isoformat(),
                "dateTo": tomorrow_utc.isoformat(),
                "status": "SCHEDULED,TIMED",
            },
        )
        matches = data.get("matches", [])
        logger.info(f"Found {len(matches)} upcoming matches")
        return matches

    def get_standings(self) -> dict:
        try:
            data = self._request(f"/competitions/{config.COMPETITION_CODE}/standings")
        except FootballAPIError:
            logger.warning("Could not fetch standings")
            return {}

        standings_map: dict = {}
        for standing_group in data.get("standings", []):
            if standing_group.get("type") != "TOTAL":
                continue
            group_name = standing_group.get("group", "")
            standings_map[group_name] = standing_group.get("table", [])
        return standings_map

    def get_team_last_match(self, team_id: int) -> Optional[dict]:
        try:
            data = self._request(
                f"/teams/{team_id}/matches",
                params={
                    "status": "FINISHED",
                    "limit": 1,
                    "competitions": config.COMPETITION_CODE,
                },
            )
            matches = data.get("matches", [])
            return matches[0] if matches else None
        except FootballAPIError:
            logger.warning(f"Could not fetch last match for team {team_id}")
            return None

    def get_team_squad(self, team_id: int) -> list:
        try:
            data = self._request(f"/teams/{team_id}")
            return data.get("squad", [])
        except FootballAPIError:
            logger.warning(f"Could not fetch squad for team {team_id}")
            return []

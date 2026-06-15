from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from typing import Optional

import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Bot
from telegram.constants import ParseMode

import config
from config import validate_config
from football_api import FootballAPIClient, FootballAPIError
from formatter import format_daily_digest
from models import MatchData, StandingInfo
from news_fetcher import fetch_team_news
from odds_api import OddsAPIClient
from predictor import ClaudePredictor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

JERUSALEM_TZ = pytz.timezone(config.TIMEZONE)


def _format_last_match(raw: Optional[dict]) -> Optional[str]:
    if not raw:
        return None
    home = raw.get("homeTeam", {}).get("name", "?")
    away = raw.get("awayTeam", {}).get("name", "?")
    score = raw.get("score", {}).get("fullTime", {})
    h_goals = score.get("home", "?")
    a_goals = score.get("away", "?")
    return f"{home} {h_goals}-{a_goals} {away}"


def _find_standing(standings: dict, team_id: int) -> Optional[StandingInfo]:
    for group_name, table in standings.items():
        for row in table:
            if row.get("team", {}).get("id") == team_id:
                return StandingInfo(
                    position=row.get("position", 0),
                    points=row.get("points", 0),
                    goal_difference=row.get("goalDifference", 0),
                    group_name=group_name,
                    played=row.get("playedGames", 0),
                    won=row.get("won", 0),
                    draw=row.get("draw", 0),
                    lost=row.get("lost", 0),
                )
    return None


def _build_match_data(
    raw: dict,
    standings: dict,
    football: FootballAPIClient,
    odds_client: OddsAPIClient,
) -> MatchData:
    home_team = raw.get("homeTeam", {})
    away_team = raw.get("awayTeam", {})
    home_id = home_team.get("id", 0)
    away_id = away_team.get("id", 0)
    home_name = home_team.get("name", "Unknown")
    away_name = away_team.get("name", "Unknown")

    utc_str = raw.get("utcDate", "")
    kickoff_utc = datetime.fromisoformat(utc_str.replace("Z", "+00:00"))
    kickoff_local = kickoff_utc.astimezone(JERUSALEM_TZ)

    stage = raw.get("stage", "GROUP_STAGE")
    group = raw.get("group")

    return MatchData(
        match_id=raw.get("id", 0),
        home_team=home_name,
        away_team=away_name,
        home_team_id=home_id,
        away_team_id=away_id,
        kickoff_utc=kickoff_utc,
        kickoff_local=kickoff_local,
        stage=stage,
        group=group,
        home_standing=_find_standing(standings, home_id),
        away_standing=_find_standing(standings, away_id),
        home_last_match=_format_last_match(football.get_team_last_match(home_id)),
        away_last_match=_format_last_match(football.get_team_last_match(away_id)),
        home_news=fetch_team_news(home_name),
        away_news=fetch_team_news(away_name),
        odds=odds_client.get_match_odds(home_name, away_name),
    )


async def send_telegram(messages: list) -> None:
    bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    for text in messages:
        for attempt in range(3):
            try:
                await bot.send_message(
                    chat_id=config.TELEGRAM_CHAT_ID,
                    text=text,
                    parse_mode=ParseMode.HTML,
                )
                break
            except Exception as e:
                if attempt == 2:
                    logger.error(f"Telegram send failed after 3 attempts: {e}")
                else:
                    logger.warning(f"Telegram send attempt {attempt + 1} failed: {e}")
                    await asyncio.sleep(2 ** (attempt + 1))


async def send_daily_report() -> None:
    logger.info("Starting daily World Cup report")
    try:
        football = FootballAPIClient()
        odds_client = OddsAPIClient()
        predictor = ClaudePredictor()

        raw_matches = football.get_todays_matches()
        if not raw_matches:
            logger.info("No matches found for today")
            await send_telegram(
                ["🏆 <b>מונדיאל 2026</b>\n\nאין משחקים ב-24 השעות הקרובות. 😴"]
            )
            return

        logger.info(f"Processing {len(raw_matches)} matches")
        standings = football.get_standings()

        matches: list = []
        for raw in raw_matches:
            try:
                match = _build_match_data(raw, standings, football, odds_client)
                matches.append(match)
            except Exception as e:
                home = raw.get("homeTeam", {}).get("name", "?")
                away = raw.get("awayTeam", {}).get("name", "?")
                logger.error(f"Failed to build data for {home} vs {away}: {e}")

        enriched: list = []
        for match in matches:
            try:
                enriched.append(predictor.enrich_match(match))
            except Exception as e:
                logger.error(
                    f"Enrichment failed for {match.home_team} vs {match.away_team}: {e}"
                )
                enriched.append(match)

        messages = format_daily_digest(enriched, date.today())
        await send_telegram(messages)
        logger.info("Daily report sent successfully")

    except FootballAPIError as e:
        logger.error(f"Football API fatal error: {e}")
        await send_telegram([f"⚠️ שגיאה בהבאת נתוני מונדיאל:\n{str(e)[:300]}"])
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        await send_telegram([f"⚠️ שגיאה לא צפויה:\n{str(e)[:300]}"])


def setup_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=JERUSALEM_TZ)
    scheduler.add_job(send_daily_report, "cron", hour=10, minute=0, id="daily_report")

    # If we restart between 10:00–11:00, fire immediately to avoid missing the report
    now = datetime.now(JERUSALEM_TZ)
    window_start = now.replace(hour=10, minute=0, second=0, microsecond=0)
    window_end = now.replace(hour=11, minute=0, second=0, microsecond=0)
    if window_start <= now <= window_end:
        logger.info("Startup within report window — scheduling immediate catchup run")
        run_at = datetime.now(JERUSALEM_TZ) + timedelta(seconds=5)
        scheduler.add_job(send_daily_report, "date", run_date=run_at, id="catchup")

    return scheduler


async def main() -> None:
    validate_config()
    logger.info("MondialBot starting up")

    scheduler = setup_scheduler()
    scheduler.start()
    logger.info("Scheduler started. Daily report at 10:00 AM Israel time.")

    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down")
        scheduler.shutdown()


if __name__ == "__main__":
    asyncio.run(main())

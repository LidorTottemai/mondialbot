from __future__ import annotations

import html
from datetime import date
from typing import Optional

import config
from models import MatchData, OddsResult, StandingInfo

HEBREW_DAYS = {
    0: "ראשון", 1: "שני", 2: "שלישי", 3: "רביעי",
    4: "חמישי", 5: "שישי", 6: "שבת",
}
HEBREW_MONTHS = {
    1: "ינואר", 2: "פברואר", 3: "מרץ", 4: "אפריל",
    5: "מאי", 6: "יוני", 7: "יולי", 8: "אוגוסט",
    9: "ספטמבר", 10: "אוקטובר", 11: "נובמבר", 12: "דצמבר",
}
STAGE_NAMES_HE = {
    "GROUP_STAGE": "שלב הבתים",
    "LAST_16": "שמינית גמר",
    "ROUND_OF_16": "שמינית גמר",
    "QUARTER_FINALS": "רבע גמר",
    "SEMI_FINALS": "חצי גמר",
    "FINAL": "גמר",
    "THIRD_PLACE": "מקום שלישי",
}

SEPARATOR = "━━━━━━━━━━━━━━━━━━━━━"
MAX_MSG_LEN = 4000


def esc(text: str) -> str:
    return html.escape(str(text))


def format_hebrew_date(d: date) -> str:
    day_name = HEBREW_DAYS[d.weekday()]
    month_name = HEBREW_MONTHS[d.month]
    return f"יום {day_name}, {d.day} ב{month_name} {d.year}"


def _group_letter(group_name: Optional[str]) -> str:
    if not group_name:
        return ""
    return group_name.replace("GROUP_", "").replace("group_", "")


def format_standing(standing: Optional[StandingInfo], stage: str) -> str:
    if not standing:
        return ""
    letter = _group_letter(standing.group_name)
    gd = f"+{standing.goal_difference}" if standing.goal_difference >= 0 else str(standing.goal_difference)

    if stage == "GROUP_STAGE":
        return (
            f"📍 מיקום: {standing.position} בקבוצה {letter} "
            f"({standing.points} נקודות, הפרש שערים {gd})"
        )
    else:
        stage_he = STAGE_NAMES_HE.get(stage, stage)
        qualifier = f" | עלתה ממקום {standing.position} בקבוצה {letter}" if letter else ""
        return f"📍 {stage_he}{qualifier}"


def format_odds(odds: Optional[OddsResult], home: str, away: str) -> str:
    if not odds:
        return ""
    return (
        f"🎰 <b>ניחויי אנליסטים</b>\n"
        f"{esc(home)} {odds.home_win_pct}% (x{odds.home_decimal_odds}) | "
        f"תיקו {odds.draw_pct}% (x{odds.draw_decimal_odds}) | "
        f"{esc(away)} {odds.away_win_pct}% (x{odds.away_decimal_odds})"
    )


def format_match_block(match: MatchData) -> str:
    kickoff_str = match.kickoff_local.strftime("%H:%M")
    stage_he = STAGE_NAMES_HE.get(match.stage, match.stage)
    group_str = f" | קבוצה {_group_letter(match.group)}" if match.group else ""

    lines = [
        SEPARATOR,
        f"⚽ <b>{esc(match.home_team)} נגד {esc(match.away_team)}</b>",
        f"🕐 {kickoff_str} | {stage_he}{group_str}",
        SEPARATOR,
        "",
        f"🔵 <b>{esc(match.home_team)}</b>",
    ]

    if s := format_standing(match.home_standing, match.stage):
        lines.append(s)
    if match.home_last_match:
        lines.append(f"🏅 משחק אחרון: {esc(match.home_last_match)}")
    if match.home_news_summary:
        lines.append(f"📰 חדשות: {match.home_news_summary}")
    if match.home_lineup_prediction:
        lines.append(f"👥 הרכב משוער:\n{match.home_lineup_prediction}")

    lines += ["", f"🔴 <b>{esc(match.away_team)}</b>"]

    if s := format_standing(match.away_standing, match.stage):
        lines.append(s)
    if match.away_last_match:
        lines.append(f"🏅 משחק אחרון: {esc(match.away_last_match)}")
    if match.away_news_summary:
        lines.append(f"📰 חדשות: {match.away_news_summary}")
    if match.away_lineup_prediction:
        lines.append(f"👥 הרכב משוער:\n{match.away_lineup_prediction}")

    if odds_str := format_odds(match.odds, match.home_team, match.away_team):
        lines += ["", odds_str]

    if match.claude_prediction or match.claude_score:
        lines += ["", "🤖 <b>תחזית MondialBot</b>"]
        if match.claude_prediction:
            lines.append(match.claude_prediction)
        if match.claude_score:
            lines.append(f"תוצאה צפויה: <b>{esc(match.claude_score)}</b>")

    lines.append("")
    return "\n".join(lines)


def format_daily_digest(matches: list, report_date: date) -> list:
    """Returns a list of message strings (split if content exceeds Telegram limit)."""
    header = (
        f"🏆 <b>מונדיאל 2026 - משחקי היממה הקרובה</b>\n"
        f"📅 {format_hebrew_date(report_date)}"
    )

    if not matches:
        return [header + "\n\nאין משחקי מונדיאל ב-24 השעות הקרובות. 😴"]

    match_blocks = [format_match_block(m) for m in matches]

    messages: list = []
    current = header + "\n"
    for block in match_blocks:
        if len(current) + len(block) > MAX_MSG_LEN:
            messages.append(current)
            current = block
        else:
            current += "\n" + block
    messages.append(current)

    return messages

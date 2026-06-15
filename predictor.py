from __future__ import annotations

import logging
import re
from typing import Optional

import anthropic

import config
from models import MatchData

logger = logging.getLogger(__name__)


def _parse_section(text: str, tag: str) -> str:
    pattern = rf"###{tag}###\s*(.*?)\s*###END_{tag}###"
    m = re.search(pattern, text, re.DOTALL)
    return m.group(1).strip() if m else ""


class ClaudePredictor:
    def __init__(self) -> None:
        self.client = anthropic.Anthropic(
            api_key=config.ANTHROPIC_API_KEY,
            timeout=90.0,
        )

    def _build_prompt(self, match: MatchData) -> str:
        def standing_str(standing, team: str) -> str:
            if not standing:
                return f"{team}: standings not available"
            gd = f"+{standing.goal_difference}" if standing.goal_difference >= 0 else str(standing.goal_difference)
            group = standing.group_name.replace("GROUP_", "")
            return (
                f"{team}: Position {standing.position} in Group {group} | "
                f"{standing.points}pts | "
                f"W{standing.won}/D{standing.draw}/L{standing.lost} | GD {gd}"
            )

        odds_str = "Not available"
        if match.odds:
            o = match.odds
            odds_str = (
                f"{match.home_team} win: {o.home_win_pct}% (x{o.home_decimal_odds}) | "
                f"Draw: {o.draw_pct}% (x{o.draw_decimal_odds}) | "
                f"{match.away_team} win: {o.away_win_pct}% (x{o.away_decimal_odds})"
            )

        home_news = "\n".join(f"- {h}" for h in match.home_news) or "No recent news"
        away_news = "\n".join(f"- {h}" for h in match.away_news) or "No recent news"
        home_last = match.home_last_match or "No recent World Cup match"
        away_last = match.away_last_match or "No recent World Cup match"
        kickoff = match.kickoff_local.strftime("%H:%M (Israel time)")
        group_str = f" | Group {match.group.replace('GROUP_', '')}" if match.group else ""

        return f"""You are an expert football analyst for the 2026 FIFA World Cup.
Analyze this match and write your ENTIRE response in Hebrew.

=== MATCH: {match.home_team} vs {match.away_team} ===
Stage: {match.stage}{group_str} | Kickoff: {kickoff}

=== STANDINGS ===
{standing_str(match.home_standing, match.home_team)}
{standing_str(match.away_standing, match.away_team)}

=== LAST WORLD CUP RESULT ===
{match.home_team}: {home_last}
{match.away_team}: {away_last}

=== BOOKMAKER ODDS ===
{odds_str}

=== RECENT NEWS: {match.home_team} ===
{home_news}

=== RECENT NEWS: {match.away_team} ===
{away_news}

Respond using EXACTLY these delimiters (all content must be in Hebrew):

###HOME_NEWS###
[2-3 sentences about {match.home_team}'s current form, injuries, key players, controversies]
###END_HOME_NEWS###

###AWAY_NEWS###
[2-3 sentences about {match.away_team}'s current form, injuries, key players, controversies]
###END_AWAY_NEWS###

###HOME_LINEUP###
[Predicted starting XI for {match.home_team}: write the formation (e.g. 4-3-3) and list 11 players by position line (Goalkeeper, Defenders, Midfielders, Forwards)]
###END_HOME_LINEUP###

###AWAY_LINEUP###
[Predicted starting XI for {match.away_team}: write the formation and list 11 players by position line]
###END_AWAY_LINEUP###

###PREDICTION###
[2-3 sentences analyzing the match, key factors and expected outcome in Hebrew]
###END_PREDICTION###

###SCORE###
[Predicted final score as X-Y with no extra text, e.g. 2-1]
###END_SCORE###"""

    def enrich_match(self, match: MatchData) -> MatchData:
        logger.info(f"Calling Claude for {match.home_team} vs {match.away_team}")
        try:
            response = self.client.messages.create(
                model=config.CLAUDE_MODEL,
                max_tokens=1800,
                messages=[{"role": "user", "content": self._build_prompt(match)}],
            )
            text = response.content[0].text

            match.home_news_summary = _parse_section(text, "HOME_NEWS") or "מידע לא זמין"
            match.away_news_summary = _parse_section(text, "AWAY_NEWS") or "מידע לא זמין"
            match.home_lineup_prediction = _parse_section(text, "HOME_LINEUP") or ""
            match.away_lineup_prediction = _parse_section(text, "AWAY_LINEUP") or ""
            match.claude_prediction = _parse_section(text, "PREDICTION") or ""
            match.claude_score = _parse_section(text, "SCORE") or ""

        except Exception as e:
            logger.error(
                f"Claude error for {match.home_team} vs {match.away_team}: {e}"
            )
            match.home_news_summary = "ניתוח לא זמין"
            match.away_news_summary = "ניתוח לא זמין"
            match.claude_prediction = "תחזית לא זמינה"

        return match

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class StandingInfo:
    position: int
    points: int
    goal_difference: int
    group_name: str
    played: int
    won: int
    draw: int
    lost: int


@dataclass
class OddsResult:
    home_win_pct: float
    draw_pct: float
    away_win_pct: float
    home_decimal_odds: float
    draw_decimal_odds: float
    away_decimal_odds: float


@dataclass
class MatchData:
    match_id: int
    home_team: str
    away_team: str
    home_team_id: int
    away_team_id: int
    kickoff_utc: datetime
    kickoff_local: datetime
    stage: str
    group: Optional[str] = None

    home_standing: Optional[StandingInfo] = None
    away_standing: Optional[StandingInfo] = None
    home_last_match: Optional[str] = None
    away_last_match: Optional[str] = None
    home_news: list = field(default_factory=list)
    away_news: list = field(default_factory=list)
    odds: Optional[OddsResult] = None

    # Populated by Claude
    home_news_summary: str = ""
    away_news_summary: str = ""
    home_lineup_prediction: str = ""
    away_lineup_prediction: str = ""
    claude_prediction: str = ""
    claude_score: str = ""

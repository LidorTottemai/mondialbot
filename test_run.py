"""
Test runner — triggers the daily report immediately without waiting for 10 AM.
Usage: python test_run.py
"""
from __future__ import annotations

import asyncio
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

from main import send_daily_report

if __name__ == "__main__":
    print("Triggering daily World Cup report now...")
    asyncio.run(send_daily_report())
    print("Done! Check your Telegram.")

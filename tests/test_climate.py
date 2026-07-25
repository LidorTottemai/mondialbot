from datetime import time

from mondialbot.automations.climate import should_precondition


def test_inside_lead_window():
    # Departure 07:30, lead 20 min -> 07:15 should trigger.
    assert should_precondition(time(7, 15), ["07:30"]) is True


def test_exactly_at_departure():
    assert should_precondition(time(7, 30), ["07:30"]) is True


def test_before_window():
    # 07:00 is 30 min before -> outside the 20 min lead window.
    assert should_precondition(time(7, 0), ["07:30"]) is False


def test_after_departure():
    assert should_precondition(time(7, 45), ["07:30"]) is False


def test_multiple_times():
    assert should_precondition(time(16, 40), ["07:30", "16:45"]) is True


def test_no_departures():
    assert should_precondition(time(7, 15), []) is False

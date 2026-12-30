from __future__ import annotations

from weather_dashboard.ui.operations_monitor_page import _format_ops_issue_time


def test_format_ops_issue_time_handles_iso_microseconds_and_z() -> None:
    assert _format_ops_issue_time("2026-12-29T00:55:52.895271+00:00") == "00:55:52"
    assert _format_ops_issue_time("2026-12-29T08:04:09Z") == "08:04:09"


def test_format_ops_issue_time_handles_short_and_invalid_strings() -> None:
    assert _format_ops_issue_time("-") == "-"
    assert _format_ops_issue_time("") == "-"
    assert _format_ops_issue_time("12:34:56") == "12:34:56"
    assert _format_ops_issue_time("abcdefghijklmnopqrstuvwxyz") == "abcdefghijklmnopqrs"

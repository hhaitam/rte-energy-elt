from datetime import datetime, timedelta, timezone

from rte_elt.checks import freshness_problem

NOW = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)


def test_recent_data_is_fresh():
    assert freshness_problem(NOW - timedelta(hours=1), NOW) is None


def test_old_data_is_reported_with_its_age():
    problem = freshness_problem(NOW - timedelta(hours=5), NOW)
    assert "5:00:00 old" in problem


def test_no_data_at_all_is_reported():
    assert freshness_problem(None, NOW) == "no measured data at all"

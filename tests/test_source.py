from datetime import datetime, timezone

import pytest
import requests

from rte_elt import source
from rte_elt.source import SourceError, fetch_window, window_filter

UTC = timezone.utc


class Response:
    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data if data is not None else []

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._data


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(source.time, "sleep", lambda s: None)


def fake_get(monkeypatch, *answers):
    """requests.get returns (or raises) the answers in order; returns the list of calls."""
    calls, queue = [], list(answers)

    def get(url, params=None, **kwargs):
        calls.append((url, params))
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(requests, "get", get)
    return calls


def test_window_filter_is_half_open():
    start, end = datetime(2025, 1, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC)
    assert window_filter(start, end) == (
        'date_heure >= "2025-01-01T00:00:00+00:00" AND date_heure < "2026-01-01T00:00:00+00:00"'
    )
    assert window_filter(None, None) is None


def test_window_filter_refuses_naive_dates():
    with pytest.raises(ValueError):
        window_filter(datetime(2025, 1, 1), None)


def test_no_window_means_no_filter(monkeypatch):
    calls = fake_get(monkeypatch, Response(data=[{"date_heure": "x"}]))
    assert fetch_window("realtime") == [{"date_heure": "x"}]
    url, params = calls[0]
    assert url.endswith("/eco2mix-national-tr/exports/json")
    assert "where" not in params


def test_retries_timeouts_and_server_errors(monkeypatch, no_sleep):
    calls = fake_get(monkeypatch, requests.Timeout("slow"), Response(503), Response(data=[]))
    assert fetch_window("consolidated") == []
    assert len(calls) == 3


def test_gives_up_after_max_retries(monkeypatch, no_sleep):
    fake_get(monkeypatch, *[requests.ConnectionError("down")] * 3)
    with pytest.raises(SourceError, match="3 attempts"):
        fetch_window("realtime", max_retries=3)


def test_client_errors_are_not_retried(monkeypatch, no_sleep):
    calls = fake_get(monkeypatch, Response(400))
    with pytest.raises(requests.HTTPError):
        fetch_window("realtime")
    assert len(calls) == 1


def test_unexpected_answer_is_an_error(monkeypatch):
    fake_get(monkeypatch, Response(data={"error": "x"}))
    with pytest.raises(SourceError):
        fetch_window("realtime")

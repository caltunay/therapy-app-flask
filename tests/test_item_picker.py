from datetime import datetime, timedelta, timezone

import pytest
from flask import session

from app import app
from therapy.practice import item_picker
from therapy.practice.item_picker import pick_next
from therapy.services import data_services


@pytest.fixture
def history(monkeypatch):
    """The patient's last answers. Add one with history(item, days_ago, is_missed)."""
    rows = []

    def add(item, days_ago, is_missed=False):
        seen_at = datetime.now(timezone.utc) - timedelta(days=days_ago)
        rows.append({'item': item, 'seen_at': seen_at.isoformat(), 'is_missed': is_missed})

    monkeypatch.setattr(item_picker, 'get_last_answers', lambda token, exercise: rows)
    return add


def pick(wants_missed=False, current=None):
    with app.test_request_context():
        session['access_token'] = 'token-1'
        return pick_next('opposites', ['a', 'b', 'c'], wants_missed, current)


def test_never_seen_comes_first(history):
    history('a', 9)
    history('c', 9)
    assert {pick() for _ in range(20)} == {'b'}


def test_then_the_one_seen_longest_ago(history):
    history('a', 2)
    history('b', 5)
    history('c', 1)
    assert pick() == 'b'
    assert pick(current='b') == 'a'


def test_a_missed_item_comes_back_after_three_days(history):
    history('a', 4, is_missed=True)
    history('b', 2, is_missed=True)
    assert pick(wants_missed=True) == 'a'
    assert pick(wants_missed=False) == 'c'
    assert pick(wants_missed=True, current='a') == 'c'


def test_without_the_answers_the_pick_is_random(monkeypatch):
    monkeypatch.setattr(item_picker, 'get_last_answers', lambda token, exercise: None)
    assert {pick(current='a') for _ in range(60)} == {'b', 'c'}


def test_the_answers_are_read_as_the_patient(monkeypatch):
    calls = []
    monkeypatch.setattr(data_services, 'call_function',
                        lambda function, token, **params: calls.append((function, token, params)))
    data_services.get_last_answers('token-1', 'opposites')
    assert calls == [('last_answers', 'token-1', {'exercise': 'opposites'})]

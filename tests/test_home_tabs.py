import re
from datetime import datetime

import pytest

from app import app
from therapy.exercises.catalog import EXERCISES
from therapy.pages import progress as progress_page
from therapy.practice.weekly_minutes import last_seven_days
from therapy.shared.consent import CONSENT_VERSION

TABS = ['/', '/egzersizler', '/ilerlemem']


@pytest.fixture
def client():
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 'u1'
        session['access_token'] = 'token-1'
        session['consent_version'] = CONSENT_VERSION
        session['user_email'] = 'a@example.com'
    return client


def show_minutes(client, monkeypatch, records):
    monkeypatch.setattr(progress_page, 'get_user_session_analytics', lambda account_id: records)
    monkeypatch.setattr(progress_page, 'week_answers', lambda: [])
    return client.get('/ilerlemem').get_data(as_text=True)


@pytest.mark.parametrize('page', TABS)
def test_tabs_need_a_login(page):
    assert app.test_client().get(page).location.startswith('/login')


@pytest.mark.parametrize('page', TABS)
def test_each_tab_links_to_all_three_and_marks_itself(client, page):
    html = client.get(page).get_data(as_text=True)
    tabs = html[html.index('<nav class="tabs"'):]
    assert re.findall(r'href="(.*?)"', tabs) == TABS
    assert re.findall(r'href="(\S*)"\s+aria-current="page"', tabs) == [page]


def test_login_page_has_no_tabs():
    assert 'class="tabs"' not in app.test_client().get('/login').get_data(as_text=True)


def test_every_exercise_has_a_tile(client):
    html = client.get('/egzersizler').get_data(as_text=True)
    assert html.count('class="tile"') == len(EXERCISES)
    assert {endpoint.split('.')[0] for endpoint, _, _ in EXERCISES} == set(app.blueprints) - {
        'account_deletion', 'auth', 'exercise_list', 'family_photos', 'menu', 'progress', 'today'}


def test_today_starts_the_daily_session(client):
    html = client.get('/').get_data(as_text=True)
    assert 'class="home-go" href="/bugun">Bugüne başla<' in html


def test_last_seven_days_fills_gaps_and_drops_older_days():
    records = [
        {'day': '21-12-2026', 'total_session_time_minutes': 99},
        {'day': '22-12-2026', 'total_session_time_minutes': 12.0},
        {'day': '28-12-2026', 'total_session_time_minutes': 7},
    ]
    days = last_seven_days(records, today=datetime(2026, 12, 28, 15, 30))
    assert [day['name'] for day in days] == ['Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz', 'Bugün']
    assert [day['minutes'] for day in days] == [12, 0, 0, 0, 0, 0, 7]


def test_progress_shows_the_week_total_without_trend_or_target(client, monkeypatch):
    today = datetime.now().strftime('%d-%m-%Y')
    html = show_minutes(client, monkeypatch, [{'day': today, 'total_session_time_minutes': 20}])
    assert 'Bu hafta 20 dakika' in html
    assert html.count('class="bar"') == 7
    assert 'Trend' not in html and 'edef' not in html


def test_progress_with_no_sessions_yet(client, monkeypatch):
    assert 'Bu hafta 0 dakika' in show_minutes(client, monkeypatch, [])


def test_progress_says_so_when_minutes_cannot_be_loaded(client, monkeypatch):
    html = show_minutes(client, monkeypatch, None)
    assert 'gösterilemiyor' in html
    assert 'Bu hafta' not in html


def test_progress_looks_up_minutes_by_account_id(client, monkeypatch):
    asked_for = []
    monkeypatch.setattr(progress_page, 'get_user_session_analytics',
                        lambda account_id: asked_for.append(account_id) or [])
    client.get('/ilerlemem')
    assert asked_for == ['u1']

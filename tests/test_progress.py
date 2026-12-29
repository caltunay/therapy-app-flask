"""The words on the İlerlemem tab, the Aile için page, and the message when a level goes up"""
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import requests
from test_daily_session import client, day, do_step, pick  # noqa: F401 (client and day are fixtures)

from app import app
from therapy.pages import progress as progress_page
from therapy.practice import answer_history
from therapy.practice.daily_session import RUNS
from therapy.services import supabase_rest
from therapy.shared.consent import CONSENT_VERSION


def answer(word, result='right', days_ago=0, exercise='word_guessing', level=None):
    when = datetime.now(timezone.utc) - timedelta(days=days_ago)
    return {'exercise_name': exercise, 'to_be_guessed': word, 'level': level, 'result': result,
            'timestamp': when.isoformat()}


@pytest.fixture
def show(monkeypatch):
    """Open a page as a patient with these saved answers. None means Supabase does not reply."""
    monkeypatch.setattr(progress_page, 'get_user_session_analytics', lambda account_id: [])

    def show(rows, page='/ilerlemem'):
        def get(url, headers, params, timeout):
            if rows is None:
                raise requests.ConnectionError()
            assert headers['Authorization'] == 'Bearer token-1'
            assert params['user_id'] == 'eq.u1'
            found = sorted(rows, key=lambda row: row['timestamp'])
            for name, wanted in params.items():
                if str(wanted).startswith('in.('):
                    found = [row for row in found if row[name] in wanted[4:-1].split(',')]
                elif str(wanted).startswith('gte.'):
                    start = datetime.fromisoformat(wanted[4:])
                    found = [row for row in found if datetime.fromisoformat(row[name]) >= start]
            page = found[params['offset']:params['offset'] + params['limit']]
            return SimpleNamespace(raise_for_status=lambda: None, json=lambda: page)

        monkeypatch.setattr(supabase_rest.http, 'get', get)
        browser = app.test_client()
        with browser.session_transaction() as session:
            session.update(user_id='u1', access_token='token-1', consent_version=CONSENT_VERSION)
        return browser.get(page).get_data(as_text=True)

    return show


def words(html, heading):
    """The words listed under a heading, or None if the section is not there"""
    section = re.search(rf'<h2>[^<]*{heading}</h2>(.*?)</section>', html, re.S)
    return section and re.findall(r'<li[^>]*>(.*?)</li>', section.group(1))


def found(html):
    return words(html, 'kelime buldun')


def won_back(html):
    return words(html, 'Eskiden zordu, şimdi buluyorsun')


def test_words_found_this_week_are_counted_once_and_newest_first(show):
    html = show([
        answer('masa', days_ago=3), answer('elma', days_ago=2),
        answer('masa', days_ago=1, exercise='pronunciation_game', level='kelime'),
        answer('kedi', days_ago=8), answer('kapı', 'close'), answer('araba', 'wrong'), answer('top', 'skipped'),
    ])
    assert 'Bu hafta 2 kelime buldun' in html
    assert found(html) == ['masa', 'elma']


def test_only_single_words_are_listed(show):
    html = show([
        answer('Ali okula gitti.', exercise='word_pronunciation', level='cumle'),
        answer('okula', exercise='bosluk', level='kolay'),
        answer('3, 7', exercise='memory', level='kolay'),
        answer('kalem', exercise='reverse_dictionary', level='zor'),
    ])
    assert found(html) == ['kalem']


@pytest.mark.parametrize('answers, expected', [
    ([('wrong', 30), ('right', 1)], ['masa']),
    ([('skipped', 2), ('right', 1)], ['masa']),
    ([('close', 30), ('right', 1)], None),
    ([('right', 1)], None),
    # Missed again after it was right
    ([('wrong', 30), ('right', 2), ('wrong', 1)], None),
    ([('right', 2), ('wrong', 1)], None),
    # Won back before this week
    ([('wrong', 30), ('right', 20)], None),
])
def test_a_word_is_won_back_when_the_last_answer_is_right_after_a_miss(show, answers, expected):
    html = show([answer('masa', result, days_ago) for result, days_ago in answers])
    assert won_back(html) == expected


def test_a_miss_in_another_exercise_does_not_count_as_won_back(show):
    html = show([answer('masa', 'wrong', 5), answer('masa', exercise='word_pronunciation', level='kelime')])
    assert found(html) == ['masa'] and won_back(html) is None


def test_long_lists_name_the_newest_words_only(show):
    html = show([answer(f'kelime{number}', days_ago=number / 10) for number in range(11)])
    assert 'Bu hafta 11 kelime buldun' in html
    assert found(html) == [f'kelime{number}' for number in range(8)] + ['ve 3 kelime daha']


def test_the_patient_sees_no_wrong_counts_percentages_or_empty_sections(show):
    html = show([answer('masa', 'wrong'), answer('elma', 'skipped')])
    page = html[html.index('<div class="home">'):html.index('<footer')]
    assert '<h2>' not in page
    assert not re.search('yanlış|geçildi|%|gösterilemiyor', page.lower())
    assert 'href="/ilerlemem/aile">Aile için<' in page


def test_the_tab_says_so_when_the_words_cannot_be_loaded(show):
    assert 'Kelimeler şu an gösterilemiyor' in show(None)


def family(html):
    """What the family page says about each exercise: its level and its counts"""
    result = {}
    for section in re.findall(r'<section>(.*?)</section>', html, re.S):
        name = re.search(r'</span> (.*?)</h2>', section).group(1)
        level = re.search(r'Seviye: <b>(.*?)</b>', section)
        counts = [int(count) for count in re.findall(r'<dd>(\d+)</dd>', section)]
        result[name] = (level and level.group(1), counts)
    return result


def test_the_family_sees_levels_and_counts_for_the_last_seven_days(show, plans):
    plans['u1'] = {'picks': [None, None, None], 'levels': {'memory': 'Cok Zor'}, 'strong_steps': {},
                   'daily_session': None}
    html = show([
        answer('a'), answer('b', days_ago=1), answer('c', 'close'), answer('d', 'wrong', 6),
        answer('e', 'skipped'), answer('f', 'wrong', 8), answer('3, 7', 'wrong', exercise='memory'),
    ], '/ilerlemem/aile')
    exercises = family(html)
    assert len(exercises) == len(RUNS)
    assert exercises['Kelime Çalışması'] == (None, [2, 1, 1, 1])
    assert exercises['Hafıza Çalışması'] == ('Çok Zor', [0, 0, 1, 0])
    # Never played: the first level, and no row of zeros
    assert exercises['Ters Sözlük'] == ('Yazılı', [])
    assert re.findall(r'href="(\S*)"\s+aria-current="true"', html) == ['/ilerlemem']


def test_the_family_page_says_so_when_the_answers_cannot_be_loaded(show):
    assert 'Cevaplar şu an gösterilemiyor' in show(None, '/ilerlemem/aile')


def test_the_family_page_needs_a_login():
    assert app.test_client().get('/ilerlemem/aile').location.startswith('/login')


def test_more_answers_than_one_page_are_all_counted(show, monkeypatch):
    monkeypatch.setattr(answer_history, 'PAGE_SIZE', 2)
    html = show([answer(f'w{number}', days_ago=number / 10) for number in range(4)], '/ilerlemem/aile')
    assert family(html)['Kelime Çalışması'][1] == [4, 0, 0, 0]


@pytest.mark.parametrize('level, good, message', [
    ('kolay', 8, 'Yeni seviye: Sesli'), ('kolay', 5, None), ('zor', 0, None), ('zor', 8, None)])
def test_only_a_higher_level_gets_a_message(client, plans, level, good, message):
    pick(client, 'reverse_dictionary')
    client.get(f'/reverse-dictionary/?level={level}')
    html = do_step(client, good)
    assert ('Seviyen yükseldi!' in html) == bool(message)
    assert 'Yeni seviye' in html if message else 'seviye' not in html.lower()
    assert not message or message in html


def test_playing_outside_the_daily_session_does_not_repeat_the_message(client):
    pick(client, 'reverse_dictionary')
    do_step(client, 8)
    assert 'Seviyen yükseldi!' not in client.get('/reverse-dictionary/?item=9').get_data(as_text=True)

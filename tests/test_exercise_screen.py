import re

import pytest

from app import app
from therapy.exercises import bosluk, image_memory, reverse_dictionary, word_guessing, word_pronunciation
from therapy.practice import answers, voice
from therapy.services import data_services
from therapy.shared.consent import CONSENT_VERSION

MEMORY_GAMES = ['/memory/', '/image_memory/']
WORD_EXERCISES = {
    '/word-guessing/': [],
    '/pronunciation-game/': ['Kelime', 'Cümle'],
    '/bosluk/': ['Kolay', 'Zor'],
    '/word-pronunciation/': ['Kelime', 'Cümle'],
    '/reverse-dictionary/': ['Yazılı', 'Sesli'],
}


@pytest.fixture
def saved(monkeypatch):
    """The answers that would be written to Supabase"""
    rows = []
    monkeypatch.setattr(answers, '_save', lambda exercise, item: rows.append((exercise, item['result'])))
    return rows


@pytest.fixture
def client(monkeypatch, saved):
    entries = iter([{'s3_key': f'key{number}', 'tr_word': f'kelime{number}'} for number in range(1000)])
    monkeypatch.setattr(image_memory, 'get_random_entry', lambda: next(entries))
    for module in (word_guessing, data_services):
        monkeypatch.setattr(module, 'get_word', lambda *args, **kwargs: {
            **next(entries), 'meaning_hint': 'Bir şey.', 'first_syllable': 'ke'})
    for module in (image_memory, word_guessing):
        monkeypatch.setattr(module, 'get_image_url', lambda key: f'https://example.com/{key}')
    monkeypatch.setattr(bosluk, 'get_random_sentence', lambda level: {'sentence': 'Ali okula gitti.'})
    for module in (bosluk, data_services):
        monkeypatch.setattr(module, 'get_sentence', lambda *args, **kwargs: {'sentence': 'Ali okula gitti.'})
    monkeypatch.setattr(reverse_dictionary, 'get_clue_word',
                        lambda *args, **kwargs: {'word': 'şemsiye', 'clue': 'Yağmurda tutarız.', 'accepted': []})
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 0)
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 'u1'
        session['access_token'] = 'token-1'
        session['consent_version'] = CONSENT_VERSION
    return client


def html_of(client, page):
    response = client.get(page)
    assert response.status_code == 200
    return response.get_data(as_text=True)


@pytest.mark.parametrize('page', ['/breathing/', *MEMORY_GAMES, *WORD_EXERCISES, '/memory/play', '/memory/?round=4'])
def test_exercise_hides_the_tabs_menu_and_footer(client, page):
    client.get('/memory/')
    html = html_of(client, page)
    assert 'class="tabs"' not in html
    assert 'topbar' not in html
    assert '<footer' not in html
    assert '<a href="/egzersizler">Çık</a>' in html


@pytest.mark.parametrize('page', MEMORY_GAMES)
def test_memory_game_waits_for_hazirim(client, page):
    html = html_of(client, page)
    assert re.search(rf'href="{page}play\?round=1">Hazırım</a>', html)
    assert 'setInterval' not in html and 'setTimeout' not in html


@pytest.mark.parametrize('page', MEMORY_GAMES)
@pytest.mark.parametrize('level, set_size', [('Kolay', 2), ('Orta', 3), ('Zor', 4), ('Cok Zor', 5)])
def test_level_sets_how_many_to_remember(client, page, level, set_size):
    client.get(f'{page}?level={level}')
    html = html_of(client, page + 'play')
    assert html.count('<div class="cell">?</div>') == set_size
    assert len(set(re.findall(r'data-key="(.*?)"', html))) == set_size * 2


def test_level_stays_for_the_next_round(client):
    client.get('/memory/?level=Zor')
    html = html_of(client, '/memory/?round=2')
    assert re.search(r'level=Zor" aria-current="true">Zor<', html)
    assert '>Çok Zor<' in html


def test_wrong_and_right_taps(client):
    client.get('/memory/')
    client.get('/memory/play')
    with client.session_transaction() as session:
        first, second = session['original_numbers']
    wrong = next(number for number in range(101) if number not in (first, second))

    def tap(number):
        return client.post('/memory/check', data={'key': number}).get_json()

    assert tap(wrong) == {'is_right': False, 'all_found': False, 'place': None}
    assert tap(second) == {'is_right': True, 'all_found': False, 'place': 1}
    assert tap(first) == {'is_right': True, 'all_found': True, 'place': 0}


@pytest.mark.parametrize('page', MEMORY_GAMES)
def test_tap_without_a_card_is_refused(client, saved, page):
    client.get(page)
    client.get(page + 'play')
    assert client.post(page + 'check', data={'key': 'x'}).status_code == 400
    assert not saved


@pytest.mark.parametrize('page', MEMORY_GAMES)
def test_three_rounds_then_done(client, saved, page):
    exercise = page.strip('/')
    for number in (1, 2, 3):
        html = html_of(client, f'{page}?round={number}')
        assert f'aria-label="{number} / 3"' in html
        assert ('Bitir' if number == 3 else 'Sonraki') in html
    assert 'Bitti. Tebrikler!' in html_of(client, f'{page}?round=4')
    assert saved == [(exercise, 'skipped')] * 3
    client.get(f'{page}?round=4')
    assert len(saved) == 3


@pytest.mark.parametrize('page', MEMORY_GAMES)
def test_loading_a_round_again_is_not_a_skip(client, saved, page):
    client.get(page)
    client.get(f'{page}?round=2')
    assert len(saved) == 1
    client.get(f'{page}?round=2')
    assert len(saved) == 1


@pytest.mark.parametrize('page', MEMORY_GAMES)
def test_going_back_to_an_old_round_starts_it_again(client, page):
    client.get(page)
    client.get(f'{page}?round=2')
    assert client.get(f'{page}play?round=1').location == f'{page}?round=1'
    assert client.get(f'{page}play?round=2').status_code == 200
    client.get(f'{page}?round=4')
    assert client.get(f'{page}play?round=4').location == f'{page}?round=4'


@pytest.mark.parametrize('query, seconds', [('', 3), ('?seconds=5', 5), ('?seconds=9', 3), ('?seconds=x', 3)])
def test_breathing_offers_3_or_5_seconds(client, query, seconds):
    html = html_of(client, '/breathing/' + query)
    assert f'const seconds = {seconds};' in html
    assert re.findall(r'href="/breathing/\?seconds=(\d)"', html) == ['3', '5']
    assert re.search(rf'seconds={seconds}" aria-current="true"', html)
    assert 'type="range"' not in html


@pytest.mark.parametrize('page, labels', WORD_EXERCISES.items())
def test_levels_are_two_buttons_behind_ayar(client, page, labels):
    html = html_of(client, page)
    options = re.search(r'<nav class="exercise-options".*?</nav>', html, re.S)
    assert re.findall(r'>([^<>]+)</a>', options.group()) == labels if labels else not options
    assert 'type="range"' not in html


@pytest.mark.parametrize('page', WORD_EXERCISES)
def test_eight_items_then_done(client, saved, page):
    for number in range(1, 9):
        html = html_of(client, f'{page}?item={number}')
        assert f'aria-label="{number} / 8"' in html
        assert ('Bitir' if number == 8 else 'Sonraki') in html
    assert 'Bitti. Tebrikler!' in html_of(client, f'{page}?item=9')
    assert [result for _, result in saved] == ['skipped'] * 8


@pytest.mark.parametrize('page, word', [
    ('/word-guessing/', 'kelime0'), ('/pronunciation-game/', 'kelime0'), ('/reverse-dictionary/', 'şemsiye')])
def test_the_page_does_not_hold_the_word(client, page, word):
    assert word not in html_of(client, page)


def test_spoken_clue_is_not_written(client):
    assert 'Yağmurda' in html_of(client, '/reverse-dictionary/?level=kolay')
    assert 'Yağmurda' not in html_of(client, '/reverse-dictionary/?level=zor')


def test_going_back_loads_a_new_item(client):
    assert client.get('/word-guessing/').headers['Cache-Control'] == 'no-store'

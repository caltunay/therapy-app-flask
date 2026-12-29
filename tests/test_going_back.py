"""Going back opens the address of the item before, and must show that same item"""
import json
import random
import re
from io import BytesIO

import pytest

from app import app
from therapy.exercises import (
    bosluk, hear_and_tap, image_memory, phrases, reverse_dictionary, word_guessing, word_pronunciation
)
from therapy.practice import answers, item_picker, past_items, voice
from therapy.services import data_services, family_photo_store
from therapy.shared.consent import CONSENT_VERSION

PAGES = ['/word-guessing/', '/hear-and-tap/', '/pronunciation-game/', '/phrases/', '/bosluk/',
         '/word-pronunciation/', '/reverse-dictionary/', '/bu-kim/', '/yakinimi-bul/', '/opposites/']
GAMES = ['/memory/', '/image_memory/']
# Every level of every exercise
LEVELS = [(page, None) for page in ('/word-guessing/', '/bu-kim/')] + [
    (page, level) for pages, levels in [
        (['/hear-and-tap/', '/phrases/', '/opposites/'], ['kolay', 'orta', 'zor']),
        (['/bosluk/', '/reverse-dictionary/', '/yakinimi-bul/'], ['kolay', 'zor']),
        (['/pronunciation-game/', '/word-pronunciation/'], ['kelime', 'cumle']),
        (GAMES, ['Kolay', 'Cok Zor'])] for page in pages for level in levels]


@pytest.fixture
def saved(monkeypatch):
    rows = []
    monkeypatch.setattr(answers, '_save', lambda exercise, item: rows.append((item['id'], item['result'])))
    return rows


@pytest.fixture
def client(monkeypatch, saved):
    words = iter([f'kelime{number}' for number in range(10000)])

    def new_word(*args, **kwargs):
        word = next(words)
        return {'word': word, 'tr_word': word, 's3_key': f'{word}.jpeg', 'meaning_hint': f'{word} nedir',
                'first_syllable': 'ke', 'clue': f'{word} için ipucu', 'accepted': [],
                'sentence': f'Ali {random.choice(["okula", "eve"])} {next(words)} ile gitti.'}

    def new_pictures(token, count, *args, **kwargs):
        choices = [new_word() for _ in range(count)]
        return {'word': choices[0]['word'], 'choices': choices}

    for module, name in [(word_guessing, 'get_word'), (data_services, 'get_word'),
                         (data_services, 'get_sentence'), (bosluk, 'get_sentence'),
                         (bosluk, 'get_random_sentence'), (reverse_dictionary, 'get_clue_word'),
                         (image_memory, 'get_random_entry')]:
        monkeypatch.setattr(module, name, new_word)
    monkeypatch.setattr(hear_and_tap, 'get_picture_choices', new_pictures)
    monkeypatch.setattr(item_picker, 'get_last_answers', lambda token, exercise: [])
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(phrases, 'tries_today', lambda exercise: 0)
    for module in (word_guessing, hear_and_tap, image_memory, family_photo_store):
        monkeypatch.setattr(module, 'get_image_url', lambda key: f'https://example.com/{key}')
    monkeypatch.setattr(family_photo_store, '_read_photos', lambda: [
        {'id': f'p{number}', 'name': f'Kişi {number}', 'relation': 'Kızım'} for number in range(9)])
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(user_id='u1', access_token='token-1', consent_version=CONSENT_VERSION)
    return client


def open_page(client, address):
    response = client.get(address)
    assert response.status_code == 200, address
    return response.get_data(as_text=True)


def address_of(html):
    """The address the page gives itself, which back and reload then open"""
    return json.loads(re.search(r"replaceState\(history.state, '', (.*?)\);", html)[1])


def so_far(html):
    return json.loads(re.search(r'const SO_FAR = (.*);', html)[1])


def next_of(html):
    links = re.findall(r'<a class="exercise-button[^"]*" href="([^"]+)">(?:Geç|Sonraki|Bitir)</a>', html)
    assert len(set(links)) == 1
    return links[0].replace('&amp;', '&')


def without_next(html):
    """Only the link to the next item changes once the patient has seen that one"""
    return html.replace(next_of(html).replace('&', '&amp;'), '')


def item_of(client, page):
    exercise = {'bu-kim': 'family_naming', 'yakinimi-bul': 'family_tap'}.get(
        page.strip('/'), page.strip('/').replace('-', '_'))
    with client.session_transaction() as session:
        return session[f'item_{exercise}']


@pytest.mark.parametrize('page, level', LEVELS)
def test_back_and_forward_show_the_same_items(client, page, level):
    first = open_page(client, f'{page}?level={level}' if level else page)
    second = open_page(client, next_of(first))
    third = open_page(client, next_of(second))
    assert len({without_next(html) for html in (first, second, third)}) == 3

    again = open_page(client, address_of(second))
    assert without_next(again) == without_next(second)
    assert without_next(open_page(client, address_of(first))) == without_next(first)
    # Geç then leads through the items already seen, to the one the patient was at
    assert without_next(open_page(client, next_of(again))) == without_next(third)


@pytest.mark.parametrize('page', PAGES + GAMES)
def test_loading_the_page_again_keeps_the_item(client, saved, page):
    html = open_page(client, page)
    assert open_page(client, address_of(html)) == html
    assert not saved


@pytest.mark.parametrize('page', PAGES + GAMES)
def test_starting_the_exercise_again_brings_new_items(client, page):
    first = open_page(client, page)
    open_page(client, next_of(first))
    assert without_next(open_page(client, page)) != without_next(first)


@pytest.mark.parametrize('page', GAMES)
def test_back_to_the_choices_of_a_round(client, page):
    open_page(client, page)
    play = open_page(client, f'{page}play?round=1')
    open_page(client, next_of(play))
    assert without_next(open_page(client, address_of(play))) == without_next(play)
    keys = re.findall(r'data-key="(.*?)"', play)
    assert any(client.post(f'{page}check', data={'key': key}).get_json()['is_right'] for key in keys)


def test_an_item_skipped_before_can_still_be_answered(client, saved):
    first = open_page(client, '/word-guessing/')
    item = item_of(client, '/word-guessing/')
    open_page(client, next_of(first))
    open_page(client, address_of(first))
    assert client.post('/word-guessing/answer', json={'text': item['expected']}).get_json()['is_right']
    assert saved == [(item['id'], 'skipped'), (item['id'], 'right')]


def test_a_solved_item_comes_back_solved(client, saved):
    first = open_page(client, '/word-guessing/')
    assert so_far(first) == {'reply': None, 'wrong_places': [], 'hints': []}
    item = item_of(client, '/word-guessing/')
    client.post('/word-guessing/hint?number=1')
    reply = client.post('/word-guessing/answer', json={'text': item['expected']}).get_json()
    open_page(client, next_of(first))
    seen = so_far(open_page(client, address_of(first)))
    assert seen['reply'] == reply
    assert [hint['number'] for hint in seen['hints']] == [1]
    # The end of an exercise also keeps the last item
    last = open_page(client, '/word-guessing/?item=8')
    open_page(client, next_of(last))
    assert without_next(open_page(client, address_of(last))) == without_next(last)


def test_all_hints_used(client):
    first = open_page(client, '/word-guessing/')
    for number in (1, 2, 3):
        client.post(f'/word-guessing/hint?number={number}')
    html = open_page(client, address_of(first))
    assert len(so_far(html)['hints']) == 3
    # The script that shows them needs the button, even with nothing left to offer
    assert re.search(r'id="hint-button"[^>]*\shidden', html)
    assert 'word-hints.js' in html


def test_taps_come_back(client):
    first = open_page(client, '/hear-and-tap/?level=orta')
    item = item_of(client, '/hear-and-tap/')
    choices = item['data']['choices']
    wrong = [place for place, word in enumerate(choices) if word != item['expected']]
    client.post('/hear-and-tap/answer', json={'text': str(wrong[0])})
    open_page(client, next_of(first))
    seen = so_far(open_page(client, address_of(first)))
    assert (seen['reply'], seen['wrong_places']) == (None, wrong[:1])
    reply = client.post('/hear-and-tap/answer', json={'text': str(wrong[1])}).get_json()
    assert reply['is_over']
    assert so_far(open_page(client, address_of(first)))['reply'] == reply


def test_going_back_does_not_count_twice_in_the_daily_session(client, plans):
    def step():
        return next(step for step in plans['u1']['daily_session']['steps'] if step['exercise'] == 'word_guessing')

    first = open_page(client, client.get('/bugun?egzersiz=word_guessing').location)
    assert 'bugun=1' in address_of(first)
    second = open_page(client, next_of(first))
    assert step()['done'] == 1
    again = open_page(client, address_of(first))
    answer = item_of(client, '/word-guessing/')['expected']
    client.post('/word-guessing/answer', json={'text': answer})
    assert (step()['done'], step()['good']) == (1, 0)
    # The item the patient was at still counts
    assert without_next(open_page(client, next_of(again))) == without_next(second)
    answer = item_of(client, '/word-guessing/')['expected']
    client.post('/word-guessing/answer', json={'text': answer})
    assert (step()['done'], step()['good']) == (2, 1)
    open_page(client, next_of(second))
    assert step()['done'] == 2


def test_a_deleted_family_photo_gives_another_one(client, monkeypatch):
    first = open_page(client, '/bu-kim/')
    name = item_of(client, '/bu-kim/')['expected']
    left = [{'id': 'p10', 'name': 'Ayşe', 'relation': 'Kızım'}]
    monkeypatch.setattr(family_photo_store, '_read_photos', lambda: left)
    assert name != 'Ayşe'
    open_page(client, address_of(first))
    assert item_of(client, '/bu-kim/')['expected'] == 'Ayşe'


def test_telaffuz_closed_for_today_still_shows_solved_words(client, monkeypatch):
    first = open_page(client, '/word-pronunciation/')
    second = open_page(client, next_of(first))
    expected = item_of(client, '/word-pronunciation/')['expected']
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: expected)
    client.post('/word-pronunciation/answer', data={'audio': (BytesIO(b'x'), 'ses')})
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 40)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 40)
    assert so_far(open_page(client, address_of(second)))['reply']['is_right']
    assert 'Bugünlük bu kadar' in open_page(client, address_of(first))


def test_another_account_does_not_get_the_items(client):
    first = open_page(client, '/word-guessing/')
    word = item_of(client, '/word-guessing/')['expected']
    open_page(client, next_of(first))
    with client.session_transaction() as session:
        session.clear()
        session.update(user_id='u2', access_token='token-2', consent_version=CONSENT_VERSION)
    assert word not in open_page(client, address_of(first))


def test_logging_out_removes_the_items(client, monkeypatch):
    open_page(client, '/bu-kim/')
    assert client.get_cookie('past_family_naming', path='/bu-kim')
    monkeypatch.setattr('therapy.services.auth_service.auth_service.sign_out', lambda token: None)
    client.get('/logout')
    assert not client.get_cookie('past_family_naming', path='/bu-kim')


@pytest.mark.parametrize('page, level', LEVELS)
def test_the_cookie_stays_small(client, page, level):
    html = open_page(client, f'{page}?level={level}' if level else page)
    first = html
    while 'Tebrikler!' not in (html := open_page(client, next_of(html))):
        last = html
    past = next(cookie for cookie in client._cookies.values() if cookie.key.startswith('past_'))
    assert len(past.value) <= past_items.MAX_COOKIE_LENGTH
    assert without_next(open_page(client, address_of(last))) == without_next(last)
    assert without_next(open_page(client, address_of(first))) == without_next(first)

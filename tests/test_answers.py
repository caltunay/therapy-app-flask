import base64
import io
import json
import time
import unicodedata
from types import SimpleNamespace

import pytest
import requests

import answers
import bosluk
import image_memory
import pronunciation_game
import reverse_dictionary
import word_guessing
import word_pronunciation
from answers import score_text
from app import app
from auth_service import auth_service
from consent import CONSENT_VERSION


@pytest.fixture
def saved(monkeypatch):
    """Stand in for the Supabase table: rows by id"""
    rows = {}

    def post(url, headers, json, timeout):
        assert headers['Authorization'] == 'Bearer token-1'
        if 'ignore-duplicates' in headers['Prefer']:
            rows.setdefault(json['id'], json)
        else:
            rows[json['id']] = json
        return SimpleNamespace(raise_for_status=lambda: None)

    monkeypatch.setattr(answers.requests, 'post', post)
    return rows


@pytest.fixture
def client(monkeypatch):
    words = iter({'s3_key': f'key{i}', 'eng_word': 'x', 'tr_word': word}
                 for i, word in enumerate(['masa', 'kedi', 'elma', 'araba', 'kitap', 'balık'] * 5))
    for module in (word_guessing, image_memory, pronunciation_game, word_pronunciation):
        monkeypatch.setattr(module, 'get_random_entry', lambda: next(words))
    for module in (word_guessing, image_memory):
        monkeypatch.setattr(module, 'get_image_url', lambda key: f'https://example.com/{key}')
    monkeypatch.setattr(reverse_dictionary, 'get_random_dictionary_entry',
                        lambda: {'word': 'masa', 'description_formatted': 'Üstünde yemek yenir.'})
    monkeypatch.setattr(bosluk, 'get_random_sentence', lambda difficulty: {'sentence': 'Masa.'})
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 'u1'
        session['access_token'] = 'token-1'
        session['consent_version'] = CONSENT_VERSION
    return client


def only(saved):
    assert len(saved) == 1
    return next(iter(saved.values()))


def outcome(row):
    return row['result'], row['score'], row['tries'], row['hints_used'], row['level']


@pytest.mark.parametrize('expected, guess, score, result', [
    ('İnek', 'inek', 100, 'right'),
    ('Ispanak', 'ıspanak', 100, 'right'),
    ('Ali, süt içer.', '  ali süt  İÇER', 100, 'right'),
    ('süt', unicodedata.normalize('NFD', 'süt'), 100, 'right'),
    ('masa', 'kasa', 75, 'close'),
    ('masa', 'kas', 50, 'wrong'),
    ('masa', '?', 0, 'wrong'),
    ('a' * 300, 'a' * 299 + 'b', 99, 'close'),
])
def test_only_an_exact_match_is_right(expected, guess, score, result):
    assert score_text(expected, guess) == (score, result)


@pytest.mark.parametrize('exercise, page, guess_url, difficulty', [
    ('word_guessing', '/word-guessing/', '/word-guessing/word-guess', None),
    ('pronunciation_game', '/pronunciation-game/?mode=kelime', '/pronunciation-game/guess', 'kelime'),
    ('reverse_dictionary', '/reverse-dictionary/?mode=zor', '/reverse-dictionary/guess', 'zor'),
])
def test_typed_tries_make_one_answer(client, saved, exercise, page, guess_url, difficulty):
    client.get(page)
    close = client.post(guess_url, json={'guess': 'kasa'}).get_json()
    assert close['result'] == 'close'
    assert not close.get('is_correct')
    assert outcome(only(saved)) == ('close', 75, 1, 0, difficulty)

    assert client.post(guess_url, json={'guess': 'Masa'}).get_json()['result'] == 'right'
    client.post(guess_url, json={'guess': 'kedi'})  # practising after the right answer
    row = only(saved)
    assert outcome(row) == ('right', 100, 2, 0, difficulty)
    assert (row['user_id'], row['exercise_name']) == ('u1', exercise)
    assert (row['to_be_guessed'], row['user_guess']) == ('masa', 'Masa')


def test_spoken_try_saves_text_and_never_audio(client, saved, monkeypatch):
    monkeypatch.setattr(word_pronunciation, 'transcribe_audio', lambda audio: 'kasa')
    client.get('/word-pronunciation/')
    client.post('/word-pronunciation/assess-pronunciation',
                data={'audio': (io.BytesIO(b'secret-audio'), 'a.webm')})
    row = only(saved)
    assert outcome(row) == ('close', 75, 1, 0, 'kelime')
    assert row['user_guess'] == 'kasa'
    assert 'secret-audio' not in str(row)


@pytest.mark.parametrize('difficulty', ['kolay', 'zor'])
def test_bosluk_saves_taps(client, saved, difficulty):
    client.get(f'/bosluk/?difficulty={difficulty}')
    with client.session_transaction() as session:
        right_choice = session['bosluk_right_choice']
    assert client.post('/bosluk/answer', json={'choice': 'x'}).get_json() == {'is_correct': False}
    assert outcome(only(saved)) == ('wrong', 0, 1, 0, difficulty)
    client.post('/answers/listened', json={'exercise': 'bosluk'})
    assert client.post('/bosluk/answer', json={'choice': right_choice}).get_json() == {'is_correct': True}
    row = only(saved)
    assert outcome(row) == ('right', 100, 2, 1, difficulty)
    assert (row['to_be_guessed'], row['exercise_data']) == ('masa', {'sentence': 'Masa.'})


@pytest.mark.parametrize('wrong_taps, expected', [
    (0, ('right', 100, 2, 0, 'kolay')),
    (1, ('wrong', 66, 3, 0, 'kolay')),
])
def test_number_round_is_right_only_without_a_wrong_tap(client, saved, wrong_taps, expected):
    for _ in range(2):  # the second round must not remember the first
        saved.clear()
        client.get('/memory/?difficulty=Kolay')
        client.get('/memory/play')
        with client.session_transaction() as session:
            numbers = session['original_numbers']
        wrong = next(n for n in range(101) if n not in numbers)
        for number in [wrong] * wrong_taps + numbers:
            client.post('/memory/check', data={'key': number})
        assert outcome(only(saved)) == expected
    assert only(saved)['to_be_guessed'] == ', '.join(map(str, numbers))


def test_unfinished_round_does_not_score_full_marks(client, saved):
    client.get('/memory/?difficulty=Kolay')
    client.get('/memory/play')
    with client.session_transaction() as session:
        number = session['original_numbers'][0]
    client.post('/memory/check', data={'key': number})
    assert outcome(only(saved)) == ('wrong', 50, 1, 0, 'kolay')


def test_picture_round_stops_when_no_picture_loads(client, monkeypatch):
    client.get('/image_memory/')
    monkeypatch.setattr(image_memory, 'get_random_entry', lambda: None)
    assert client.get('/image_memory/').status_code == 503
    assert client.get('/image_memory/play').status_code == 503


def test_picture_round_saves_words(client, saved):
    client.get('/image_memory/?difficulty=Kolay')
    client.get('/image_memory/play')
    for key in ('key2', 'key0', 'key1'):
        client.post('/image_memory/check', data={'key': key})
    row = only(saved)
    assert outcome(row) == ('wrong', 66, 3, 0, 'kolay')
    assert (row['to_be_guessed'], row['user_guess']) == ('masa, kedi', 'elma, masa, kedi')


@pytest.mark.parametrize('page, next_page', [
    ('/word-guessing/', '/word-guessing/?next=1'),
    ('/bosluk/', '/bosluk/?next=1'),
    ('/memory/', '/memory/?round=2'),
    ('/image_memory/', '/image_memory/?round=2'),
])
def test_asking_for_the_next_page_saves_a_skip(client, saved, page, next_page):
    client.get(page)
    client.get(page)  # opening the exercise again is not a skip
    assert not saved
    client.get(next_page)
    row = only(saved)
    assert row['result'] == 'skipped'
    assert (row['user_guess'], row['score'], row['tries']) == ('', 0, 0)


@pytest.mark.parametrize('page, next_url, other_mode', [
    ('/word-pronunciation/', '/word-pronunciation/get-random-content', 'cumle'),
    ('/pronunciation-game/', '/pronunciation-game/get-new-content', 'cumle'),
    ('/reverse-dictionary/', '/reverse-dictionary/get-new-content', 'zor'),
])
def test_next_button_saves_a_skip_but_a_mode_change_does_not(client, saved, monkeypatch,
                                                             page, next_url, other_mode):
    for module in (word_pronunciation, pronunciation_game):
        monkeypatch.setattr(module, 'get_random_sentence', lambda: {'sentence': 'Ali gitti.'})
    client.get(page)
    client.post(next_url, json={'mode': other_mode})
    assert not saved
    client.post(next_url, json={'mode': other_mode})
    assert only(saved)['result'] == 'skipped'


def test_next_after_a_try_saves_nothing_more(client, saved):
    client.get('/word-guessing/')
    client.post('/word-guessing/word-guess', json={'guess': 'x'})
    client.get('/word-guessing/?next=1')
    assert only(saved)['result'] == 'wrong'


def test_hints_are_counted_before_and_after_a_try(client, saved):
    client.get('/word-guessing/')
    client.post('/word-guessing/hint')
    client.post('/word-guessing/word-guess', json={'guess': 'x'})
    client.post('/answers/listened', json={'exercise': 'word_guessing'})
    assert only(saved)['hints_used'] == 2


def test_filling_in_every_letter_is_right(client, saved):
    client.get('/word-guessing/')
    for index, letter in enumerate('masa'):
        client.post('/word-guessing/guess', json={'index': index, 'letter': letter})
    assert outcome(only(saved)) == ('right', 100, 1, 0, None)


def test_nothing_is_saved_when_no_word_was_found(client, saved, monkeypatch):
    monkeypatch.setattr(pronunciation_game, 'get_random_entry', lambda: None)
    client.get('/pronunciation-game/')
    client.post('/pronunciation-game/guess', json={'guess': 'Kelime bulunamadı'})
    client.post('/pronunciation-game/get-new-content', json={})
    assert not saved


def test_exercise_goes_on_when_saving_fails(client, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise requests.ConnectionError('masa')

    monkeypatch.setattr(answers.requests, 'post', fail)
    client.get('/word-guessing/')
    response = client.post('/word-guessing/word-guess', json={'guess': 'masa'})
    assert response.get_json()['result'] == 'right'
    assert 'masa' not in capsys.readouterr().out.split('Answer not saved')[1]


def test_saving_needs_a_login(saved):
    client = app.test_client()
    assert client.post('/bosluk/answer', json={'choice': 'x'}).status_code == 302
    assert client.post('/answers/listened', json={'exercise': 'bosluk'}).status_code == 302
    assert not saved


def access_token(expires_in):
    payload = base64.urlsafe_b64encode(json.dumps({'exp': time.time() + expires_in}).encode())
    return f"head.{payload.decode().rstrip('=')}.signature"


def set_login(client, expires_in, refresh_token='refresh-1'):
    with client.session_transaction() as session:
        session['access_token'] = access_token(expires_in)
        session['refresh_token'] = refresh_token


def fake_refresh(monkeypatch, reply):
    calls = []

    def refresh_session(token):
        calls.append(token)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(session=reply)

    monkeypatch.setattr(auth_service, '_client', lambda: SimpleNamespace(
        auth=SimpleNamespace(refresh_session=refresh_session)))
    return calls


def test_old_access_token_is_renewed_once(client, saved, monkeypatch):
    calls = fake_refresh(monkeypatch, SimpleNamespace(access_token='token-1', refresh_token='refresh-2'))
    set_login(client, expires_in=10)
    client.get('/word-guessing/')
    client.post('/word-guessing/word-guess', json={'guess': 'masa'})
    assert calls == ['refresh-1']
    assert only(saved)['result'] == 'right'
    with client.session_transaction() as session:
        assert session['refresh_token'] == 'refresh-2'


def test_fresh_access_token_is_kept(client, monkeypatch):
    calls = fake_refresh(monkeypatch, None)
    set_login(client, expires_in=3000)
    assert client.get('/word-guessing/').status_code == 200
    assert not calls


@pytest.mark.parametrize('status, page_status', [(400, 302), (429, 200), (0, 200)])
def test_only_a_refused_renewal_logs_out(client, monkeypatch, status, page_status):
    error = Exception()
    error.status = status
    fake_refresh(monkeypatch, error)
    set_login(client, expires_in=-10)
    assert client.get('/word-guessing/').status_code == page_status

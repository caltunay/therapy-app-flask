import base64
import io
import json
import time
import unicodedata
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
import requests

from app import app
from therapy.exercises import bosluk, image_memory, reverse_dictionary, word_guessing
from therapy.practice import answers, voice
from therapy.practice.answers import score_text
from therapy.practice.word_hints import first_syllable, hints_for
from therapy.services import data_services, read_aloud, supabase_rest
from therapy.services.auth_service import auth_service
from therapy.shared.consent import CONSENT_VERSION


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

    def get(url, headers, params, timeout):
        assert headers['Authorization'] == 'Bearer token-1'
        assert params['user_id'] == 'eq.u1'
        tries = [{'tries': row['tries']} for row in rows.values()
                 if params['exercise_name'] == f"eq.{row['exercise_name']}"]
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: tries)

    monkeypatch.setattr(supabase_rest.http, 'post', post)
    monkeypatch.setattr(supabase_rest.http, 'get', get)
    return rows


@pytest.fixture
def client(monkeypatch):
    words = iter([{'s3_key': f'key{i}', 'eng_word': 'x', 'tr_word': word}
                 for i, word in enumerate(['masa', 'kedi', 'elma', 'araba', 'kitap', 'balık'] * 5)])
    monkeypatch.setattr(image_memory, 'get_random_entry', lambda: next(words))
    for module in (word_guessing, data_services):
        monkeypatch.setattr(module, 'get_word', lambda *args, **kwargs: {
            **next(words), 'meaning_hint': 'Üstünde yemek yenir.', 'first_syllable': 'ma'})
    for module in (word_guessing, image_memory):
        monkeypatch.setattr(module, 'get_image_url', lambda key: f'https://example.com/{key}')
    monkeypatch.setattr(reverse_dictionary, 'get_clue_word',
                        lambda *args, **kwargs: {'word': 'masa', 'clue': 'Üstünde yemek yenir.', 'accepted': []})
    monkeypatch.setattr(bosluk, 'get_random_sentence', lambda difficulty: {'sentence': 'Masa.'})
    monkeypatch.setattr(bosluk, 'get_sentence', lambda *args, **kwargs: {'sentence': 'Masa.'})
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


def send_text(client, page, text):
    return client.post(page + 'answer', json={'text': text}).get_json()


def speak(client, audio=b'x'):
    return client.post('/word-pronunciation/answer', data={'audio': (io.BytesIO(audio), 'a.webm')})


@pytest.mark.parametrize('exercise, page, level', [
    ('word_guessing', '/word-guessing/', None),
    ('pronunciation_game', '/pronunciation-game/', 'kelime'),
    ('reverse_dictionary', '/reverse-dictionary/', 'zor'),
])
def test_typed_tries_make_one_answer(client, saved, exercise, page, level):
    client.get(page + (f'?level={level}' if level else ''))
    assert send_text(client, page, 'kasa') == {'is_right': False, 'message': 'Çok yakın. Bir daha dene.'}
    assert outcome(only(saved)) == ('close', 75, 1, 0, level)
    assert send_text(client, page, 'x') == {'is_right': False, 'message': 'Henüz değil. Bir daha dene.'}

    assert send_text(client, page, 'Masa') == {'is_right': True, 'message': 'Doğru!', 'answer': 'masa'}
    send_text(client, page, 'kedi')  # practising after the right answer
    row = only(saved)
    assert outcome(row) == ('right', 100, 3, 0, level)
    assert (row['user_id'], row['exercise_name']) == ('u1', exercise)
    assert (row['to_be_guessed'], row['user_guess']) == ('masa', 'Masa')


@pytest.mark.parametrize('body', [None, [], {'text': ' '}, {'text': 5}])
def test_empty_text_is_refused(client, saved, body):
    client.get('/word-guessing/')
    assert client.post('/word-guessing/answer', json=body).status_code == 400
    assert not saved


def test_spoken_try_saves_text_and_never_audio(client, saved, monkeypatch):
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: 'kasa')
    client.get('/word-pronunciation/')
    speak(client, b'secret-audio')
    row = only(saved)
    assert outcome(row) == ('close', 75, 1, 0, 'kelime')
    assert row['user_guess'] == 'kasa'
    assert 'secret-audio' not in str(row)


def test_telaffuz_closes_after_40_voice_tries_and_typing_goes_on(client, saved, monkeypatch):
    heard = []
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: heard.append(audio) or 'x')
    client.get('/word-pronunciation/')
    replies = [speak(client).get_json() for _ in range(41)]
    assert [reply['is_closed'] for reply in replies] == [False] * 39 + [True] * 2
    assert len(heard) == 40
    assert only(saved)['tries'] == 40

    page = client.get('/word-pronunciation/').get_data(as_text=True)
    assert 'yarın yine açılacak' in page and 'speak-button' not in page
    client.get('/word-guessing/')
    assert send_text(client, '/word-guessing/', 'masa')['is_right'] is False
    client.get('/pronunciation-game/')
    assert client.post('/pronunciation-game/answer', json={'text': 'x'}).status_code == 200


def test_voice_tries_are_counted_from_midnight_in_turkey(client, monkeypatch):
    asked = []

    class Clock(datetime):
        @classmethod
        def now(cls, tz):
            return datetime(2026, 12, 28, 21, 30, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(answers, 'datetime', Clock)
    monkeypatch.setattr(supabase_rest.http, 'get', lambda url, params, **kwargs: asked.append(params)
                        or SimpleNamespace(raise_for_status=lambda: None, json=lambda: []))
    client.get('/word-pronunciation/')
    assert asked[0]['timestamp'] == 'gte.2026-12-29T00:00:00+03:00'


def test_telaffuz_stays_open_when_tries_cannot_be_counted(client, monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError('x')

    monkeypatch.setattr(supabase_rest.http, 'get', fail)
    assert 'speak-button' in client.get('/word-pronunciation/').get_data(as_text=True)


def test_recording_after_the_right_answer_is_refused(client, saved, monkeypatch):
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: 'masa')
    client.get('/word-pronunciation/')
    assert speak(client).get_json()['is_right']
    assert speak(client).status_code == 400


@pytest.mark.parametrize('level', ['kolay', 'zor'])
def test_bosluk_saves_taps(client, saved, level):
    client.get(f'/bosluk/?level={level}')
    with client.session_transaction() as session:
        right_choice = session['bosluk_right_choice']
    assert send_text(client, '/bosluk/', 'x') == {'is_right': False, 'message': 'Henüz değil. Bir daha dene.'}
    assert outcome(only(saved)) == ('wrong', 0, 1, 0, level)
    assert send_text(client, '/bosluk/', right_choice) == {
        'is_right': True, 'message': 'Doğru! masa', 'sentence': 'Masa.'}
    row = only(saved)
    assert outcome(row) == ('right', 100, 2, 0, level)
    assert (row['to_be_guessed'], row['exercise_data']) == ('masa', {'sentence': 'Masa.'})


@pytest.mark.parametrize('wrong_taps, expected', [
    (0, ('right', 100, 2, 0, 'kolay')),
    (1, ('wrong', 66, 3, 0, 'kolay')),
])
def test_number_round_is_right_only_without_a_wrong_tap(client, saved, wrong_taps, expected):
    for _ in range(2):  # the second round must not remember the first
        saved.clear()
        client.get('/memory/?level=Kolay')
        client.get('/memory/play')
        with client.session_transaction() as session:
            numbers = session['original_numbers']
        wrong = next(n for n in range(101) if n not in numbers)
        for number in [wrong] * wrong_taps + numbers:
            client.post('/memory/check', data={'key': number})
        assert outcome(only(saved)) == expected
    assert only(saved)['to_be_guessed'] == ', '.join(map(str, numbers))


def test_unfinished_round_does_not_score_full_marks(client, saved):
    client.get('/memory/?level=Kolay')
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
    client.get('/image_memory/?level=Kolay')
    client.get('/image_memory/play')
    for key in ('key2', 'key0', 'key1'):
        client.post('/image_memory/check', data={'key': key})
    row = only(saved)
    assert outcome(row) == ('wrong', 66, 3, 0, 'kolay')
    assert (row['to_be_guessed'], row['user_guess']) == ('masa, kedi', 'elma, masa, kedi')


@pytest.mark.parametrize('page, next_page', [
    ('/word-guessing/', '/word-guessing/?item=2'),
    ('/bosluk/', '/bosluk/?item=2'),
    ('/pronunciation-game/', '/pronunciation-game/?item=2'),
    ('/reverse-dictionary/', '/reverse-dictionary/?item=2'),
    ('/word-pronunciation/', '/word-pronunciation/?item=2'),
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


def test_changing_the_level_is_not_a_skip(client, saved, monkeypatch):
    monkeypatch.setattr(data_services, 'get_sentence', lambda *args: {'sentence': 'Ali gitti.'})
    client.get('/pronunciation-game/?level=kelime')
    assert 'textarea' in client.get('/pronunciation-game/?level=cumle').get_data(as_text=True)
    assert not saved
    client.get('/pronunciation-game/?item=2')  # the level stays
    assert (only(saved)['to_be_guessed'], only(saved)['level']) == ('Ali gitti.', 'cumle')


def test_next_after_a_try_saves_nothing_more(client, saved):
    client.get('/word-guessing/')
    send_text(client, '/word-guessing/', 'x')
    client.get('/word-guessing/?item=2')
    assert only(saved)['result'] == 'wrong'


def ask_hint(client, page, number):
    return client.post(f'{page}hint?number={number}')


def test_hints_come_in_order_and_the_word_after_the_last_is_right(client, saved):
    page = '/word-guessing/'
    assert 'İpucu: Anlamı' in client.get(page).get_data(as_text=True)
    syllable = {'number': 2, 'kind': 'syllable', 'name': 'İlk hecesi'}
    word = {'number': 3, 'kind': 'word', 'name': 'Kelime'}
    assert ask_hint(client, page, 1).get_json() == {
        'number': 1, 'kind': 'meaning', 'name': 'Anlamı', 'text': 'Üstünde yemek yenir.', 'next': syllable}
    send_text(client, page, 'x')
    assert ask_hint(client, page, 2).get_json() == {**syllable, 'text': 'ma...', 'next': word}
    assert ask_hint(client, page, 3).get_json() == {**word, 'text': 'masa', 'next': None}
    assert send_text(client, page, 'masa')['is_right']
    assert outcome(only(saved)) == ('right', 100, 2, 3, None)
    assert ask_hint(client, page, 3).status_code == 400


def test_reverse_dictionary_hints_start_at_the_first_syllable(client, saved):
    page = '/reverse-dictionary/'
    assert 'İpucu: İlk hecesi' in client.get(page).get_data(as_text=True)
    assert ask_hint(client, page, 1).get_json()['text'] == 'ma...'
    last = ask_hint(client, page, 2).get_json()
    assert (last['text'], last['next']) == ('masa', None)
    send_text(client, page, 'masa')
    assert only(saved)['hints_used'] == 2


def test_another_word_with_the_same_meaning_is_right(client, saved, monkeypatch):
    monkeypatch.setattr(reverse_dictionary, 'get_clue_word', lambda *args, **kwargs: {
        'word': 'doktor', 'clue': 'Hastaları muayene eder.', 'accepted': ['hekim']})
    page = '/reverse-dictionary/'
    client.get(page)
    assert send_text(client, page, 'hekin')['message'] == 'Çok yakın. Bir daha dene.'
    assert send_text(client, page, 'Hekim') == {'is_right': True, 'message': 'Doğru!', 'answer': 'doktor'}
    row = only(saved)
    assert outcome(row) == ('right', 100, 2, 0, 'kolay')
    assert (row['to_be_guessed'], row['user_guess']) == ('doktor', 'Hekim')


def test_the_next_clue_word_is_picked_for_the_patient(client, saved, monkeypatch):
    asked = []

    def post(url, headers, json, timeout):
        if '/rpc/' not in url:
            # A skipped item being saved
            return SimpleNamespace(raise_for_status=lambda: None)
        asked.append((url.split('/')[-1], headers['Authorization'], json))
        return SimpleNamespace(status_code=200, json=lambda: [
            {'word': f'kelime{len(asked)}', 'clue': 'Bir şey.', 'accepted': []}])

    monkeypatch.setattr(reverse_dictionary, 'get_clue_word', data_services.get_clue_word)
    monkeypatch.setattr(supabase_rest.http, 'post', post)
    for number in (1, 2, 3):
        client.get(f'/reverse-dictionary/?item={number}')
    assert asked == [
        ('next_clue_word', 'Bearer token-1', {'wants_missed': False, 'current_word': None}),
        ('next_clue_word', 'Bearer token-1', {'wants_missed': True, 'current_word': 'kelime1'}),
        ('next_clue_word', 'Bearer token-1', {'wants_missed': False, 'current_word': 'kelime2'}),
    ]


def test_asking_for_the_same_hint_again_counts_once(client, saved):
    client.get('/word-guessing/')
    for _ in range(2):
        ask_hint(client, '/word-guessing/', 1)
    send_text(client, '/word-guessing/', 'x')
    assert only(saved)['hints_used'] == 1


@pytest.mark.parametrize('number', ['0', '4', 'x', '-1'])
def test_unknown_hints_are_refused(client, number):
    client.get('/word-guessing/')
    assert ask_hint(client, '/word-guessing/', number).status_code == 400
    assert client.get(f'/word-guessing/listen-hint?number={number}').status_code == 400


def test_hints_are_read_aloud(client, monkeypatch):
    monkeypatch.setattr(read_aloud, '_speech', lambda text: text.encode())
    client.get('/word-guessing/')
    heard = [client.get(f'/word-guessing/listen-hint?number={number}').data.decode() for number in (1, 2, 3)]
    assert heard == ['Üstünde yemek yenir.', 'ma', 'masa']


@pytest.mark.parametrize('word, syllable', [
    ('Araba', 'A'), ('Şemsiye', 'Şem'), ('Saat', 'Sa'), ('İnek', 'İ'), ('Kontrol Odası', 'Kon'),
    ('Astronot', 'As'), ('Sandviç', 'Sand'), ('Çay Bardağı', 'Çay'), ('Türkçe', 'Türk'), ('kuş', 'kuş'),
])
def test_first_syllable(word, syllable):
    assert first_syllable(word) == syllable


def test_a_word_of_one_syllable_skips_the_syllable_hint():
    assert [hint['kind'] for hint in hints_for('kuş', 'Uçar.')] == ['meaning', 'word']


@pytest.mark.parametrize('page, module, name', [
    ('/word-guessing/', word_guessing, 'get_word'),
    ('/pronunciation-game/', data_services, 'get_word'),
    ('/word-pronunciation/', data_services, 'get_word'),
    ('/reverse-dictionary/', reverse_dictionary, 'get_clue_word'),
    ('/bosluk/', bosluk, 'get_random_sentence'),
])
def test_page_says_so_when_no_word_was_found(client, saved, monkeypatch, page, module, name):
    monkeypatch.setattr(module, name, lambda *args, **kwargs: None)
    if page == '/bosluk/':
        monkeypatch.setattr(bosluk, 'get_sentence', lambda *args, **kwargs: None)
    response = client.get(page)
    assert response.status_code == 503
    assert 'Biraz sonra bir daha dene.' in response.get_data(as_text=True)
    assert not saved


@pytest.mark.parametrize('page, right, spoken', [
    ('/word-guessing/', 'masa', 'masa'),
    ('/reverse-dictionary/', 'masa', 'masa'),
    ('/bosluk/?level=zor', 'masa', 'Masa.'),
])
def test_the_answer_is_read_aloud_only_after_a_right_answer(client, saved, monkeypatch, page, right, spoken):
    read = []
    monkeypatch.setattr(read_aloud, '_speech', lambda text: read.append(text) or b'mp3')
    client.get(page)
    base = page.split('?')[0]
    assert client.get(base + 'listen').status_code == 404
    assert send_text(client, base, right)['is_right']
    assert client.get(base + 'listen').data == b'mp3'
    assert read == [spoken]


def test_the_task_itself_can_always_be_heard(client, saved, monkeypatch):
    read = []
    monkeypatch.setattr(read_aloud, '_speech', lambda text: read.append(text) or b'mp3')
    client.get('/pronunciation-game/')
    client.get('/pronunciation-game/listen')
    client.get('/reverse-dictionary/?level=zor')
    client.get('/reverse-dictionary/listen-clue')
    assert read == ['masa', 'Üstünde yemek yenir.']


def test_exercise_goes_on_when_saving_fails(client, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise requests.ConnectionError('masa')

    monkeypatch.setattr(supabase_rest.http, 'post', fail)
    client.get('/word-guessing/')
    assert send_text(client, '/word-guessing/', 'masa')['is_right']
    assert 'masa' not in capsys.readouterr().out.split('Answer not saved')[1]


def test_saving_needs_a_login(saved):
    client = app.test_client()
    assert client.post('/bosluk/answer', json={'text': 'x'}).status_code == 302
    assert client.post('/word-guessing/hint').status_code == 302
    assert speak(client).status_code == 302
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
    send_text(client, '/word-guessing/', 'masa')
    assert calls == ['refresh-1']
    assert only(saved)['result'] == 'right'
    with client.session_transaction() as session:
        assert session['refresh_token'] == 'refresh-2'


def test_the_sound_of_a_hint_never_changes_the_login_session(client, monkeypatch):
    client.get('/word-guessing/')
    calls = fake_refresh(monkeypatch, SimpleNamespace(access_token='token-1', refresh_token='refresh-2'))
    monkeypatch.setattr(read_aloud, '_speech', lambda text: b'mp3')
    set_login(client, expires_in=10)
    reply = client.get('/word-guessing/listen-hint?number=1')
    assert reply.data == b'mp3' and 'Set-Cookie' not in reply.headers
    assert not calls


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

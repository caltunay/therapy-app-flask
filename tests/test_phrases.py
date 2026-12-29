import io

import pytest

from app import app
from therapy.content.phrase_list import GROUPS, PHRASES
from therapy.exercises import phrases, shared_routes, word_pronunciation
from therapy.exercises.phrases import simplify
from therapy.practice import answers, item_picker, voice
from therapy.shared.consent import CONSENT_VERSION

PAGE = '/phrases/'
PHRASE = 'Su istiyorum.'
WRONG = PHRASES[PHRASE]['wrong']


@pytest.fixture
def saved(monkeypatch):
    """The answers that would be written to Supabase, one state per save"""
    rows = []
    monkeypatch.setattr(answers, '_save', lambda exercise, item: rows.append(
        {key: item[key] for key in ('expected', 'try_text', 'result', 'tries', 'hints', 'level')}))
    return rows


@pytest.fixture
def client(monkeypatch, saved):
    monkeypatch.setattr(phrases, 'pick_next', lambda *args, **kwargs: PHRASE)
    monkeypatch.setattr(phrases, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(phrases, 'read_aloud', lambda text: text)
    monkeypatch.setattr(shared_routes, 'read_aloud', lambda text: text)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(user_id='u1', access_token='token-1', consent_version=CONSENT_VERSION)
    return client


def item(client):
    with client.session_transaction() as session:
        return session['item_phrases']


def tap(client, choice):
    place = item(client)['data']['choices'].index(choice)
    return client.post(f'{PAGE}answer', json={'text': str(place)}).get_json()


def send(client, text):
    return client.post(f'{PAGE}answer', json={'text': text}).get_json()


def speak(client):
    return client.post(f'{PAGE}answer', data={'audio': (io.BytesIO(b'x'), 'ses')}).get_json()


# The list

def test_there_are_six_groups_of_ten():
    assert [len(group) for group in GROUPS] == [10] * 6
    assert len(PHRASES) == 60


@pytest.mark.parametrize('phrase', PHRASES)
def test_every_row_follows_the_rules(phrase):
    row = PHRASES[phrase]
    versions = [simplify(text) for text in [phrase, *row['accepted']]]
    wrong = [simplify(text) for text in row['wrong']]
    assert 3 <= len(versions) <= 5
    assert len(set(versions)) == len(versions)
    assert len(set(wrong)) == 3
    assert not set(versions) & set(wrong)
    assert 1 <= len(phrase.split()) <= 5


def test_no_wrong_choice_is_the_phrase_of_the_same_situation():
    situations = [row['situation'] for row in PHRASES.values()]
    assert len(set(situations)) == 60


# Tapping

@pytest.mark.parametrize('level, choices', [('kolay', [PHRASE, WRONG[0]]), ('orta', [PHRASE, *WRONG])])
def test_the_choices_at_each_level(client, level, choices):
    html = client.get(f'{PAGE}?level={level}').get_data(as_text=True)
    assert sorted(item(client)['data']['choices']) == sorted(choices)
    assert html.count('data-place=') == len(choices)
    assert html.count('/phrases/listen-choice?') == len(choices)
    assert 'Susadın.' in html


def test_right_on_the_second_tap(client, saved):
    client.get(f'{PAGE}?level=orta')
    assert tap(client, WRONG[1]) == {'is_over': False, 'message': 'Henüz değil. Bir daha dene.'}
    reply = tap(client, PHRASE)
    assert (reply['is_right'], reply['message']) == (True, 'Doğru! Su istiyorum.')
    assert (saved[-1]['result'], saved[-1]['tries'], saved[-1]['level']) == ('right', 2, 'orta')


def test_after_two_wrong_taps_the_app_shows_the_phrase(client, saved):
    client.get(f'{PAGE}?level=orta')
    tap(client, WRONG[1])
    reply = tap(client, WRONG[2])
    assert item(client)['data']['choices'][reply['right_place']] == PHRASE
    assert (reply['is_over'], reply['is_right']) == (True, False)
    assert saved[-1]['result'] == 'wrong'
    assert client.get(f'{PAGE}listen').get_data(as_text=True) == PHRASE


def test_listening_to_a_choice_is_never_an_answer(client, saved):
    client.get(f'{PAGE}?level=orta')
    heard = [client.get(f'{PAGE}listen-choice?place={place}').get_data(as_text=True) for place in range(4)]
    assert heard == item(client)['data']['choices']
    assert not saved
    assert item(client)['tries'] == item(client)['hints'] == 0
    assert client.get(f'{PAGE}listen-choice?place=4').status_code == 400


def test_the_phrase_cannot_be_heard_before_the_end(client):
    client.get(PAGE)
    assert client.get(f'{PAGE}listen').status_code == 404
    assert client.get(f'{PAGE}listen-situation').get_data(as_text=True) == 'Susadın.'


# Saying or typing

@pytest.mark.parametrize('text, is_right', [
    ('su istiyorum', True), ('Su alabilir miyim', True), ('Su verir misiniz lütfen?', True),
    ('1 bardak su', True), ('Üşüyorum', False), ('lütfen', False)])
def test_typing_the_phrase(client, saved, text, is_right):
    html = client.get(f'{PAGE}?level=zor').get_data(as_text=True)
    assert 'data-place=' not in html and 'speak-button' in html
    assert send(client, text)['is_right'] is is_right
    # The patient's own words are saved, not the simplified ones
    assert saved[-1]['try_text'] == text


def test_close_is_measured_against_the_nearest_version(client, saved):
    client.get(f'{PAGE}?level=zor')
    assert send(client, 'su alabilir miyi')['message'] == 'Çok yakın. Bir daha dene.'
    assert saved[-1]['result'] == 'close'


def test_saying_the_phrase(client, saved, monkeypatch):
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: 'su verir misiniz')
    client.get(f'{PAGE}?level=zor')
    assert speak(client)['is_right']
    assert saved[-1]['try_text'] == 'su verir misiniz'


def test_after_40_tries_only_typing_is_left(client, monkeypatch):
    monkeypatch.setattr(phrases, 'tries_today', lambda exercise: 40)
    html = client.get(f'{PAGE}?level=zor').get_data(as_text=True)
    assert 'speak-button' not in html and 'id="typed"' in html


def test_hints_give_the_first_word_then_the_phrase(client, saved):
    client.get(f'{PAGE}?level=zor')
    first = client.post(f'{PAGE}hint?number=1').get_json()
    assert (first['name'], first['text'], first['next']['name']) == ('İlk kelime', 'Su...', 'Tamamı')
    second = client.post(f'{PAGE}hint?number=2').get_json()
    assert (second['text'], second['next']) == (PHRASE, None)
    send(client, PHRASE)
    assert (saved[-1]['result'], saved[-1]['hints']) == ('right', 2)


def test_a_one_word_phrase_starts_at_the_first_syllable(client, monkeypatch):
    monkeypatch.setattr(phrases, 'pick_next', lambda *args, **kwargs: 'Günaydın.')
    client.get(f'{PAGE}?level=zor')
    hints = [client.post(f'{PAGE}hint?number={number}').get_json()['text'] for number in (1, 2)]
    assert hints == ['Gü...', 'Günaydın']


# Around it

def test_it_works_when_the_history_cannot_be_loaded(client, monkeypatch):
    monkeypatch.setattr(phrases, 'pick_next', item_picker.pick_next)
    monkeypatch.setattr(item_picker, 'get_last_answers', lambda token, exercise: None)
    assert client.get(PAGE).status_code == 200


def test_in_the_daily_session(client, plans):
    client.post('/bugun/degistir/3', data={'exercise': 'phrases'})
    client.get(client.get('/bugun?egzersiz=phrases').location)
    tap(client, PHRASE)
    step = plans['u1']['daily_session']['steps'][2]
    assert (step['exercise'], step['done'], step['good']) == ('phrases', 1, 1)


def test_the_login_cookie_stays_small(client, monkeypatch):
    """Browsers drop a cookie over 4 KB, and with it the login"""
    sizes = []
    for phrase in PHRASES:
        for level in ('orta', 'zor'):
            monkeypatch.setattr(phrases, 'pick_next', lambda *args, **kwargs: phrase)
            response = client.get(f'{PAGE}?level={level}')
            sizes += [len(cookie) for cookie in response.headers.getlist('Set-Cookie')
                      if cookie.startswith('session=')]
    assert max(sizes) < 1200

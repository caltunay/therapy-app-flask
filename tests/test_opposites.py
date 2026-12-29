import io

import pytest

from app import app
from therapy.content.opposite_pairs import _PAIRS, PAIRS
from therapy.exercises import opposites, shared_routes, word_pronunciation
from therapy.practice import answers, item_picker, voice
from therapy.shared.consent import CONSENT_VERSION
from therapy.shared.text_utils import normalize

PAGE = '/opposites/'
GENC = PAIRS['yaşlı']


@pytest.fixture
def saved(monkeypatch):
    """The answers that would be written to Supabase, one state per save"""
    rows = []
    monkeypatch.setattr(answers, '_save', lambda exercise, item: rows.append(
        {key: item[key] for key in ('expected', 'try_text', 'result', 'score', 'tries', 'hints', 'level')}))
    return rows


@pytest.fixture
def client(monkeypatch, saved):
    monkeypatch.setattr(opposites, 'pick_next', lambda *args, **kwargs: 'yaşlı')
    monkeypatch.setattr(opposites, 'read_aloud', lambda text: text)
    monkeypatch.setattr(shared_routes, 'read_aloud', lambda text: text)
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 0)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(user_id='u1', access_token='token-1', consent_version=CONSENT_VERSION)
    return client


def choices(client):
    with client.session_transaction() as session:
        return session['item_opposites']['data']['choices']


def tap(client, word):
    return client.post(f'{PAGE}answer', json={'text': str(choices(client).index(word))}).get_json()


def write(client, text):
    return client.post(f'{PAGE}answer', json={'text': text}).get_json()


# The pairs

def test_there_are_about_60_pairs_and_no_word_is_used_twice():
    assert 60 <= len(_PAIRS) <= 80
    assert len(PAIRS) == len(_PAIRS) == len({pair.word for pair in _PAIRS})


@pytest.mark.parametrize('pair', _PAIRS, ids=lambda pair: pair.word)
def test_no_wrong_choice_is_also_right(pair):
    right = {pair.opposite, *pair.accepted}
    wrong = [pair.unrelated, *pair.related]
    assert len(pair.related) == 3
    assert len({pair.word, *right, *wrong}) == 1 + len(right) + len(wrong)
    # A pair the other way round would make its word right too
    assert not {other.word for other in _PAIRS if pair.word in (other.opposite, *other.accepted)} & set(wrong)


@pytest.mark.parametrize('pair', _PAIRS, ids=lambda pair: pair.word)
def test_the_words_are_clean(pair):
    for word in [pair.word, pair.opposite, *pair.accepted, pair.unrelated, *pair.related]:
        assert word == normalize(word)


# Tapping

@pytest.mark.parametrize('level, words', [
    ('kolay', ['yaşlı', GENC.unrelated]), ('orta', ['yaşlı', *GENC.related])])
def test_tap_levels(client, level, words):
    html = client.get(f'{PAGE}?level={level}').get_data(as_text=True)
    assert 'genç' in html
    assert sorted(choices(client)) == sorted(words)
    assert html.count('data-place=') == len(words)


def test_the_first_level_is_the_easiest(client):
    client.get(PAGE)
    assert len(choices(client)) == 2


def test_right_on_the_second_tap(client, saved):
    client.get(f'{PAGE}?level=orta')
    assert not tap(client, GENC.related[0])['is_over']
    assert tap(client, 'yaşlı')['is_right']
    assert (saved[-1]['result'], saved[-1]['tries']) == ('right', 2)


def test_after_two_wrong_taps_the_app_shows_the_answer(client, saved):
    client.get(f'{PAGE}?level=orta')
    tap(client, GENC.related[0])
    reply = tap(client, GENC.related[1])
    assert (reply['is_over'], reply['is_right'], reply['message']) == (True, False, 'Doğrusu bu: yaşlı')
    assert choices(client)[reply['right_place']] == 'yaşlı'
    assert saved[-1]['result'] == 'wrong'


# Saying or typing

def test_the_hardest_level_shows_no_answer(client):
    html = client.get(f'{PAGE}?level=zor').get_data(as_text=True)
    assert 'genç' in html and 'yaşlı' not in html
    assert 'data-place=' not in html
    assert 'speak-button' in html


@pytest.mark.parametrize('text', ['yaşlı', 'Yaşlı.', 'ihtiyar'])
def test_every_accepted_word_is_right(client, saved, text):
    client.get(f'{PAGE}?level=zor')
    assert write(client, text) == {'is_right': True, 'message': 'Doğru!', 'answer': 'yaşlı'}
    assert (saved[-1]['result'], saved[-1]['level']) == ('right', 'zor')


def test_a_related_word_is_not_right(client):
    client.get(f'{PAGE}?level=zor')
    reply = write(client, 'çocuk')
    assert reply == {'is_right': False, 'message': 'Henüz değil. Bir daha dene.'}


def test_repeating_the_word_on_screen_is_not_close(client, saved, monkeypatch):
    monkeypatch.setattr(opposites, 'pick_next', lambda *args, **kwargs: 'inmek')
    client.get(f'{PAGE}?level=zor')
    assert write(client, 'binmek')['message'] == 'Henüz değil. Bir daha dene.'
    assert (saved[-1]['result'], saved[-1]['score']) == ('wrong', 0)
    assert write(client, 'inme')['message'] == 'Çok yakın. Bir daha dene.'


def test_the_answer_can_be_spoken(client, saved, monkeypatch):
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: 'İhtiyar')
    client.get(f'{PAGE}?level=zor')
    reply = client.post(f'{PAGE}answer', data={'audio': (io.BytesIO(b'x'), 'ses')}).get_json()
    assert reply['is_right']
    assert (saved[-1]['expected'], saved[-1]['try_text']) == ('yaşlı', 'İhtiyar')


def test_hints_give_the_first_syllable_and_then_the_word(client, saved):
    client.get(f'{PAGE}?level=zor')
    first = client.post(f'{PAGE}hint?number=1').get_json()
    assert (first['text'], first['next']['kind']) == ('yaş...', 'word')
    second = client.post(f'{PAGE}hint?number=2').get_json()
    assert (second['text'], second['next']) == ('yaşlı', None)
    write(client, 'yaşlı')
    assert (saved[-1]['result'], saved[-1]['hints']) == ('right', 2)


# Sound

@pytest.mark.parametrize('level', ['kolay', 'zor'])
def test_the_answer_is_only_read_aloud_at_the_end(client, level):
    client.get(f'{PAGE}?level={level}')
    assert client.get(f'{PAGE}listen-word').get_data(as_text=True) == 'genç'
    assert client.get(f'{PAGE}listen').status_code == 404
    tap(client, 'yaşlı') if level == 'kolay' else write(client, 'yaşlı')
    assert client.get(f'{PAGE}listen').get_data(as_text=True) == 'yaşlı'


def test_nothing_works_without_an_open_item(client):
    assert client.post(f'{PAGE}answer', json={'text': '0'}).status_code == 400
    assert client.get(f'{PAGE}listen-word').status_code == 404
    assert client.get(f'{PAGE}listen').status_code == 404


def test_it_opens_without_the_patients_answers(client, monkeypatch):
    monkeypatch.setattr(opposites, 'pick_next', item_picker.pick_next)
    monkeypatch.setattr(item_picker, 'get_last_answers', lambda token, exercise: None)
    assert client.get(PAGE).status_code == 200

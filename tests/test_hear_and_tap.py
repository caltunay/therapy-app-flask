import re

import pytest

from app import app
from therapy.exercises import hear_and_tap, shared_routes
from therapy.practice import answers
from therapy.services import data_services
from therapy.shared.consent import CONSENT_VERSION

PAGE = '/hear-and-tap/'
WORDS = ['kedi', 'masa', 'araba', 'elma']


@pytest.fixture
def saved(monkeypatch):
    """The answers that would be written to Supabase, one state per save"""
    rows = []
    monkeypatch.setattr(answers, '_save', lambda exercise, item: rows.append(
        {key: item[key] for key in ('expected', 'try_text', 'result', 'tries', 'hints', 'level')}))
    return rows


@pytest.fixture
def asked(monkeypatch):
    """What the page asked the database for"""
    calls = []

    def pick(token, count, is_same_kind, **kwargs):
        calls.append((count, is_same_kind))
        return {'word': 'kedi', 'choices': [{'word': word, 's3_key': f'{word}.jpeg'} for word in WORDS[:count]]}

    monkeypatch.setattr(hear_and_tap, 'get_picture_choices', pick)
    return calls


@pytest.fixture
def client(monkeypatch, saved, asked):
    monkeypatch.setattr(hear_and_tap, 'get_image_url', lambda key: f'https://example.com/{key}')
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(user_id='u1', access_token='token-1', consent_version=CONSENT_VERSION)
    return client


def tap(client, word):
    with client.session_transaction() as session:
        place = session['item_hear_and_tap']['data']['choices'].index(word)
    return client.post(f'{PAGE}answer', json={'text': str(place)}).get_json()


@pytest.mark.parametrize('level, count, is_same_kind', [
    ('kolay', 2, False), ('orta', 4, False), ('zor', 4, True)])
def test_levels(client, asked, level, count, is_same_kind):
    html = client.get(f'{PAGE}?level={level}').get_data(as_text=True)
    assert asked == [(count, is_same_kind)]
    assert html.count('data-place=') == count


def test_the_first_level_is_the_easiest(client, asked):
    client.get(PAGE)
    assert asked == [(2, False)]


def test_the_right_picture_is_not_always_in_the_same_place(client):
    places = set()
    for _ in range(40):
        client.get(PAGE)
        with client.session_transaction() as session:
            places.add(session['item_hear_and_tap']['data']['choices'].index('kedi'))
    assert places == {0, 1}


def test_right_on_the_first_tap(client, saved):
    client.get(f'{PAGE}?level=orta')
    reply = tap(client, 'kedi')
    assert (reply['is_over'], reply['is_right'], reply['message']) == (True, True, 'Doğru! kedi')
    assert saved == [{'expected': 'kedi', 'try_text': 'kedi', 'result': 'right', 'tries': 1, 'hints': 0,
                      'level': 'orta'}]


def test_right_on_the_second_tap(client, saved):
    client.get(f'{PAGE}?level=orta')
    reply = tap(client, 'masa')
    assert reply == {'is_over': False, 'message': 'Henüz değil. Bir daha dene.'}
    assert tap(client, 'kedi')['is_right']
    assert (saved[-1]['result'], saved[-1]['tries'], saved[-1]['try_text']) == ('right', 2, 'masa, kedi')


def test_after_two_wrong_taps_the_app_shows_the_right_picture(client, saved):
    client.get(f'{PAGE}?level=orta')
    tap(client, 'masa')
    reply = tap(client, 'elma')
    with client.session_transaction() as session:
        assert session['item_hear_and_tap']['data']['choices'][reply['right_place']] == 'kedi'
    assert (reply['is_over'], reply['is_right'], reply['message']) == (True, False, 'Doğrusu bu: kedi')
    assert (saved[-1]['result'], saved[-1]['tries']) == ('wrong', 2)
    # Tapping the picture that lights up does not turn it into a right answer
    assert not tap(client, 'kedi')['is_right']
    assert len(saved) == 2


def test_the_same_wrong_picture_counts_once(client, saved):
    client.get(f'{PAGE}?level=orta')
    tap(client, 'masa')
    assert not tap(client, 'masa')['is_over']
    assert len(saved) == 1


def test_replaying_the_word_is_not_a_hint(client, saved, monkeypatch):
    monkeypatch.setattr(shared_routes, 'read_aloud', lambda text: text)
    client.get(PAGE)
    for _ in range(3):
        assert client.get(f'{PAGE}listen').get_data(as_text=True) == 'kedi'
    tap(client, 'kedi')
    assert (saved[-1]['hints'], saved[-1]['tries'], len(saved)) == (0, 1, 1)


@pytest.mark.parametrize('place', ['', '2', '-1', 'x', '²'])
def test_a_place_without_a_picture_is_refused(client, saved, place):
    client.get(PAGE)
    assert client.post(f'{PAGE}answer', json={'text': place}).status_code == 400
    assert not saved


def test_the_visible_page_does_not_name_the_pictures(client):
    html = client.get(PAGE).get_data(as_text=True)
    assert re.findall(r'alt="(.*?)"', html) == ['Resim 1', 'Resim 2']


@pytest.mark.parametrize('taps, done, good', [
    (['kedi'], 1, 1), (['masa', 'kedi'], 1, 0), (['masa', 'elma'], 1, 0), (['masa'], 0, 0)])
def test_in_the_daily_session(client, plans, taps, done, good):
    client.post('/bugun/degistir/1', data={'exercise': 'hear_and_tap'})
    client.get(client.get('/bugun').location + '&level=orta')
    for word in taps:
        tap(client, word)
    step = plans['u1']['daily_session']['steps'][0]
    assert (step['done'], step['good']) == (done, good)


def test_without_pictures_the_exercise_is_closed(client, monkeypatch):
    monkeypatch.setattr(hear_and_tap, 'get_picture_choices', lambda *args, **kwargs: None)
    assert client.get(PAGE).status_code == 503


def test_the_word_is_picked_as_the_patient(monkeypatch):
    calls = []
    monkeypatch.setattr(data_services, 'call_random_picker',
                        lambda function, token, **params: calls.append((function, token, params)))
    data_services.get_picture_choices('token-1', 4, True, wants_missed=True, current_word='kedi')
    assert calls == [('next_picture_choices', 'token-1', {
        'choice_count': 4, 'is_same_kind': True, 'wants_missed': True, 'current_word': 'kedi'})]

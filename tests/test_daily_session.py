import random
import re
import uuid
from types import SimpleNamespace

import pytest
from flask import url_for

from app import app
from therapy.exercises import bosluk, image_memory, reverse_dictionary, word_guessing, word_pronunciation
from therapy.exercises.bosluk import pick_word
from therapy.practice import answers, daily_session, item_picker, practice_plan, voice
from therapy.practice.daily_session import DEFAULTS, RUNS
from therapy.services import data_services, family_photo_store, supabase_rest
from therapy.shared.consent import CONSENT_VERSION

read_real_plan = practice_plan._read_plan


@pytest.fixture
def day(monkeypatch):
    """The date in Turkey. Change day['now'] to move on."""
    day = {'now': '2026-12-29'}
    monkeypatch.setattr(daily_session, 'today', lambda: day['now'])
    return day


@pytest.fixture
def client(monkeypatch, day):
    monkeypatch.setattr(answers, '_save', lambda exercise, item: None)
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: 'masa')
    pictures = iter([{'s3_key': f'key{i}', 'tr_word': f'w{i}'} for i in range(1000)])
    monkeypatch.setattr(image_memory, 'get_random_entry', lambda: next(pictures))
    for module in (word_guessing, data_services):
        monkeypatch.setattr(module, 'get_word', lambda *args, **kwargs: {
            's3_key': 'k', 'tr_word': 'masa', 'meaning_hint': 'Üstünde yemek yenir.', 'first_syllable': 'ma'})
    for module in (bosluk, data_services):
        monkeypatch.setattr(module, 'get_sentence', lambda *args, **kwargs: {'sentence': 'Masa.'})
    monkeypatch.setattr(bosluk, 'get_random_sentence', lambda level: {'sentence': 'Masa.'})
    monkeypatch.setattr(reverse_dictionary, 'get_clue_word',
                        lambda *args, **kwargs: {'word': 'masa', 'clue': 'Üstünde yemek yenir.', 'accepted': []})
    monkeypatch.setattr(item_picker, 'get_last_answers', lambda token, exercise: [])
    for module in (word_guessing, image_memory):
        monkeypatch.setattr(module, 'get_image_url', lambda key: f'https://example.com/{key}')
    # As long as names get
    people = [{'id': str(uuid.uuid4()), 'name': f'{number:x}' * 30, 'relation': 'Arkadaşım'} for number in range(4)]
    monkeypatch.setattr(family_photo_store, '_read_photos', lambda: people)
    monkeypatch.setattr(family_photo_store, 'get_image_url', lambda key: f'https://example.com/{key}')
    client = app.test_client()
    log_in(client)
    return client


def log_in(client):
    with client.session_transaction() as session:
        session.update(user_id='u1', access_token='token-1', consent_version=CONSENT_VERSION)


def home(client):
    return client.get('/').get_data(as_text=True)


def names(html):
    return re.findall(r'aria-label="(.*?): değiştir"', html)


def next_page(client):
    """The address the big button leads to"""
    return client.get('/bugun').location


def steps(plans):
    return plans['u1']['daily_session']['steps']


def pick(client, *exercises):
    """Put exercises in the steps, from step 1 on"""
    for number, exercise in enumerate(exercises, 1):
        assert client.post(f'/bugun/degistir/{number}', data={'exercise': exercise}).status_code == 302


def do_item(client, page, how='good'):
    """Open the item at this address and answer it. Returns the address of the next one."""
    response = client.get(page)
    assert response.status_code == 200, page
    html = response.get_data(as_text=True)
    path = page.split('?')[0]
    if how == 'hint':
        assert client.post(f'{path}hint?number=1').status_code == 200
    if how == 'second try':
        client.post(f'{path}answer', json={'text': 'x'})
    if how != 'skip':
        assert client.post(f'{path}answer', json={'text': 'masa'}).get_json()['is_right']
    return re.search(r'href="([^"]*)">Geç</a>', html).group(1).replace('&amp;', '&')


def do_step(client, good, item_count=8):
    """Do the next step with this many good items and skip the rest. Returns its end screen."""
    page = next_page(client)
    for number in range(item_count):
        page = do_item(client, page, 'good' if number < good else 'skip')
    return client.get(page).get_data(as_text=True)


def do_round(client, page, wrong_first=False):
    """Play one round of the number memory game"""
    client.get(page)
    client.get(page.replace('/memory/', '/memory/play'))
    with client.session_transaction() as session:
        numbers = session['original_numbers']
    if wrong_first:
        client.post('/memory/check', data={'key': next(n for n in range(101) if n not in numbers)})
    for number in numbers:
        client.post('/memory/check', data={'key': number})


def test_the_default_is_word_finding_listening_and_one_that_changes(client, day):
    seen = []
    for number in range(9):
        day['now'] = f'2026-12-{10 + number}'
        client.get('/bugun')
        seen.append(names(home(client)))
    assert [names[0] for names in seen] == ['Kelime Çalışması', 'Ters Sözlük'] * 4 + ['Kelime Çalışması']
    assert [names[1] for names in seen] == ['Resmi Bul', 'Dinleme Egzersizi'] * 4 + ['Resmi Bul']
    assert [names[2] for names in seen] == [
        'Boşluk Doldurma', 'Telaffuz Çalışması', 'Günlük Sözler', 'Hafıza Çalışması',
        'Boşluk Doldurma', 'Telaffuz Çalışması', 'Günlük Sözler', 'Resim Hafızası',
        'Zıt Kelimeler']


def test_a_day_off_does_not_skip_an_exercise(client, day):
    client.get('/bugun')
    day['now'] = '2027-01-09'
    assert names(home(client))[2] == 'Telaffuz Çalışması'


def test_looking_at_today_saves_nothing(client, plans):
    assert '3 egzersiz kaldı' in home(client)
    assert not plans


def test_a_whole_session(client, plans):
    pick(client, 'word_guessing', 'pronunciation_game', 'reverse_dictionary')
    assert 'Bugüne başla' in home(client)
    assert 'Sırada: <b>Dinleme Egzersizi</b>' in do_step(client, 8)
    html = home(client)
    assert '2 egzersiz kaldı' in html and '✓ Bitti' in html and 'Devam et' in html
    do_step(client, 8)
    assert 'Bugünkü çalışman bitti' in do_step(client, 8)
    html = home(client)
    assert 'Bugün bitti' in html and html.count('✓ Bitti') == 3
    assert next_page(client) == '/'

    assert client.post('/bugun/bir-daha').location == '/bugun'
    assert [step['done'] for step in steps(plans)] == [0, 0, 0]
    assert next_page(client) == '/word-guessing/?bugun=1&item=1'


def test_repeating_needs_a_finished_session(client, plans):
    do_item(client, next_page(client))
    client.post('/bugun/bir-daha')
    assert steps(plans)[0]['done'] == 1


def test_cik_goes_back_to_today(client):
    assert '<a href="/">Çık</a>' in client.get(next_page(client)).get_data(as_text=True)


@pytest.mark.parametrize('good, before, after', [
    (8, 'kolay', 'zor'), (7, 'kolay', 'zor'), (6, 'kolay', None), (0, 'kolay', None),
    (8, 'zor', 'zor'), (4, 'zor', 'zor'), (3, 'zor', 'kolay')])
def test_the_level_moves_after_a_step(client, plans, good, before, after):
    pick(client, 'reverse_dictionary')
    if before != 'kolay':
        client.get(f'/reverse-dictionary/?level={before}')
    do_step(client, good)
    assert plans['u1']['levels'].get('reverse_dictionary') == after


@pytest.mark.parametrize('how, good', [('good', 1), ('hint', 0), ('second try', 0), ('skip', 0)])
def test_good_is_right_on_the_first_try_without_hints(client, plans, how, good):
    page = do_item(client, next_page(client), how)
    client.get(page)
    assert (steps(plans)[0]['done'], steps(plans)[0]['good']) == (1, good)


@pytest.mark.parametrize('wrong_rounds, before, after', [
    (0, 'Kolay', 'Orta'), (1, 'Orta', 'Orta'), (3, 'Orta', 'Kolay'), (3, 'Kolay', 'Kolay'), (0, 'Zor', 'Cok Zor')])
def test_a_memory_game_is_three_rounds(client, plans, wrong_rounds, before, after):
    pick(client, 'memory')
    client.get(f'/memory/?level={before}')
    for number in range(1, 4):
        assert next_page(client) == f'/memory/?bugun=1&round={number}'
        do_round(client, next_page(client), wrong_first=number <= wrong_rounds)
    assert daily_session.is_finished(steps(plans)[0])
    assert plans['u1']['levels'].get('memory', 'Kolay') == after


def test_outside_the_session_the_level_and_the_session_stay(client, plans):
    client.get('/bugun')
    page = '/pronunciation-game/'
    for _ in range(8):
        page = do_item(client, page)
    client.get(page)
    assert plans['u1']['levels'] == {}
    assert [step['done'] for step in steps(plans)] == [0, 0, 0]


def test_ayar_keeps_the_place_and_the_level(client, plans):
    pick(client, 'reverse_dictionary')
    page = do_item(client, next_page(client))
    html = client.get(page).get_data(as_text=True)
    harder = re.search(r'href="([^"]*level=zor[^"]*)"', html).group(1).replace('&amp;', '&')
    page = do_item(client, harder)
    assert steps(plans)[0]['done'] == 2
    while client.get(page).status_code == 200 and steps(plans)[0]['done'] < 8:
        page = do_item(client, page, 'skip')
    # A step with two levels in it does not move the level
    assert daily_session.is_finished(steps(plans)[0])
    assert plans['u1']['levels']['reverse_dictionary'] == 'zor'


def test_stopping_early_goes_on_the_same_day_on_any_device(client, plans, day):
    page = next_page(client)
    for _ in range(3):
        page = do_item(client, page)
    other_device = app.test_client()
    log_in(other_device)
    assert '3 / 8' in home(other_device)
    assert next_page(other_device) == '/word-guessing/?bugun=1&item=4'

    day['now'] = '2026-12-30'
    assert 'Bugüne başla' in home(client)
    # The page left open yesterday leads to today's session
    assert client.get(page).location == '/bugun?egzersiz=word_guessing'
    assert next_page(client) == '/reverse-dictionary/?bugun=1&item=1'


@pytest.mark.parametrize('item', [1, 4, 9])
def test_an_old_or_made_up_address_leads_to_the_right_item(client, item):
    do_item(client, next_page(client))
    assert client.get(f'/word-guessing/?bugun=1&item={item}').location == '/bugun?egzersiz=word_guessing'


def opens(client, exercise):
    """Where a tap on this exercise on the Bugün tab leads"""
    assert f'href="/bugun?egzersiz={exercise}"' in home(client)
    return client.get(f'/bugun?egzersiz={exercise}').location


def test_any_exercise_can_be_picked_and_each_keeps_its_place(client, plans):
    pick(client, 'word_guessing', 'pronunciation_game', 'reverse_dictionary')
    page = opens(client, 'reverse_dictionary')
    assert page == '/reverse-dictionary/?bugun=1&item=1'
    do_item(client, do_item(client, page))
    # The big button goes on with the exercise opened last
    assert next_page(client) == '/reverse-dictionary/?bugun=1&item=3'
    do_item(client, opens(client, 'word_guessing'))
    assert opens(client, 'reverse_dictionary') == '/reverse-dictionary/?bugun=1&item=3'
    assert opens(client, 'word_guessing') == '/word-guessing/?bugun=1&item=2'
    assert opens(client, 'pronunciation_game') == '/pronunciation-game/?bugun=1&item=1'
    assert [step['done'] for step in steps(plans)] == [1, 0, 2]


def test_after_a_picked_exercise_the_first_one_left_is_next(client):
    pick(client, 'word_guessing', 'pronunciation_game', 'reverse_dictionary')
    opens(client, 'reverse_dictionary')
    assert 'Sırada: <b>Kelime Çalışması</b>' in do_step(client, 8)
    # Finished, so it no longer opens
    assert 'egzersiz=reverse_dictionary' not in home(client)
    assert client.get('/bugun?egzersiz=reverse_dictionary').location == '/word-guessing/?bugun=1&item=1'
    assert client.get('/bugun?egzersiz=x').location == '/word-guessing/?bugun=1&item=1'


def test_a_session_saved_before_exercises_could_be_picked_goes_on(client, plans):
    do_item(client, next_page(client))
    del plans['u1']['daily_session']['opened']
    assert '1 / 8' in home(client)
    assert next_page(client) == '/word-guessing/?bugun=1&item=2'


def test_a_swap_counts_today_and_stays(client, plans, day):
    do_item(client, next_page(client))
    pick(client, 'memory')
    chosen = names(home(client))[0]
    assert chosen == 'Hafıza Çalışması'
    assert steps(plans)[0]['done'] == 0
    for date in ('2026-12-30', '2026-12-31', '2027-01-01'):
        day['now'] = date
        client.get('/bugun')
        shown = names(home(client))
        assert shown[0] == chosen and len(set(shown)) == 3


def test_the_app_can_choose_again(client, plans):
    pick(client, 'memory')
    assert 'Uygulama seçsin' in client.get('/bugun/degistir/1').get_data(as_text=True)
    pick(client, '')
    assert plans['u1']['picks'] == [None, None, None]
    assert names(home(client))[0] == 'Kelime Çalışması'
    assert 'Uygulama seçsin' not in client.get('/bugun/degistir/1').get_data(as_text=True)


def test_choosing_the_same_exercise_keeps_the_place(client, plans):
    do_item(client, next_page(client))
    pick(client, 'word_guessing')
    assert steps(plans)[0]['done'] == 1


def test_what_can_be_picked(client):
    html = client.get('/bugun/degistir/2').get_data(as_text=True)
    assert re.findall(r'name="exercise" value="(\w+)"', html) == list(RUNS)
    assert html.count('Önerilen') == 4 and html.count('Şu anki') == 1
    for exercise in ('breathing', 'x'):
        assert client.post('/bugun/degistir/1', data={'exercise': exercise}).status_code == 400
    assert client.get('/bugun/degistir/4').status_code == 404


def test_an_exercise_in_another_step_trades_places(client, plans):
    do_item(client, next_page(client))
    pick(client, 'bosluk')
    assert [step['exercise'] for step in steps(plans)] == ['bosluk', 'hear_and_tap', 'word_guessing']
    assert steps(plans)[2]['done'] == 1
    assert plans['u1']['picks'] == ['bosluk', None, None]
    client.post('/bugun/degistir/3', data={'exercise': 'bosluk'})
    assert plans['u1']['picks'] == ['word_guessing', None, 'bosluk']


def test_tapping_the_current_level_changes_nothing(client, plans):
    pick(client, 'reverse_dictionary')
    page = do_item(client, next_page(client))
    page = do_item(client, page + '&level=kolay')
    for _ in range(6):
        page = do_item(client, page)
    assert plans['u1']['levels'] == {'reverse_dictionary': 'zor'}


@pytest.mark.parametrize('slip', ['answer', 'hint'])
def test_opening_an_item_again_does_not_wipe_out_a_miss(client, plans, slip):
    page = next_page(client)
    client.get(page)
    if slip == 'hint':
        client.post('/word-guessing/hint?number=1')
    else:
        client.post('/word-guessing/answer', json={'text': 'x'})
    do_item(client, do_item(client, next_page(client)))
    assert (steps(plans)[0]['done'], steps(plans)[0]['good']) == (2, 1)


def strong_steps(client, count, good=8):
    for _ in range(count):
        do_step(client, good)
        finish_others(client)
        client.post('/bugun/bir-daha')


def finish_others(client):
    while next_page(client) != '/':
        page = next_page(client)
        for _ in range(8):
            page = do_item(client, page, 'skip')
        client.get(page)


def test_three_strong_steps_at_the_top_suggest_a_swap(client, plans):
    pick(client, 'word_guessing', 'pronunciation_game', 'reverse_dictionary')
    strong_steps(client, 2)
    assert 'artık sana kolay' not in home(client)
    strong_steps(client, 1)
    assert '<b>Kelime Çalışması</b> artık sana kolay' in home(client)
    client.post('/bugun/kalsin', data={'exercise': 'word_guessing'})
    assert 'artık sana kolay' not in home(client)
    # A weaker session breaks the row
    strong_steps(client, 2)
    strong_steps(client, 1, good=6)
    strong_steps(client, 2)
    assert 'artık sana kolay' not in home(client)
    strong_steps(client, 1)
    assert 'artık sana kolay' in home(client)
    pick(client, 'memory')
    assert 'artık sana kolay' not in home(client)


def test_strong_steps_below_the_top_level_do_not_count(client, plans):
    pick(client, 'reverse_dictionary')
    do_step(client, 8)
    assert plans['u1']['strong_steps'] == {}


def test_closed_telaffuz_does_not_block_the_session(client, plans, monkeypatch):
    pick(client, 'word_pronunciation')
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 40)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 40)
    html = client.get(next_page(client)).get_data(as_text=True)
    assert 'Bugünlük bu kadar' in html and 'href="/bugun">Devam et' in html
    assert next_page(client) == '/hear-and-tap/?bugun=1&item=1'
    assert plans['u1']['levels'] == {} and plans['u1']['strong_steps'] == {}


def test_half_of_the_items_may_be_missed_ones(client, monkeypatch):
    asked = []
    monkeypatch.setattr(word_guessing, 'get_word', lambda *args, wants_missed, **kwargs:
                        asked.append(wants_missed) or {'s3_key': 'k', 'tr_word': 'masa',
                                                       'meaning_hint': 'x', 'first_syllable': 'ma'})
    do_step(client, 0)
    assert asked == [False, True] * 4


def test_a_missed_sentence_hides_the_same_word():
    assert {pick_word('Ali okula erken gitti.', 'okula')[0] for _ in range(30)} == {'okula'}
    assert pick_word('Ali okula erken gitti.', 'yok')


def test_without_the_plan_exercises_still_work(client, monkeypatch):
    monkeypatch.setattr(practice_plan, '_read_plan', lambda: None)
    assert 'şu an açılamadı' in home(client)
    assert 'şu an açılamadı' in client.get('/bugun').get_data(as_text=True)
    assert client.get('/word-guessing/?bugun=1&item=1').status_code == 503
    assert client.get('/bugun/degistir/1').location == '/'
    client.get('/bosluk/?level=zor')
    assert 'level=zor" aria-current="true"' in client.get('/bosluk/?item=2').get_data(as_text=True)


def test_an_unsaved_session_does_not_send_the_patient_in_circles(client, monkeypatch):
    monkeypatch.setattr(daily_session, 'save_plan', lambda plan: False)
    assert client.get('/bugun').status_code == 200


def test_the_plan_is_read_and_written_as_the_patient(monkeypatch):
    calls = []

    def reply(url, headers, timeout, **sent):
        assert headers['Authorization'] == 'Bearer token-1'
        calls.append((url, sent))
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: [])

    monkeypatch.setattr(supabase_rest.http, 'get', reply)
    monkeypatch.setattr(supabase_rest.http, 'post', reply)
    with app.test_request_context():
        from flask import session
        session.update(user_id='u1', access_token='token-1')
        plan = read_real_plan()
        assert plan['daily_session'] is None
        assert practice_plan.save_plan(plan)
    assert calls[0][1]['params']['user_id'] == 'eq.u1'
    assert calls[1][0].endswith('/practice_plans?on_conflict=user_id')
    assert calls[1][1]['json'] == {**plan, 'user_id': 'u1'}


def test_the_login_cookie_stays_small(client, monkeypatch):
    """Browsers drop a cookie over 4 KB. The worst case: every exercise left open, at its longest."""
    random_text = random.Random(1)

    def text(length, letters='abcdefghijklmnopqrstuvwxyz0123456789'):
        return ''.join(random_text.choices(letters, k=length))

    # As long as real Supabase tokens
    with client.session_transaction() as session:
        session.update(user_id=str(uuid.uuid4()), access_token=text(900), refresh_token=text(12),
                       user_email='someone@example.com')
    monkeypatch.setattr(image_memory, 'get_random_entry',
                        lambda: {'s3_key': f'images/{text(20)}.png', 'tr_word': text(10)})
    for run in RUNS.values():
        with app.test_request_context():
            page = url_for(f'{run.blueprint}.index')
        client.get(page)
    for game in ('memory', 'image_memory'):
        client.get(f'/{game}/?level=Cok Zor')
        client.get(f'/{game}/play')
    assert len(client.get_cookie('session').value) < 3900


def test_every_default_exists():
    # The app never picks the family exercises itself, because they need the patient's own photos
    assert {exercise for row in DEFAULTS for exercise in row} == set(RUNS) - {'family_naming', 'family_tap'}

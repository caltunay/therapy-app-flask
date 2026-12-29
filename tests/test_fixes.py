import html
import io
import re

import pytest

from app import app
from therapy.exercises import bosluk, word_pronunciation
from therapy.practice import answers, voice
from therapy.services import data_services, supabase_rest
from therapy.services.auth_service import auth_service
from therapy.shared.consent import CONSENT_VERSION
from therapy.shared.text_utils import turkish_lower


@pytest.fixture
def client():
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 'u1'
        session['access_token'] = 'token-1'
        session['consent_version'] = CONSENT_VERSION
    return client


def test_turkish_lower():
    assert turkish_lower('ISPANAK') == 'ıspanak'
    assert turkish_lower('İNEK') == 'inek'


def test_failed_recording_is_not_scored(client, monkeypatch):
    saved = []
    monkeypatch.setattr(answers, '_save', lambda *args: saved.append(args))
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'get_word_or_sentence', lambda *args, **kwargs: 'elma')
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: None)
    client.get('/word-pronunciation/')
    response = client.post('/word-pronunciation/answer', data={'audio': (io.BytesIO(b'x'), 'a.webm')})
    assert response.get_json() == {'is_right': False, 'message': 'Seni duyamadım. Bir daha dene.'}
    assert not saved


@pytest.mark.parametrize('level', ['kolay', 'zor'])
def test_blank_hides_the_answer_and_keeps_punctuation(client, monkeypatch, level):
    sentence = 'Ali, "İnek" süt verir.'
    monkeypatch.setattr(bosluk, 'get_random_sentence', lambda d: {'sentence': sentence})
    monkeypatch.setattr(bosluk, 'get_sentence', lambda *args, **kwargs: {'sentence': sentence})
    for _ in range(40):
        page = html.unescape(client.get(f'/bosluk/?level={level}').get_data(as_text=True))
        before, after = re.search(r'id="sentence">(.*?)<span class="gap".*?</span>(.*?)</p>', page).groups()
        with client.session_transaction() as session:
            hidden = session['bosluk_right_choice']
            answer = session['item_bosluk']['expected']
        assert turkish_lower(before) + hidden + turkish_lower(after) == turkish_lower(sentence)
        assert hidden in answer and (level == 'kolay' or hidden == answer)
        assert f'<button type="button">{hidden}</button>' in page


@pytest.mark.parametrize('difficulty, degrees', [('kolay', [1, 2]), ('zor', [3, 4]), (None, None)])
def test_difficulty_filters_sentences(monkeypatch, difficulty, degrees):
    bodies = []

    class Response:
        status_code = 200

        def json(self):
            return [{'sentence': 'x', 'ease_degree': 1}]

    monkeypatch.setattr(supabase_rest.http, 'post',
                        lambda url, json, **kwargs: bodies.append(json) or Response())
    assert data_services.get_random_sentence(difficulty)['sentence'] == 'x'
    assert bodies == [{'ease_degrees': degrees} if degrees else {}]


def test_auth_clients_are_not_shared():
    assert auth_service._client() is not auth_service._client()


def test_reset_password_does_not_log_tokens(client, monkeypatch, capsys):
    monkeypatch.setattr(auth_service, 'update_password', lambda *args: {'success': True})
    client.post('/reset-password', data={
        'access_token': 'secret-access', 'refresh_token': 'secret-refresh',
        'new_password': 'abcdef', 'confirm_password': 'abcdef'})
    assert 'secret' not in capsys.readouterr().out

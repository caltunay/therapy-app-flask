import io
import re

import pytest

import bosluk
import data_services
import word_pronunciation
from app import app
from auth_service import auth_service
from consent import CONSENT_VERSION
from text_utils import turkish_lower


@pytest.fixture
def client():
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 'u1'
        session['access_token'] = 'token-1'
        session['consent_version'] = CONSENT_VERSION
        session['current_content'] = 'elma'
    return client


def test_turkish_lower():
    assert turkish_lower('ISPANAK') == 'ıspanak'
    assert turkish_lower('İNEK') == 'inek'


def test_failed_recording_is_not_scored(client, monkeypatch):
    monkeypatch.setattr(word_pronunciation, 'transcribe_audio', lambda audio: None)
    response = client.post('/word-pronunciation/assess-pronunciation',
                           data={'audio': (io.BytesIO(b'x'), 'a.webm')})
    assert response.status_code == 400
    assert 'score' not in response.get_json()


@pytest.mark.parametrize('difficulty', ['kolay', 'zor'])
def test_blank_hides_the_answer_and_keeps_punctuation(client, monkeypatch, difficulty):
    sentence = 'Ali, "İnek" süt verir.'
    monkeypatch.setattr(bosluk, 'get_random_sentence', lambda d: {'sentence': sentence})
    for _ in range(40):
        html = client.get(f'/bosluk/?difficulty={difficulty}').get_data(as_text=True)
        shown = re.search(r'<p class="fs-5 lh-lg">(.*?)</p>', html).group(1).replace('&#34;', '"')
        with client.session_transaction() as session:
            answer = session['item_bosluk']['expected']
        assert len(shown) == len(sentence)
        # Every blanked letter must belong to the answer
        start = turkish_lower(sentence).index(answer)
        blanks = [i for i, char in enumerate(shown) if char == '_']
        assert blanks and all(start <= i < start + len(answer) for i in blanks)
        assert shown.endswith('.')


@pytest.mark.parametrize('difficulty, degrees', [('kolay', [1, 2]), ('zor', [3, 4]), (None, None)])
def test_difficulty_filters_sentences(monkeypatch, difficulty, degrees):
    bodies = []

    class Response:
        status_code = 200

        def json(self):
            return [{'sentence': 'x', 'ease_degree': 1}]

    monkeypatch.setattr(data_services.requests, 'post',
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

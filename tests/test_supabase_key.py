"""The app talks to Supabase with the new publishable key, which is not a token"""
import json
from types import SimpleNamespace

import httpx
import pytest

from therapy.services import data_services, supabase_rest
from therapy.services.auth_service import AuthService

KEY = 'sb_publishable_test'


@pytest.fixture
def sent(monkeypatch):
    """The request the login library sends to Supabase"""
    requests = []

    def send(self, request, **kwargs):
        requests.append(request)
        return httpx.Response(200, json={}, request=request)

    monkeypatch.setattr(httpx.Client, 'send', send)
    return requests


def test_login_library_takes_the_new_key(sent):
    AuthService().reset_password_for_email('a@example.com')
    assert sent[0].headers['apikey'] == KEY


def test_reset_link_carries_the_tokens_the_page_reads(sent):
    """With a code challenge, Supabase would send a code instead of tokens"""
    assert AuthService().reset_password_for_email('a@example.com')['success']
    body = json.loads(sent[0].content)
    assert not body.get('code_challenge')


@pytest.mark.parametrize('token', [None, 'patient-token'])
def test_only_a_patient_token_is_sent_as_a_token(monkeypatch, token):
    calls = []
    monkeypatch.setattr(supabase_rest.http, 'post', lambda url, headers, **kwargs: (
        calls.append(headers) or SimpleNamespace(status_code=200, json=lambda: [])))
    data_services.call_random_picker('next_word', token)
    assert calls[0]['apikey'] == KEY
    assert calls[0].get('Authorization') == (f'Bearer {token}' if token else None)


def test_saved_answers_use_the_new_key(monkeypatch):
    monkeypatch.setattr(supabase_rest, 'session', {'access_token': 'patient-token'})
    assert supabase_rest.patient_headers() == {
        'apikey': KEY, 'Authorization': 'Bearer patient-token'}

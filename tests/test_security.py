from types import SimpleNamespace

import pytest

from app import app
from therapy.services import posthog
from therapy.services.auth_service import auth_service
from therapy.shared.consent import CONSENT_VERSION


@pytest.fixture
def client(monkeypatch):
    user_data = SimpleNamespace(
        user=SimpleNamespace(id='u1', email='a@example.com',
                             user_metadata={'consent_version': CONSENT_VERSION}),
        session=SimpleNamespace(access_token='token-1', refresh_token='refresh-1'))
    monkeypatch.setattr(auth_service, 'sign_in',
                        lambda *args: {'success': True, 'data': user_data})
    monkeypatch.setattr(auth_service, 'sign_out', lambda *args: {'success': True})
    return app.test_client()


def log_in(client, url='/login', **kwargs):
    return client.post(url, data={'email': 'a@example.com', 'password': 'abcdef'}, **kwargs)


@pytest.mark.parametrize('target', [
    'https://evil.com', '//evil.com', '///evil.com', '/\\evil.com', '\\\\evil.com',
    '/\t/evil.com', '\n//evil.com', ' //evil.com', 'javascript:alert(1)', 'evil.com',
    'http://localhost@evil.com', '',
])
def test_login_rejects_unsafe_next(client, target):
    response = log_in(client, query_string={'next': target})
    assert response.status_code == 302
    assert response.location == '/'


def test_login_without_next_goes_home(client):
    assert log_in(client).location == '/'


@pytest.mark.parametrize('page', ['/breathing/', '/bosluk/?difficulty=zor&x=1'])
def test_login_returns_to_the_page_that_required_it(client, page):
    login_url = client.get(page).location
    assert login_url.startswith('/login?next=')
    assert log_in(client, login_url).location == page


def test_account_id_is_sent_as_a_query_value(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {'results': [], 'columns': []}

    monkeypatch.setattr(posthog, 'POSTHOG_QUERY_API_KEY', 'key')
    monkeypatch.setattr(posthog, 'POSTHOG_PROJECT_ID', '1')
    monkeypatch.setattr(posthog.requests, 'post',
                        lambda url, headers, json, timeout: calls.append(json) or Response())
    account_id = "x' OR 1=1 --"
    assert posthog.get_user_session_analytics(account_id) == []

    query = calls[0]['query']
    assert query['values'] == {'account_id': account_id}
    assert 'WHERE distinct_id = {account_id}\n' in query['query']
    assert account_id not in query['query']


def test_logout_ends_the_session(client):
    log_in(client)
    assert client.get('/logout').location == '/login'
    with client.session_transaction() as session:
        assert 'user_id' not in session
        assert 'access_token' not in session
